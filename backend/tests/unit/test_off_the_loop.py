"""Work next to the web server, and programs that it starts."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.services.off_the_loop import off_the_loop, output_of

pytestmark = pytest.mark.skipif(not hasattr(os, 'posix_spawn'), reason='only on the systems a server runs on')

LIKE_THE_SERVER = '''
from gevent import monkey
monkey.patch_all()
import os, sys, threading, time
import gevent
from app.services.off_the_loop import off_the_loop, output_of

copies, ticks, said = [], [], []
os.register_at_fork(before=lambda: copies.append(1))
gevent.get_hub().handle_error = lambda *problem: said.append(problem)

def tick():
    while True:
        ticks.append(1)
        time.sleep(0.01)

gevent.spawn(tick)
lock = threading.Lock()
lock.acquire()

def program():
    with lock:  # the server goes on here from inside the lock, where a copy did harm
        pass
    return output_of(["/bin/sh", "-c", "sleep 0.3; echo done; exit 3"])

at_work = [gevent.spawn(program) for _ in range(3)]
time.sleep(0.01)
lock.release()
assert [one.get() for one in at_work] == [(3, b"done\\n")] * 3
assert len(ticks) > 10, "the server stood still"
assert not copies, "the server was copied"
assert not said, said
assert off_the_loop(threading.get_ident) != threading.get_ident()
'''


def test_a_program_and_what_it_says(tmp_path):
    assert output_of(['/bin/sh', '-c', 'echo one; echo two >&2; exit 4']) == (4, b'one\ntwo\n')
    assert output_of(['/bin/sh', '-c', 'cat; kill -9 $$']) == (-9, b'')
    with pytest.raises(FileNotFoundError):
        output_of([str(tmp_path / 'missing')])


def test_work_without_a_server():
    assert off_the_loop(lambda: 5) == 5


def test_a_program_never_starts_from_a_copy_of_the_server():
    ran = subprocess.run([sys.executable, '-c', LIKE_THE_SERVER], cwd=Path(__file__).parents[2],
                         capture_output=True, text=True, timeout=60)
    assert ran.returncode == 0, ran.stderr
