"""Hàng đợi huấn luyện nền có giới hạn cho mỗi tiến trình Streamlit."""
import os
import subprocess
import sys
import tempfile
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from uuid import uuid4

import joblib

TIME_LIMIT = 300
MAX_WORKERS = 2
MAX_QUEUED = 8
_pool = ThreadPoolExecutor(max_workers=MAX_WORKERS)
_lock = Lock()
_active = {}
_finished = OrderedDict()


def submit(df, target, time_col, drop, *, owner_id: int | None = None) -> Future:
    with _lock:
        if sum(not job.done() for job in _active.values()) >= MAX_WORKERS + MAX_QUEUED:
            raise ValueError("Hàng đợi huấn luyện đã đầy. Vui lòng thử lại sau.")
        payload = [(df, target, time_col, drop)]
        future = _pool.submit(_run_queued, payload)
        future.job_id = uuid4().hex
        future.owner_id = owner_id
        _active[future.job_id] = future
    future.add_done_callback(lambda job: _release(job, payload))
    return future


def _run_queued(payload):
    return _run(payload.pop())


def _release(future, payload):
    # Khi hủy, executor vẫn giữ tác vụ trong hàng đợi nội bộ cho đến khi có worker trống.
    payload.clear()
    state = "cancelled" if future.cancelled() else ("error" if future.exception() is not None else "done")
    with _lock:
        _active.pop(future.job_id, None)
        _finished[future.job_id] = state
        if len(_finished) > 64:
            _finished.popitem(last=False)


def job_status(future_or_id) -> dict:
    job_id = future_or_id if isinstance(future_or_id, str) else future_or_id.job_id
    with _lock:
        future = _active.get(job_id) if isinstance(future_or_id, str) else future_or_id
        position = 0
        if future is None:
            if job_id not in _finished:
                raise ValueError("Không tìm thấy tác vụ huấn luyện.")
            state = _finished[job_id]
        elif future.cancelled():
            state = "cancelled"
        elif future.done():
            state = "error" if future.exception() is not None else "done"
        elif future.running():
            state = "running"
        else:
            state = "queued"
            queue = [key for key, job in _active.items() if key == job_id or not (job.running() or job.done())]
            position = queue.index(job_id) + 1
        return {"job_id": job_id, "state": state, "position": position}


def cancel(future_or_id) -> bool:
    with _lock:
        future = _active.get(future_or_id) if isinstance(future_or_id, str) else future_or_id
    return future is not None and not future.done() and future.cancel()


def _run(args):
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        joblib.dump(args, directory / "input")
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        try:
            result = subprocess.run([sys.executable, __file__, tmp], env=env, timeout=TIME_LIMIT)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"Huấn luyện vượt giới hạn {TIME_LIMIT} giây.") from exc
        if result.returncode:
            error = directory / "error"
            raise ValueError(error.read_text(encoding="utf8") if error.exists() else "Tiến trình huấn luyện đã dừng.")
        return joblib.load(directory / "result")


if __name__ == "__main__":
    import automl

    directory = Path(sys.argv[1])
    try:
        model = automl.train(*joblib.load(directory / "input"))
        joblib.dump(model, directory / "result")
    except Exception as exc:
        (directory / "error").write_text(str(exc), encoding="utf8")
        raise
