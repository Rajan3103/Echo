"""Runs blocking calls with a real time limit."""
import queue
import threading
import time
from typing import Any, Callable, Optional


class Aborted(Exception):
    """The abort event was set while waiting."""


class _Job:
    def __init__(self, function: Callable[[], Any]):
        self.function = function
        self.finished = threading.Event()
        self.result: Any = None
        self.error: Optional[BaseException] = None


class Worker:
    """One background thread, replaced if a call gets stuck.

    Python can't kill a thread, so a call that times out or is aborted may still finish later. Callers must
    treat its outcome as unknown.
    """

    def __init__(self, setup: Callable[[], None] = lambda: None):
        self._setup = setup  # runs once on each new thread, e.g. to initialise COM
        self._jobs: Optional[queue.Queue] = None

    def _loop(self, jobs: queue.Queue) -> None:
        self._setup()
        while (job := jobs.get()) is not None:
            try:
                job.result = job.function()
            except BaseException as e:
                job.error = e
            job.finished.set()

    def run(self, function: Callable[[], Any], timeout: float, abort: Optional[threading.Event] = None) -> Any:
        if self._jobs is None:
            self._jobs = queue.Queue()
            threading.Thread(target=self._loop, args=(self._jobs,), daemon=True).start()
        job = _Job(function)
        self._jobs.put(job)
        deadline = time.monotonic() + timeout
        try:
            # Short waits, because Ctrl+C can't interrupt a long one on Windows
            while not job.finished.wait(max(0, min(0.05, deadline - time.monotonic()))):
                if abort is not None and abort.is_set():
                    raise Aborted
                if time.monotonic() >= deadline:
                    raise TimeoutError
        except (TimeoutError, Aborted, KeyboardInterrupt):
            self._jobs.put(None)  # the thread ends once the stuck call returns
            self._jobs = None
            raise
        if job.error is not None:
            raise job.error
        return job.result
