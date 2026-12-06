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


def load_config(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return Config(**data)
