"""Download pages for the tasks taken from the queue."""
import time
from pathlib import Path

import requests

from .message import Task

HEADERS = {"User-Agent": "Mozilla/5.0"}
TRANSIENT_CODES = {429, 500, 502, 503, 504}


def download(task, log):
    """Download a page and save it to disk.

    Args:
        task: The ``Task`` describing the page and the destination.
        log: Logger used to report errors.

    Returns:
        ``"ok"`` on success, ``"transient"`` for errors worth retrying or
        ``"permanent"`` otherwise.
    """
    try:
        response = requests.get(task.link, headers=HEADERS, timeout=15)
        response.raise_for_status()
    except requests.HTTPError as e:
        code = e.response.status_code
        log.error("HTTP %d for %s", code, task.link)
        return "transient" if code in TRANSIENT_CODES else "permanent"
    except (requests.Timeout, requests.ConnectionError) as e:
        log.warning("Network problem for %s: %s", task.link, e)
        return "transient"
    except requests.RequestException as e:
        log.error("Download failed %s: %s", task.link, e)
        return "permanent"

    if not response.content:
        log.error("Empty response for %s", task.link)
        return "permanent"

    path = Path(task.disk_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    except OSError as e:
        log.error("Cannot save %s: %s", path, e)
        return "permanent"

    log.info("Saved %s (%d bytes) -> %s",
             task.link, len(response.content), path)
    return "ok"


def download_with_retry(task, log, attempts=3):
    """Download a page, retrying transient errors with a growing pause.

    Args:
        task: The ``Task`` to process.
        log: Logger used to report retries.
        attempts: Maximum number of attempts.

    Returns:
        The final status returned by ``download``.
    """
    status = download(task, log)
    for i in range(attempts - 1):
        if status != "transient":
            break
        time.sleep(2 ** i)
        log.info("Retry %d/%d for %s", i + 1, attempts - 1, task.link)
        status = download(task, log)
    return status


def run_worker(queue, log):
    """Process tasks until the queue stays empty.

    Updates the counters stored in Redis after every task.

    Args:
        queue: The ``TaskQueue`` to read from.
        log: Logger used to report progress.

    Returns:
        A tuple ``(ok, failed)`` with the number of tasks of each kind.
    """
    ok = failed = 0
    started = time.monotonic()
    try:
        while True:
            raw = queue.reserve(timeout=2)
            if raw is None:
                break
            try:
                task = Task.from_json(raw)
            except ValueError as e:
                log.error("Malformed message moved to failed: %s", e)
                queue.fail(raw, f"malformed: {e}")
                queue.incr("failed")
                failed += 1
                continue
            status = download_with_retry(task, log)
            if status == "ok":
                queue.ack(raw)
                queue.incr("ok")
                queue.incr("bytes", Path(task.disk_path).stat().st_size)
                ok += 1
            else:
                queue.fail(raw, status)
                queue.incr("failed")
                failed += 1
    except KeyboardInterrupt:
        log.warning(
            "Interrupted; the current task stays in the processing list")
    log.info("Worker finished: %d ok, %d failed in %.1f s",
             ok, failed, time.monotonic() - started)
    return ok, failed
