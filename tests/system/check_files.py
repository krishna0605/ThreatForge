"""Sends every file of files.py through the running system and compares the results.

Runs in a container next to the system, started by `python local/start.py check`.
"""
import os
import sys
import time

from client import Client
from files import CLEAN, File, everything


def mistakes(file: File, scan: dict) -> list[str]:
    """What is wrong with this result."""
    wrong = []
    if scan['status'] != 'completed':
        return [f"the scan {scan['status']}"]
    if scan['verdict'] not in file.verdicts:
        titles = ', '.join(finding['title'] for finding in scan['findings']) or 'no findings'
        wrong.append(f"{scan['verdict']} ({scan['score']}) instead of {' or '.join(file.verdicts)}: {titles}")
    states = {check['id']: check['state'] for check in scan['checks']}
    failed = [check for check in scan['checks'] if check['state'] == 'failed']
    if failed and 'incomplete' not in file.verdicts:
        wrong.append(f"{failed[0]['name']} did not run: {failed[0]['reason']}")
    if scan['verdict'] == CLEAN and not scan['complete']:
        wrong.append('called clean although a check is missing')
    if file.found_by and states.get(file.found_by) != 'found':
        wrong.append(f'not reported by the check "{file.found_by}"')
    if file.says and not any(file.says in finding['title'] for finding in scan['findings']):
        wrong.append(f'no finding says "{file.says}"')
    if file.signature:
        answer = next(check for check in scan['checks'] if check['id'] == 'signature')
        state = (answer['result'] or {}).get('state')
        if state != file.signature:
            wrong.append(f"the signature is called {state} instead of {file.signature}: {answer['reason']}")
    steps = sum(part['points'] for part in scan.get('score_parts') or [])
    if scan['findings'] and steps != scan['score']:
        wrong.append(f"the steps add up to {steps}, not to {scan['score']}")
    if scan['files'][0]['file_size'] != len(file.data):
        wrong.append('another size was stored')
    return wrong


def main() -> int:
    client = Client(os.environ['API'], os.environ['DEMO_EMAIL'], os.environ['DEMO_PASSWORD'])
    files = everything()
    started = time.monotonic()
    scans = {client.upload(file.name, file.data): file for file in files}
    client.wait(list(scans))
    seconds = time.monotonic() - started

    bad = 0
    for scan_id, file in scans.items():
        scan = client.scan(scan_id)
        wrong = mistakes(file, scan)
        bad += bool(wrong)
        print(f"{'WRONG' if wrong else 'ok':5}  {file.name:28} {scan['verdict'] or scan['status']:10} {scan['score'] or 0:3}  "
              f"{(scan['duration_seconds'] or 0) * 1000:5.0f} ms  {'; '.join(wrong)}")
    client.delete(list(scans))
    print(f'\n{len(files) - bad} of {len(files)} files got the expected result. All scans took {seconds:.1f} seconds.')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
