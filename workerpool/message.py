"""Task message exchanged between the master and the workers."""
import json
from dataclasses import dataclass, asdict


@dataclass
class Task:
    """A download job: which page to fetch and where to save it.

    Attributes:
        link: URL of the page to download (must start with ``http``).
        disk_path: Path of the file where the page is saved.
    """

    link: str
    disk_path: str

    def to_json(self):
        """Serialize the task.

        Returns:
            The task as a JSON string.
        """
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, raw):
        """Build a task from its JSON representation.

        Args:
            raw: JSON string produced by ``to_json``.

        Returns:
            The corresponding ``Task``.

        Raises:
            ValueError: If the message is not valid JSON or is not a
                well-formed task.
        """
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("message must be a JSON object")
        if "link" not in data or "disk_path" not in data:
            raise ValueError("You should have a link and a disk path valid")
        if not isinstance(data["link"], str) or \
                not data["link"].startswith("http"):
            raise ValueError("The link should start with http")
        return cls(link=data["link"], disk_path=data["disk_path"])
