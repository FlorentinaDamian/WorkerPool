import redis
from .message import Task
import json
class TaskQueue:
    def __init__(self, config):
        self.name = config.queue_name
        self.client = redis.Redis(
            host=config.redis_host,
            port=config.redis_port,
            db=config.redis_db,
            decode_responses=True,
        )
        self.processing = self.name + ":processing"
        self.failed = self.name + ":failed"
    def enqueue(self, task):
        self.client.lpush(self.name, task.to_json())
    def dequeue(self):
        raw=self.client.rpop(self.name)
        if raw is None:                         
            return None
        return Task.from_json(raw)
    def size(self):
        return self.client.llen(self.name)
    def reserve(self, timeout=2):
        return self.client.blmove(self.name, self.processing, timeout,
                                  src="RIGHT", dest="LEFT")

    def ack(self, raw):
        self.client.lrem(self.processing, 1, raw)

    def fail(self, raw, reason):
        pipe = self.client.pipeline()
        pipe.lrem(self.processing, 1, raw)
        pipe.lpush(self.failed, json.dumps({"message": raw, "reason": reason}))
        pipe.execute()

    def recover(self):
        count = 0
        while self.client.lmove(self.processing, self.name, src="RIGHT", dest="RIGHT"):
            count += 1
        return count