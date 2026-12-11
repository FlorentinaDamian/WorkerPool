import json
from dataclasses import dataclass, asdict

@dataclass
class Task:
    link: str
    disk_path: str

    def to_json(self):
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, raw):
        data = json.loads(raw)
        if "link" not in data or "disk_path" not in data:
            raise ValueError("You should have a link and a disk path valid") 
        if not data["link"].startswith("http"):
            raise ValueError("The link should start with http")
        if not isinstance(data, dict):
            raise ValueError("message must be a JSON object")
        return cls(link=data["link"], disk_path=data["disk_path"])