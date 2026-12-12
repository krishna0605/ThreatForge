"""Runs ThreatForge on this computer, with its own database and a demo account.

    python local/start.py            start everything except the website
    python local/start.py web        start the website against it, on http://localhost:3000
    python local/start.py samples D  scan every file in folder D as the demo account
    python local/start.py check      send test files through it and compare the results,
                                     then switch parts of it off (names of cases run only those)
    python local/start.py installed 500
                                     scan programs of this Windows computer and count the warnings
    python local/start.py railway    run the backend as on Railway next to it, with many people at
                                     once, a new version and a crash (names of cases run only those)
    python local/start.py stop       stop it and keep the data
    python local/start.py reset      stop it and delete the data

Needs Docker. Nothing here talks to a live service. Secrets are made up on the first start
and kept in local/.env, which git ignores. The demo account is in that file too.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ENV_FILE = HERE / '.env'
API = 'http://127.0.0.1:5000/api'


def token(secret: str, role: str) -> str:
    """A signed key for the database, like the ones Supabase hands out."""
    def encode(part) -> str:
        return base64.urlsafe_b64encode(json.dumps(part).encode()).rstrip(b'=').decode()
    body = f"{encode({'alg': 'HS256', 'typ': 'JWT'})}.{encode({'role': role, 'iss': 'local', 'exp': 4102444800})}"
    signature = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
    return f"{body}.{base64.urlsafe_b64encode(signature).rstrip(b'=').decode()}"


def settings() -> dict[str, str]:
    if not ENV_FILE.exists():
        jwt_secret = secrets.token_hex(32)
        made_up = {
            'DB_PASSWORD': secrets.token_hex(16),
            'JWT_SECRET': jwt_secret,
            'ANON_KEY': token(jwt_secret, 'anon'),
            'SERVICE_KEY': token(jwt_secret, 'service_role'),
            'ENCRYPTION_KEY': base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
            'ML_API_KEY': secrets.token_hex(16),
            'DEMO_EMAIL': 'demo@example.com',
            'DEMO_PASSWORD': f'Demo-{secrets.token_hex(4)}-1',
        }
        ENV_FILE.write_text(''.join(f'{key}={value}\n' for key, value in made_up.items()), encoding='utf-8')
    return dict(line.split('=', 1) for line in ENV_FILE.read_text(encoding='utf-8').splitlines() if '=' in line)


def compose(*arguments: str, files: tuple[str, ...] = ('compose.yml',), **options):
    chosen = [part for file in files for part in ('-f', str(HERE / file))]
    command = ['docker', 'compose', *chosen, '--env-file', str(ENV_FILE), *arguments]
    return subprocess.run(command, check=True, **options)


def sql(text: str) -> str:
    done = compose('exec', '-T', 'db', 'psql', '-U', 'postgres', '-X', '-q', '-A', '-t', '-v', 'ON_ERROR_STOP=1',
                   '--single-transaction', input=text.encode(), stdout=subprocess.PIPE)
    return done.stdout.decode().strip()


def migrate():
    sql('CREATE TABLE IF NOT EXISTS public.local_migrations (name TEXT PRIMARY KEY);'
        'REVOKE ALL ON public.local_migrations FROM anon, authenticated')
    applied = sql('SELECT name FROM public.local_migrations').split()
    for file in sorted((ROOT / 'backend/supabase/migrations').glob('*.sql')):
        if file.name not in applied:
            print(f'  {file.name}')
            sql(f"{file.read_text(encoding='utf-8')}\n;INSERT INTO public.local_migrations VALUES ('{file.name}');")
    sql("NOTIFY pgrst, 'reload schema'")


def call(path: str, body: bytes | None = None, access: str = '', content_type: str = 'application/json',
         timeout: int = 60) -> dict:
    request = urllib.request.Request(f'{API}{path}', data=body, headers={'Content-Type': content_type})
    if access:
        request.add_header('Authorization', f'Bearer {access}')
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return json.load(answer)


def wait_for_backend():
    give_up = time.monotonic() + 60
    while time.monotonic() < give_up:
        try:
            return call('/health/live', timeout=2)
        except OSError:
            time.sleep(1)
    raise SystemExit('The backend did not start. See: docker compose -p threatforge-local logs backend')


def sign_in(env: dict[str, str]) -> str:
    who = {'email': env['DEMO_EMAIL'], 'password': env['DEMO_PASSWORD']}
    try:
        answer = call('/auth/login', json.dumps(who).encode())
    except urllib.error.HTTPError:
        answer = call('/auth/signup', json.dumps({**who, 'display_name': 'Asha Rao'}).encode())
    return answer['data']['access_token']


def scan_samples(folder: Path, env: dict[str, str]):
    access = sign_in(env)
    for file in sorted(path for path in folder.iterdir() if path.is_file()):
        edge = uuid.uuid4().hex
        body = (f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{file.name}"\r\n'
                'Content-Type: application/octet-stream\r\n\r\n').encode() + file.read_bytes() + f'\r\n--{edge}--'.encode()
        call('/scans', body, access, f'multipart/form-data; boundary={edge}')
        print(f'  {file.name}')


def start(env: dict[str, str]):
    compose('up', '-d', '--build', '--wait', 'db', 'auth')
    migrate()
    compose('up', '-d', '--build')
    wait_for_backend()
    compose('exec', '-T', 'backend', 'python', 'seed_yara_rules.py')
    sign_in(env)
    print(f'Ready. The demo account is in {ENV_FILE.relative_to(ROOT)}. Next: python local/start.py web')


def check_files(env: dict[str, str]) -> bool:
    compose('up', '-d', '--wait', '--no-recreate', '--no-deps', 'ml', stderr=subprocess.DEVNULL)
    # The files are made inside a container, so nothing that alarms a virus scanner is stored here.
    return subprocess.run([
        'docker', 'run', '--rm', '--network', 'threatforge-local_default', '--user', '1000', '-e', 'PYTHONPATH=/service',
        '-e', 'PYTHONDONTWRITEBYTECODE=1', '-e', 'API=http://backend:5000/api', '-e', 'DEMO_EMAIL', '-e', 'DEMO_PASSWORD',
        '-v', f'{ROOT / "hf-ml-service/tests"}:/service/tests:ro', '-v', f'{ROOT / "tests/system"}:/system:ro',
        'threatforge-local-ml', 'python', '/system/check_files.py',
    ], env={**os.environ, **env}).returncode == 0


def check(env: dict[str, str], cases: tuple[str, ...]):
    right = True if cases else check_files(env)
    sys.path.insert(0, str(ROOT / 'tests/system'))
    import check_failures
    from client import Client
    print('\nWith parts of the system switched off:')
    wrong = check_failures.run(
        Client(API, env['DEMO_EMAIL'], env['DEMO_PASSWORD']), lambda *what: compose(*what, stderr=subprocess.DEVNULL),
        cases)
    if wrong or not right:
        raise SystemExit('The system did not do what it should.')


def installed(env: dict[str, str], count: int):
    sys.path.insert(0, str(ROOT / 'tests/system'))
    import check_installed
    from client import Client
    if not check_installed.run(Client(API, env['DEMO_EMAIL'], env['DEMO_PASSWORD']), count):
        raise SystemExit('Too many ordinary programs raised a warning.')


def railway(env: dict[str, str], cases: tuple[str, ...]):
    """Start the backend a second time, under the conditions of its hosting, and test it."""
    def setup(*what: str):
        compose(*what, files=('compose.yml', 'railway/compose.yml'),
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    sys.path.insert(0, str(ROOT / 'tests/system'))
    import check_failures
    from check_railway import CASES, Railway
    from client import Client
    parts = ('railway', 'railway-redis', 'far-away')
    setup('up', '-d', '--wait', '--no-recreate', *parts)
    try:
        client = Client('http://127.0.0.1:5100/api', env['DEMO_EMAIL'], env['DEMO_PASSWORD'])
        wrong = check_failures.run(client, setup, cases, Railway, CASES)
    finally:
        setup('rm', '--stop', '--force', *parts)
    if wrong:
        raise SystemExit('The backend would not work well on Railway.')


def website(env: dict[str, str]):
    npx = 'npx.cmd' if os.name == 'nt' else 'npx'
    subprocess.run([npx, 'next', 'dev', '-H', '127.0.0.1', '-p', '3000'], cwd=ROOT / 'frontend', check=True, env={
        **os.environ,
        'BACKEND_URL': 'http://127.0.0.1:5000',
        'NEXT_PUBLIC_API_URL': '/api/proxy',
        'NEXT_PUBLIC_SUPABASE_URL': 'http://localhost:54321',
        'NEXT_PUBLIC_SUPABASE_ANON_KEY': env['ANON_KEY'],
    })


def main(command: str = 'start', *arguments: str):
    env = settings()
    if command == 'start':
        start(env)
    elif command == 'web':
        website(env)
    elif command == 'samples' and arguments:
        scan_samples(Path(arguments[0]), env)
    elif command == 'check':
        check(env, arguments)
    elif command == 'railway':
        railway(env, arguments)
    elif command == 'installed':
        installed(env, int(arguments[0]) if arguments else 500)
    elif command == 'stop':
        compose('down')
    elif command == 'reset':
        compose('down', '--volumes')
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main(*sys.argv[1:])
