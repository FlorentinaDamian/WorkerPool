"""Configure structured logging for the WorkerPool components."""
import json
import logging
from pathlib import Path


class JsonFormatter(logging.Formatter):
    """Format log records as one JSON object per line."""

    def format(self, record):
        """Return the log record as a JSON string."""
        data = {
            "time": self.formatTime(record, "%Y-%m-%d %H:%M:%S"),
            "level": record.levelname,
            "component": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False)


def setup_logging(log_dir, name="workerpool"):
    """Set up console and file logging.

    Args:
        log_dir: Directory where ``workerpool.log`` is written.
        name: Component name shown in every log line.

    Returns:
        The logger for the given component.
    """
    Path(log_dir).mkdir(exist_ok=True)
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    file_handler = logging.FileHandler(
        Path(log_dir) / "workerpool.log", encoding="utf-8")
    file_handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO,
                        handlers=[console, file_handler])
    return logging.getLogger(name)
