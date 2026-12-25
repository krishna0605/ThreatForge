"""Work that would hold up the web server.

The server answers everything in one thread and switches whenever something waits. Work that never
waits in a way the server notices goes to a real thread of its own.
"""
import os
import tempfile
from collections.abc import Callable
from typing import Any

MOST_OUTPUT = 1_000_000


def off_the_loop(work: Callable[[], Any]) -> Any:
    """Do some work without holding up the requests that the same process answers meanwhile."""
    try:
        from gevent import get_hub, monkey
    except ImportError:
        return work()
    return get_hub().threadpool.apply(work) if monkey.is_module_patched('threading') else work()


def output_of(command: list[str]) -> tuple[int, bytes]:
    """Run a program and return its exit code and what it said.

    Not with `subprocess`: gevent replaces it by a version that copies the whole server first, and
    the copy goes on answering requests until the program starts. Here the system starts it directly.
    """
    return off_the_loop(lambda: _output_of(command))


def _output_of(command: list[str]) -> tuple[int, bytes]:
    with tempfile.TemporaryFile() as output:
        place = output.fileno()
        process = _original('posix_spawn')(command[0], command, os.environ, file_actions=[
            (os.POSIX_SPAWN_OPEN, 0, os.devnull, os.O_RDONLY, 0),
            (os.POSIX_SPAWN_DUP2, place, 1), (os.POSIX_SPAWN_DUP2, place, 2)])
        _, status = _original('waitpid')(process, 0)
        output.seek(0)
        return os.waitstatus_to_exitcode(status), output.read(MOST_OUTPUT)


def _original(name: str) -> Callable:
    """The function of the system, also after gevent has put its own in the place."""
    try:
        from gevent import monkey
    except ImportError:
        return getattr(os, name)
    return monkey.get_original('os', name)
