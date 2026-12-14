from pathlib import Path
import requests
from .message import Task
HEADERS = {"User-Agent": "Mozilla/5.0"}
def download(task, log):
    try:
        response = requests.get(task.link, headers=HEADERS, timeout=15)
        response.raise_for_status()
        if not response.content:
            log.error("Empty response for %s", task.link)
            return False
    except requests.RequestException as e:
        log.error("Download failed %s: %s", task.link, e)
        return False

    path = Path(task.disk_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    except OSError as e:
        log.error("Cannot save %s: %s", path, e)
        return False
    log.info("Saved %s (%d bytes) -> %s", task.link, len(response.content), path)
    return True
def run_worker(queue, log):
    ok = failed = 0
    while True:
        try:
            task = queue.dequeue()
        except ValueError as e:
            log.error("Malformed message skipped: %s", e)
            failed += 1
            continue
        if task is None:
            break
        if download(task, log):
            ok += 1
        else:
            failed += 1
    log.info("Worker finished: %d ok, %d failed", ok, failed)
    return ok, failed