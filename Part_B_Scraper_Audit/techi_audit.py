import csv
import json
import re
import time
import hashlib
import logging
from pathlib import Path
from datetime import datetime, date, timedelta, timezone
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.techi.com/"
ROBOTS_URL = urljoin(BASE_URL, "robots.txt")
USER_AGENT = "Mozilla/5.0 (compatible; QaisarAssessmentBot/1.0)"

MAX_ARTICLES = 20
MAX_SITEMAPS = 10
MAX_CANDIDATES = 40
REQUEST_INTERVAL = 1.0
CACHE_DAYS = 7

BASE_DIR = Path("/content/drive/MyDrive/Techabout /Part_B_Scraper_Audit")
CACHE_DIR = BASE_DIR / "techi_cache"
OUTPUT_FILE = BASE_DIR / "techi_articles.csv"
CACHE_DIR.mkdir(exist_ok=True, parents=True)

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

session = requests.Session()
session.headers.update({
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xml,text/xml,*/*"
})

last_request_time = 0.0

def cache_path(url):
    key = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return CACHE_DIR / f"{key}.json"

def fetch_url(url):
    global last_request_time
    path = cache_path(url)
    if path.exists():
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            cached_time = datetime.fromisoformat(cached["cached_at"])
            age = datetime.now(timezone.utc) - cached_time
            if age < timedelta(days=CACHE_DAYS):
                logger.info("CACHE HIT: %s", url)
                return cached["status"], cached["text"]
        except (ValueError, KeyError, OSError, json.JSONDecodeError):
            logger.warning("Invalid cache entry: %s", url)

    elapsed = time.monotonic() - last_request_time
    if last_request_time and elapsed < REQUEST_INTERVAL:
        time.sleep(REQUEST_INTERVAL - elapsed)

    try:
        response = session.get(url, timeout=(5, 15))
        last_request_time = time.monotonic()
        status = response.status_code
        text = response.text
        if status == 200:
            cached = {
                "url": url,
                "status": status,
                "text": text,
                "cached_at": datetime.now(timezone.utc).isoformat()
            }
            path.write_text(json.dumps(cached, ensure_ascii=False), encoding="utf-8")
        else:
            logger.warning("HTTP %s: %s", status, url)
        return status, text
    except requests.RequestException as error:
        logger.error("Request failed for %s: %s", url, error)
        return None, None

def load_robots():
    status, text = fetch_url(ROBOTS_URL)
    if status != 200 or not text:
        raise RuntimeError("Could not retrieve robots.txt. Scraping stopped for safety.")
    parser = RobotFileParser()
    parser.set_url(ROBOTS_URL)
    parser.parse(text.splitlines())
    return parser, text

def get_sitemap_locations(robots_text):
    sitemap_urls = []
    for line in robots_text.splitlines():
        line = line.strip()
        if line.lower().startswith("sitemap:"):
            url = line.split(":", 1)[1].strip()
            sitemap_urls.append(url)
    return sitemap_urls

def local_name(tag):
    return tag.split("}")[-1].lower()

def discover_article_urls(sitemap_urls):
    discovered = []
    visited_sitemaps = set()
    def read_sitemap(url):
        if url in visited_sitemaps or len(visited_sitemaps) >= MAX_SITEMAPS:
            return
        visited_sitemaps.add(url)
        status, content = fetch_url(url)
        if status != 200 or not content:
            return
        try:
            root = ET.fromstring(content)
        except ET.ParseError:
            logger.warning("Invalid XML sitemap: %s", url)
            return
        root_type = local_name(root.tag)
        if root_type == "sitemapindex":
            for element in root:
                for child in element:
                    if local_name(child.tag) == "loc":
                        nested_url = (child.text or "").strip()
                        if nested_url:
                            read_sitemap(nested_url)
            return
        if root_type == "urlset":
            for element in root:
                for child in element:
                    if local_name(child.tag) == "loc":
                        page_url = (child.text or "").strip()
                        if page_url:
                            discovered.append(page_url)
    for sitemap_url in sitemap_urls:
        read_sitemap(sitemap_url)
    return list(dict.fromkeys(discovered))

def parse_article_date(value, reference_date=None):
    if not value:
        return None
    if reference_date is None:
        reference_date = date.today()
    text = str(value).strip()
    cleaned = re.sub(r"^(updated|published|posted)\s*:?\s*", "", text, flags=re.I).strip()
    lower = cleaned.lower()
    if lower == "today":
        return reference_date.isoformat()
    if lower == "yesterday":
        return (reference_date - timedelta(days=1)).isoformat()
    match = re.search(r"(\d+)\s+(second|minute|hour|day|week|month|year)s?\s+ago", lower)
    if match:
        number = int(match.group(1))
        unit = match.group(2)
        if unit == "second": delta = timedelta(seconds=number)
        elif unit == "minute": delta = timedelta(minutes=number)
        elif unit == "hour": delta = timedelta(hours=number)
        elif unit == "day": delta = timedelta(days=number)
        elif unit == "week": delta = timedelta(weeks=number)
        elif unit == "month": delta = timedelta(days=number * 30)
        else: delta = timedelta(days=number * 365)
        return (reference_date - delta).isoformat()
    try:
        normalized = cleaned.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        return parsed.date().isoformat()
    except ValueError:
        pass
    formats = ["%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y"]
    for fmt in formats:
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    try:
        parsed = parsedate_to_datetime(cleaned)
        return parsed.date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return None

ARTICLE_TYPES = {"Article", "NewsArticle", "BlogPosting", "ReportageNewsArticle", "AnalysisNewsArticle"}

def find_article_object(data):
    if isinstance(data, list):
        for item in data:
            result = find_article_object(item)
            if result: return result
    elif isinstance(data, dict):
        types = data.get("@type", [])
        if isinstance(types, str): types = [types]
        if any(item in ARTICLE_TYPES for item in types):
            return data
        if "@graph" in data:
            return find_article_object(data["@graph"])
    return None

def extract_json_ld(soup):
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or script.get_text())
            article = find_article_object(data)
            if article: return article
        except (json.JSONDecodeError, TypeError):
            continue
    return {}

def meta_content(soup, *names):
    for name in names:
        tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
        if tag and tag.get("content"):
            return tag["content"].strip()
    return None

def extract_author(article, soup):
    author = article.get("author")
    if isinstance(author, list): author = author[0] if author else None
    if isinstance(author, dict):
        author = author.get("name") or author.get("url")
    if isinstance(author, str) and author.strip():
        return author.strip()
    return meta_content(soup, "author", "article:author", "parsely-author") or None

def extract_category(article, soup):
    sections = article.get("articleSection")
    if isinstance(sections, list): sections = sections[0] if sections else None
    if isinstance(sections, str) and sections.strip():
        return sections.strip()
    category = meta_content(soup, "article:section", "category")
    if category: return category
    for link in soup.find_all("a"):
        rel = link.get("rel", [])
        if isinstance(rel, str): rel = rel.split()
        if "category" in rel:
            value = link.get_text(" ", strip=True)
            if value: return value
    return None

def extract_date(soup, article):
    for tag in soup.find_all(["time", "span", "div"]):
        text = tag.get_text(" ", strip=True)
        if text and re.search(r"\b(today|yesterday|\d+\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\s+ago)\b", text, flags=re.I):
            return text, parse_article_date(text)
    value = article.get("datePublished") or article.get("dateCreated")
    if value: return str(value), parse_article_date(value)
    value = article.get("dateModified")
    if value: return str(value), parse_article_date(value)
    tag = soup.find("time")
    if tag:
        value = tag.get("datetime") or tag.get_text(" ", strip=True)
        if value: return value, parse_article_date(value)
    value = meta_content(soup, "article:published_time", "article:modified_time", "date", "pubdate")
    if value: return value, parse_article_date(value)
    return None, None

def is_same_site(url):
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and parsed.hostname in {"techi.com", "www.techi.com"} and not parsed.query

def extract_article(url, robots):
    if not is_same_site(url): return None
    if not robots.can_fetch(USER_AGENT, url):
        logger.warning("Blocked by robots.txt: %s", url)
        return None
    status, html = fetch_url(url)
    if status != 200 or not html: return None
    soup = BeautifulSoup(html, "html.parser")
    article = extract_json_ld(soup)
    title = article.get("headline") or meta_content(soup, "og:title", "twitter:title")
    if not title:
        h1 = soup.find("h1")
        if h1: title = h1.get_text(" ", strip=True)
    og_type = meta_content(soup, "og:type")
    article_types = article.get("@type", [])
    if isinstance(article_types, str): article_types = [article_types]
    valid_article = bool(title) and (any(t in ARTICLE_TYPES for t in article_types) or og_type == "article")
    if not valid_article:
        logger.info("Skipped non-article page: %s", url)
        return None
    author = extract_author(article, soup)
    category = extract_category(article, soup)
    date_text, date_iso = extract_date(soup, article)
    path = urlparse(url).path.rstrip("/")
    slug = path.split("/")[-1] if path else ""
    return {
        "url": url,
        "slug": slug,
        "title": title.strip() if title else None,
        "category": category,
        "author_handle": author,
        "date_text": date_text,
        "date_iso": date_iso
    }

def run_scraper():
    logger.info("Starting TECHi metadata audit")
    robots, robots_text = load_robots()
    sitemap_urls = get_sitemap_locations(robots_text)
    if not sitemap_urls:
        logger.warning("No sitemap locations found in robots.txt")
        return
    logger.info("Discovered %d sitemap(s)", len(sitemap_urls))
    candidate_urls = discover_article_urls(sitemap_urls)
    logger.info("Discovered %d unique URLs", len(candidate_urls))
    results = []
    for url in candidate_urls[:MAX_CANDIDATES]:
        if len(results) >= MAX_ARTICLES: break
        article = extract_article(url, robots)
        if article:
            results.append(article)
            logger.info("Article collected: %s", article["title"])
    columns = ["url", "slug", "title", "category", "author_handle", "date_text", "date_iso"]
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
    logger.info("Finished. Collected %d articles", len(results))
    logger.info("Output: %s", OUTPUT_FILE)

if __name__ == "__main__":
    try:
        run_scraper()
    except Exception:
        logger.exception("Scraper stopped due to an unexpected error")
