"""Master: collect top sites from Semrush and publish download tasks."""
import json
import time
from urllib.parse import urlparse

import redis
import requests
from bs4 import BeautifulSoup

from .message import Task

BLOCKED_DOMAINS = {"pornhub.com", "xhamster.com", "xvideos.com",
                   "redtube.com", "onlyfans.com"}
BLOCKED_WORDS = ("porn", "sex", "xxx", "nimfomane", "tiava", "hentai", "xnxx")
HEADERS = {"User-Agent": "Mozilla/5.0"}


def _find_item_list(data):
    """Find the ``ItemList`` node in JSON-LD data.

    Args:
        data: Parsed JSON-LD (a dict with ``@graph`` or a list of nodes).

    Returns:
        The ``ItemList`` dictionary, or ``None`` if there is none.
    """
    nodes = data.get("@graph", [data]) if isinstance(data, dict) else data
    for node in nodes:
        if isinstance(node, dict) and node.get("@type") == "ItemList":
            return node
    return None


def parse_top_sites(html):
    """Extract the ranked domains from a Semrush country page.

    Args:
        html: HTML of the page.

    Returns:
        List of domain names ordered by position.

    Raises:
        ValueError: If the page contains no ``ItemList``.
    """
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.get_text())
        except json.JSONDecodeError:
            continue
        node = _find_item_list(data)
        if node:
            items = sorted(
                node["itemListElement"],
                key=lambda i: i["position"])
            return [urlparse(i["url"]).netloc for i in items]
    raise ValueError("ItemList not found in page")


def is_allowed(domain):
    """Tell whether a domain may be downloaded (not blocked).

    Args:
        domain: Domain name to check.

    Returns:
        ``True`` if the domain is allowed, ``False`` otherwise.
    """
    d = domain.lower()
    return d not in BLOCKED_DOMAINS and not any(w in d for w in BLOCKED_WORDS)


def make_tasks(country, domains, download_dir="downloads", limit=20):
    """Create download tasks for the allowed domains of a country.

    Args:
        country: Country code, used as sub-folder name.
        domains: Domains in ranking order.
        download_dir: Root folder for the saved pages.
        limit: Maximum number of tasks to create.

    Returns:
        List of ``Task`` objects.
    """
    tasks = []
    for domain in domains:
        if not is_allowed(domain):
            continue
        tasks.append(
            Task(
                f"https://{domain}",
                f"{download_dir}/{country}/{domain}.html"))
        if len(tasks) == limit:
            break
    return tasks


def fetch_page(url, log):
    """Download a page and return its text.

    Args:
        url: Address of the page.
        log: Logger used to report errors.

    Returns:
        The page HTML, or ``None`` if the request failed.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        log.error("Cannot fetch %s: %s", url, e)
        return None


def gather_tasks(config, log):
    """Build the tasks for every configured country.

    Args:
        config: A ``Config`` with the countries and limits.
        log: Logger used to report progress.

    Returns:
        List of ``Task`` objects for all countries.
    """
    all_tasks = []
    blocked = 0
    started = time.monotonic()
    for country in config.countries:
        url = f"https://www.semrush.com/trending-websites/{country}/all"
        html = fetch_page(url, log)
        if html is None:
            continue
        try:
            domains = parse_top_sites(html)
        except ValueError as e:
            log.error("%s: %s", country, e)
            continue
        blocked += sum(1 for d in domains if not is_allowed(d))
        tasks = make_tasks(
            country,
            domains,
            config.download_dir,
            config.top_limit)
        log.info("%s: %d tasks prepared", country, len(tasks))
        all_tasks.extend(tasks)
        time.sleep(1)
    log.info("Master summary: %d countries, %d tasks prepared, "
             "%d blocked domains filtered, %.1f s",
             len(config.countries), len(all_tasks), blocked,
             time.monotonic() - started)
    return all_tasks


def enqueue_with_retry(queue, task, log, attempts=3):
    """Enqueue a task, retrying when Redis fails.

    Args:
        queue: The ``TaskQueue`` to publish to.
        task: The ``Task`` to enqueue.
        log: Logger used to report problems.
        attempts: Maximum number of attempts.

    Returns:
        ``True`` if the task was enqueued, ``False`` otherwise.
    """
    for i in range(attempts):
        try:
            queue.enqueue(task)
            log.info("Enqueued %s -> %s", task.link, task.disk_path)
            return True
        except redis.RedisError as e:
            log.warning("Enqueue failed (%d/%d) for %s: %s",
                        i + 1, attempts, task.link, e)
            if i < attempts - 1:
                time.sleep(2 ** i)
    log.error("Giving up on %s", task.link)
    return False


def publish_tasks(queue, tasks, log):
    """Publish all tasks to the queue.

    Args:
        queue: The ``TaskQueue`` to publish to.
        tasks: Iterable of ``Task`` objects.
        log: Logger used to report progress.

    Returns:
        The number of tasks successfully published.
    """
    ok = 0
    started = time.monotonic()
    for task in tasks:
        if enqueue_with_retry(queue, task, log):
            ok += 1
    log.info("Published %d/%d tasks (%d failed) in %.1f s",
             ok, len(tasks), len(tasks) - ok, time.monotonic() - started)
    return ok