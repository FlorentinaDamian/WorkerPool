"""Reliable task queue implemented on top of Redis lists."""
import json

import redis

from .message import Task


class TaskQueue:
    """FIFO queue of tasks with reservation, failure list and counters.

    Redis keys used:
        ``<name>``: pending tasks.
        ``<name>:processing``: tasks taken by workers, not yet finished.
        ``<name>:failed``: tasks that could not be completed.
        ``<name>:stats``: hash with the counters.
    """

    def __init__(self, config):
        """Connect to Redis and compute the key names.

        Args:
            config: A ``Config`` with the Redis settings and queue name.
        """
        self.name = config.queue_name
        self.client = redis.Redis(
            host=config.redis_host,
            port=config.redis_port,
            db=config.redis_db,
            decode_responses=True,
        )
        self.processing = self.name + ":processing"
        self.failed = self.name + ":failed"
        self.stats = self.name + ":stats"

    def enqueue(self, task):
        """Add a task at the head of the queue.

        Args:
            task: The ``Task`` to add.
        """
        self.client.lpush(self.name, task.to_json())

    def dequeue(self):
        """Remove the oldest task without reserving it.

        Returns:
            The oldest ``Task``, or ``None`` if the queue is empty.
        """
        raw = self.client.rpop(self.name)
        if raw is None:
            return None
        return Task.from_json(raw)

    def size(self):
        """Return the number of pending tasks."""
        return self.client.llen(self.name)

    def reserve(self, timeout=2):
        """Atomically move the oldest task to the processing list.

        Args:
            timeout: Seconds to wait for a task before giving up.

        Returns:
            The raw JSON message, or ``None`` if the queue stayed empty.
        """
        return self.client.blmove(self.name, self.processing, timeout,
                                  src="RIGHT", dest="LEFT")

    def ack(self, raw):
        """Mark a reserved task as done.

        Args:
            raw: The raw message returned by ``reserve``.
        """
        self.client.lrem(self.processing, 1, raw)

    def fail(self, raw, reason):
        """Move a reserved task to the failed list.

        Args:
            raw: The raw message returned by ``reserve``.
            reason: Short text explaining why the task failed.
        """
        pipe = self.client.pipeline()
        pipe.lrem(self.processing, 1, raw)
        pipe.lpush(self.failed, json.dumps({"message": raw, "reason": reason}))
        pipe.execute()

    def recover(self):
        """Put the tasks left in the processing list back in the queue.

        Call it only when no worker is running.

        Returns:
            The number of recovered tasks.
        """
        count = 0
        while self.client.lmove(
                self.processing, self.name, src="RIGHT", dest="RIGHT"):
            count += 1
        return count

    def incr(self, field, amount=1):
        """Increase a counter in the statistics hash.

        Args:
            field: Name of the counter.
            amount: Value to add.
        """
        self.client.hincrby(self.stats, field, amount)

    def get_stats(self):
        """Return the counters as a dictionary of integers."""
        return {key: int(value)
                for key, value in self.client.hgetall(self.stats).items()}

    def failed_items(self):
        """Return the failed tasks as a list of dictionaries."""
        return [json.loads(raw)
                for raw in self.client.lrange(self.failed, 0, -1)]

    def clear(self):
        """Delete the queue, the processing and failed lists and counters."""
        self.client.delete(self.name, self.processing,
                           self.failed, self.stats)
