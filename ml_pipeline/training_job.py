"""Một tác vụ huấn luyện nền cho mỗi tiến trình Streamlit."""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import joblib

TIME_LIMIT = 300
_pool = ThreadPoolExecutor(max_workers=1)
_lock = Lock()
_active = None


def submit(df, target, time_col, drop):
    global _active
    with _lock:
        if _active is not None and not _active.done():
            raise ValueError("Máy chủ đang huấn luyện. Vui lòng thử lại sau.")
        _active = _pool.submit(_run, (df, target, time_col, drop))
        future = _active
    future.add_done_callback(_release)
    return future


def _release(future):
    global _active
    with _lock:
        if _active is future:
            _active = None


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
