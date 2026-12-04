import argparse
import redis
from workerpool.config import load_config
from workerpool.message import Task
from workerpool.task_queue import TaskQueue
from workerpool.logger import setup_logging
def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    enq = sub.add_parser("enqueue")
    enq.add_argument("link")
    enq.add_argument("disk_path")
    sub.add_parser("dequeue")
    sub.add_parser("size")
    args = parser.parse_args()
    config = load_config("config.json")
    log = setup_logging(config.log_dir)
    queue = TaskQueue(config)
    try:
        if args.command == "enqueue":
            task = Task(args.link, args.disk_path)
            queue.enqueue(task)
            log.info("Enqueued %s -> %s", task.link, task.disk_path)
        elif args.command == "dequeue":
            task = queue.dequeue()
            if task:
                log.info("Dequeued %s -> %s", task.link, task.disk_path)
            else:
                log.info("Queue is empty")
        elif args.command == "size":
            log.info("Queue size: %d", queue.size())
    except redis.RedisError as e:
        log.error("Redis error: %s", e)
if __name__ == "__main__":
    main()