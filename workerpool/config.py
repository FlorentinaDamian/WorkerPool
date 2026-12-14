"""Loading and validation of the ``config.json`` settings."""
import json
from dataclasses import dataclass


@dataclass
class Config:
    """Application settings.

    Attributes:
        redis_host: Address of the Redis server.
        redis_port: Port of the Redis server.
        redis_db: Redis database number.
        queue_name: Name of the Redis list used as the task queue.
        download_dir: Folder where pages are saved.
        log_dir: Folder where log files are written.
        countries: Country codes to collect top sites for.
        top_limit: Number of sites to keep for each country.
    """

    redis_host: str
    redis_port: int
    redis_db: int
    queue_name: str
    download_dir: str
    log_dir: str
    countries: list
    top_limit: int


def load_config(path):
    """Read and validate the configuration file.

    Args:
        path: Path of the JSON configuration file.

    Returns:
        A ``Config`` instance.

    Raises:
        ValueError: If a key is missing or a value is invalid.
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    required = ["redis_host", "redis_port", "redis_db",
                "queue_name", "download_dir", "log_dir",
                "countries", "top_limit"]
    for key in required:
        if key not in data:
            raise ValueError(f"missing key in config: {key}")
    name = data["queue_name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("queue_name must be a non-empty string")
    port = data["redis_port"]
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("redis_port must be an integer between 1 and 65535")
    if not isinstance(data["countries"], list) or not data["countries"]:
        raise ValueError("countries must be a non-empty list")
    if not isinstance(data["top_limit"], int) or data["top_limit"] < 1:
        raise ValueError("top_limit must be a positive integer")
    return Config(**{key: data[key] for key in required})
