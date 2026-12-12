"""Conservative shared HTTP, robots, and HTML extraction helpers."""
from __future__ import annotations
import logging, re, time
from datetime import datetime
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup

LOG = logging.getLogger(__name__)
UA = "GongmoFitStudentProject/1.0 (polite public listing reader)"
KST = ZoneInfo("Asia/Seoul")

class PoliteSession:
    def __init__(self, delay: float = 1.25, timeout: int = 15):
        self.blocked=False
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.5"})
        self.delay, self.timeout, self.last = delay, timeout, 0.0
        self.robots: dict[str, RobotFileParser] = {}

    def allowed(self, url: str) -> bool:
        p = urlparse(url); root = f"{p.scheme}://{p.netloc}"
        if root not in self.robots:
            rp = RobotFileParser(urljoin(root, "/robots.txt"))
            try:
                r = self.session.get(rp.url, timeout=self.timeout)
                if r.status_code == 404:
                    # No published robots file means there are no declared path rules.
                    rp.parse([])
                elif r.status_code >= 400:
                    LOG.warning("robots.txt unavailable (%s); failing closed for %s", r.status_code, root)
                    rp.parse(["User-agent: *", "Disallow: /"])
                else: rp.parse(r.text.splitlines())
            except requests.RequestException as exc:
                LOG.warning("robots.txt check failed for %s: %s", root, exc)
                rp.parse(["User-agent: *", "Disallow: /"])
            self.robots[root] = rp
        return self.robots[root].can_fetch(UA, url)

    def get(self, url: str) -> requests.Response | None:
        if self.blocked or not self.allowed(url):
            LOG.info("robots policy disallows URL: %s", url); return None
        wait = self.delay - (time.monotonic() - self.last)
        if wait > 0: time.sleep(wait)
        for attempt in range(2):
            try:
                r = self.session.get(url, timeout=self.timeout); self.last = time.monotonic()
                if r.status_code in (403, 429):
                    self.blocked=True
                    LOG.warning("Access restricted (%s); stopping source: %s", r.status_code, url); return None
                r.raise_for_status(); return r
            except requests.RequestException as exc:
                LOG.warning("Request failed (attempt %s) %s: %s", attempt + 1, url, exc)
                if attempt == 0: time.sleep(2)
        return None

def soup(response: requests.Response) -> BeautifulSoup:
    response.encoding = response.apparent_encoding or "utf-8"
    return BeautifulSoup(response.text, "html.parser")
def text(node) -> str:
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)) if node else ""
def absolute(base: str, value: str | None) -> str:
    return urljoin(base, value.strip()) if value and value.strip() and not value.strip().lower().startswith(("javascript:", "mailto:", "#")) else ""
def parse_date(value: str) -> str:
    m = re.search(r"(20\d{2})\s*[.년/-]\s*(\d{1,2})\s*[.월/-]\s*(\d{1,2})", value or "")
    if not m: return ""
    try: return datetime(int(m[1]), int(m[2]), int(m[3]), tzinfo=KST).date().isoformat()
    except ValueError: return ""
def date_range(value: str) -> tuple[str, str]:
    dates = re.findall(r"20\d{2}\s*[.년/-]\s*\d{1,2}\s*[.월/-]\s*\d{1,2}", value or "")
    parsed = [parse_date(x) for x in dates]; parsed = [x for x in parsed if x]
    return (parsed[0], parsed[1]) if len(parsed) > 1 else ("", parsed[0] if parsed else "")
