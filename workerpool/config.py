import json
from dataclasses import dataclass
@dataclass
class Config:
    redis_host: str
    redis_port: int
    redis_db: int
    queue_name: str
    download_dir: str
    log_dir: str
    countries: list
    top_limit: int
def load_config(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    required = ["redis_host", "redis_port", "redis_db",
                "queue_name", "download_dir", "log_dir",
                "countries", "top_limit"]
    for key in required:
        if key not in data:
            raise ValueError(f"missing key in config: {key}")
    if not isinstance(data["queue_name"], str) or not data["queue_name"].strip():
        raise ValueError("queue_name must be a non-empty string")
    if not isinstance(data["redis_port"], int) or not 1 <= data["redis_port"] <= 65535:
        raise ValueError("redis_port must be an integer between 1 and 65535")
    if not data["queue_name"].strip():
        raise ValueError("queue_name must not be empty")
    if not isinstance(data["countries"], list) or not data["countries"]:
        raise ValueError("countries must be a non-empty list")
    if not isinstance(data["top_limit"], int) or data["top_limit"] < 1:
        raise ValueError("top_limit must be a positive integer")
    return Config(**{key: data[key] for key in required})
