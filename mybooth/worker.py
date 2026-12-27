from queue import Empty, Queue
from threading import Event, Thread
from concurrent.futures import Future


class CameraWorker:
    '''Run jobs sequentially on a daemon thread.'''

    def __init__(self, thread_name_prefix='camera'):
        self._jobs = Queue()
        self._stopping = Event()
        self._thread = Thread(target=self._run, name=thread_name_prefix, daemon=True)
        self._thread.start()

    def submit(self, function, *args, **kwargs):
        if self._stopping.is_set():
            raise RuntimeError('Camera worker is stopped')
        future = Future()
        self._jobs.put((future, function, args, kwargs))
        return future

    def _run(self):
        while True:
            item = self._jobs.get()
            if item is None:
                return
            future, function, args, kwargs = item
            if self._stopping.is_set():
                future.cancel()
                continue
            if not future.set_running_or_notify_cancel():
                continue
            try:
                result = function(*args, **kwargs)
            except Exception as exc:
                future.set_exception(exc)
            else:
                future.set_result(result)

    def shutdown(self, wait=False, cancel_futures=False):
        self._stopping.set()
        if cancel_futures:
            while True:
                try:
                    item = self._jobs.get_nowait()
                except Empty:
                    break
                if item is not None:
                    item[0].cancel()
        self._jobs.put(None)
        if wait:
            self._thread.join()
