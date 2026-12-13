"""Checks the backend under the conditions it has on Railway: one CPU, 512 MB, a long way to the
database and the models, and a new container for every new version.

Started by `python local/start.py railway`.
"""
import json
import random
import statistics
import subprocess
import threading
import time
import urllib.request

from check_failures import Failures, program

PEOPLE, SECONDS, UPLOADS = 40, 15, 12
CASES = ('starts_like_on_railway', 'many_people_at_once', 'a_new_version', 'a_crash', 'the_queue_restarts')
CONTAINER = 'threatforge-local-railway-1'


def docker(*arguments: str) -> str:
    return subprocess.run(['docker', *arguments], check=True, capture_output=True, text=True).stdout.strip()


class Railway(Failures):
    def starts_like_on_railway(self):
        """It starts with production settings and works without the rights of root."""
        inside = docker('exec', CONTAINER, 'sh', '-c', 'grep ^Uid /proc/1/status; stat -c %U /data/uploads').split()
        assert inside[1] != '0' and inside[-1] == 'appuser', inside
        scan = self.client.result(self.upload('tool.exe', program()))
        assert scan['complete'], scan['verdict']

    def many_people_at_once(self):
        """40 people click through their pages while 12 files are scanned."""
        scan_id = self.client.result(self.upload('first.exe', program()))['id']
        places = ('/dashboard/overview', '/scans?per_page=20', f'/scans/{scan_id}', '/rules', '/notifications?limit=10')
        times, wrong, stop = {place: [] for place in places}, [], time.monotonic() + SECONDS

        def person(number: int):
            # Everyone has an address of their own, as Railway passes it on.
            headers = {'Authorization': f'Bearer {self.client.access}', 'X-Real-IP': f'203.0.113.{number + 1}'}
            choose = random.Random(number)
            time.sleep(choose.random())
            while time.monotonic() < stop:
                place, started = choose.choice(places), time.monotonic()
                try:
                    request = urllib.request.Request(self.client.address + place, headers=headers)
                    with urllib.request.urlopen(request, timeout=30) as answer:
                        json.load(answer)
                    times[place].append(time.monotonic() - started)
                except OSError as error:
                    wrong.append(f'{place}: {error}')
                time.sleep(1 + choose.random())  # 40 people who open a page every 1.5 seconds

        threads = [threading.Thread(target=person, args=(number,)) for number in range(PEOPLE)]
        [thread.start() for thread in threads]
        time.sleep(3)
        uploaded, scans = time.monotonic(), []
        for number in range(UPLOADS):
            scans.append(self.upload(f'tool-{number}.exe', program(code=bytes([number + 1]) * 900)))
        self.client.wait(scans, seconds=60, pause=0.5)
        self.report = [f'{UPLOADS} files scanned in {time.monotonic() - uploaded:.1f} s']
        [thread.join() for thread in threads]

        every = sorted(second for all_times in times.values() for second in all_times)
        slowest = every[int(len(every) * 0.95)]
        self.report += [f'{len(every)} pages, half within {statistics.median(every):.2f} s, 95% within {slowest:.2f} s']
        self.report += [f'{place.split("?")[0].replace(scan_id, "one")}: {statistics.median(seconds):.2f} s'
                        for place, seconds in times.items()]
        self.report += [f"memory {docker('stats', '--no-stream', '--format', '{{.MemUsage}}', CONTAINER)}"]
        assert not wrong, f'{len(wrong)} pages failed, first {wrong[0]}'
        assert slowest < 1.5, f'one page in twenty took longer than {slowest:.2f} seconds'

    def upload_large(self, count: int = 4) -> list[str]:
        return [self.upload(f'large-{number}.bin', random.Random(number).randbytes(20 << 20)) for number in range(count)]

    def expect_all_done(self, ids: list[str], since: float):
        self.wait_for(f'{self.client.address}/health/live')
        back = time.monotonic() - since
        states = [self.client.scan(scan_id)['status'] for scan_id in ids]
        assert set(states) & {'queued', 'running'}, 'all scans had ended before, so nothing was tested'
        self.client.wait(ids, seconds=90)
        self.report = [f'answers again after {back:.1f} s, all scans done after {time.monotonic() - since:.1f} s']
        states = [self.client.scan(scan_id)['status'] for scan_id in ids]
        assert states == ['completed'] * len(ids), states

    def a_new_version(self):
        """A new version replaces the container while files wait. No scan is lost."""
        ids, since = self.upload_large(), time.monotonic()
        self.compose('up', '-d', '--force-recreate', '--no-deps', 'railway')
        self.expect_all_done(ids, since)

    def a_crash(self):
        """The backend is killed during a scan. No scan is lost."""
        ids, since = self.upload_large(), time.monotonic()
        self.compose('kill', 'railway')
        self.compose('start', 'railway')
        self.expect_all_done(ids, since)

    def the_queue_restarts(self):
        """Redis restarts while files wait. No scan is lost."""
        ids, since = self.upload_large(), time.monotonic()
        self.compose('restart', 'railway-redis')
        self.expect_all_done(ids, since)
