import json
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from .message import Task
import requests
import time
BLOCKED_DOMAINS = {"pornhub.com", "xhamster.com", "xvideos.com",
                   "redtube.com", "onlyfans.com"}
BLOCKED_WORDS = ("porn", "sex", "xxx", "nimfomane", "tiava", "hentai", "xnxx")
def _find_item_list(data):
    nodes = data.get("@graph", [data]) if isinstance(data, dict) else data
    for node in nodes:
        if isinstance(node, dict) and node.get("@type") == "ItemList":
            return node
    return None
def parse_top_sites(html):
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.get_text())
        except json.JSONDecodeError:
            continue
        node = _find_item_list(data)
        if node:
            items = sorted(node["itemListElement"], key=lambda i: i["position"])
            return [urlparse(i["url"]).netloc for i in items]
    raise ValueError("ItemList not found in page")
def is_allowed(domain):
    d = domain.lower()
    return d not in BLOCKED_DOMAINS and not any(w in d for w in BLOCKED_WORDS)
def make_tasks(country, domains, download_dir="downloads", limit=20):
    tasks = []
    for domain in domains:
        if not is_allowed(domain):
            continue
        tasks.append(Task(f"https://{domain}", f"{download_dir}/{country}/{domain}.html"))
        if len(tasks) == limit:
            break
    return tasks
HEADERS = {"User-Agent": "Mozilla/5.0"}

def fetch_page(url, log):
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        log.error("Cannot fetch %s: %s", url, e)
        return None

def gather_tasks(config, log):
    all_tasks = []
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
        tasks = make_tasks(country, domains, config.download_dir, config.top_limit)
        log.info("%s: %d tasks prepared", country, len(tasks))
        all_tasks.extend(tasks)
        time.sleep(1)                    
    return all_tasks