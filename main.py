import argparse
import redis
from workerpool.config import load_config
from workerpool.message import Task
from workerpool.task_queue import TaskQueue
from workerpool.logger import setup_logging
from workerpool.master import gather_tasks, publish_tasks
from workerpool.worker import run_worker
def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    enq = sub.add_parser("enqueue")
    enq.add_argument("link")
    enq.add_argument("disk_path")
    sub.add_parser("dequeue")
    sub.add_parser("size")
    sub.add_parser("gather")
    sub.add_parser("publish")
    sub.add_parser("worker")
    sub.add_parser("recover")
    sub.add_parser("status")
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
        elif args.command == "gather":
            tasks = gather_tasks(config, log)
            for task in tasks:
                print(task.to_json())
            log.info("Total tasks prepared: %d", len(tasks))
        elif args.command == "publish":
            queue.client.ping()
            tasks = gather_tasks(config, log)
            publish_tasks(queue, tasks, log)
        elif args.command == "worker":
            queue.client.ping()
            run_worker(queue, log)
        elif args.command == "recover":
            log.info("Recovered %d tasks", queue.recover())
        elif args.command == "status":
            log.info("pending=%d processing=%d failed=%d",
                     queue.client.llen(queue.name),
                     queue.client.llen(queue.processing),
                     queue.client.llen(queue.failed))
    except redis.RedisError as e:
        log.error("Redis error: %s", e)


if __name__ == "__main__":
    main()