import redis
from .message import Task
class TaskQueue:
    def __init__(self, config):
        self.name = config.queue_name
        self.client = redis.Redis(
            host=config.redis_host,
            port=config.redis_port,
            db=config.redis_db,
            decode_responses=True,
        )
    def enqueue(self, task):
        self.client.lpush(self.name, task.to_json())
    def dequeue(self):
        raw=self.client.rpop(self.name)
        if raw is None:                         
            return None
        return Task.from_json(raw)
    def size(self):
        return self.client.llen(self.name)