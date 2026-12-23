"""Uses ThreatForge like the website does. Needs nothing but Python."""
import http.client
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

FINISHED = ('completed', 'failed')


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f'{status}: {message}')
        self.status, self.message = status, message


class Connection(http.client.HTTPConnection):
    """The backend refuses a large file before all of it has arrived. Its answer still counts."""

    def send(self, data) -> None:
        try:
            super().send(data)
        except (BrokenPipeError, ConnectionResetError):
            pass


class Handler(urllib.request.HTTPHandler):
    def http_open(self, request):
        return self.do_open(Connection, request)


BROWSER = urllib.request.build_opener(Handler)


class Client:
    def __init__(self, address: str, email: str, password: str):
        self.address = address.rstrip('/')
        self.access = ''
        self.access = self.ask('/auth/login', {'email': email, 'password': password})['data']['access_token']

    def ask(self, path: str, body: dict | bytes | None = None, method: str | None = None,
            kind: str = 'application/json') -> dict:
        data = json.dumps(body).encode() if isinstance(body, dict) else body
        request = urllib.request.Request(f'{self.address}{path}', data, {'Content-Type': kind}, method=method)
        if self.access:
            request.add_header('Authorization', f'Bearer {self.access}')
        try:
            with BROWSER.open(request, timeout=60) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as error:
            said = error.read().decode(errors='replace')
            try:
                said = json.loads(said).get('error', said)
            except ValueError:
                pass
            raise Refused(error.code, said) from None

    def upload(self, name: str, data: bytes, **options: str) -> str:
        """Start a scan and return its id."""
        edge = uuid.uuid4().hex
        part = f'--{edge}\r\nContent-Disposition: form-data; name='
        fields = ''.join(f'{part}"{key}"\r\n\r\n{value}\r\n' for key, value in options.items())
        head = f'{fields}{part}"file"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
        body = head.encode() + data + f'\r\n--{edge}--\r\n'.encode()
        return self.ask('/scans', body, kind=f'multipart/form-data; boundary={edge}')['scan_id']

    def scan(self, scan_id: str) -> dict:
        answer = self.ask(f'/scans/{scan_id}')
        return answer.get('scan', answer)

    def wait(self, scan_ids: list[str], seconds: float = 60, pause: float = 0.7) -> None:
        """Wait until all scans have ended. Asks for the list, like the page with all scans does."""
        give_up, open_scans = time.monotonic() + seconds, set(scan_ids)
        while open_scans:
            for page in range(1, 2 + len(scan_ids) // 50):
                rows = self.ask(f'/scans?per_page=50&page={page}')['scans']
                open_scans -= {row['id'] for row in rows if row['status'] in FINISHED}
            if open_scans and time.monotonic() > give_up:
                raise TimeoutError(f'{len(open_scans)} scans did not end within {seconds:.0f} seconds')
            if open_scans:
                time.sleep(pause)

    def result(self, scan_id: str, seconds: float = 60, pause: float = 0.2) -> dict:
        """Wait for one scan and return it."""
        give_up = time.monotonic() + seconds
        while True:
            scan = self.scan(scan_id)
            if scan['status'] in FINISHED:
                return scan
            if time.monotonic() > give_up:
                raise TimeoutError(f'The scan did not end within {seconds:.0f} seconds')
            time.sleep(pause)

    def delete(self, scan_ids: list[str]) -> None:
        for scan_id in scan_ids:
            self.ask(f'/scans/{scan_id}', method='DELETE')
