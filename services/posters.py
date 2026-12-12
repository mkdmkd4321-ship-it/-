import re
from urllib.parse import urljoin, urlsplit
from services.preprocessing import normalize_text

def valid(url):
    if not isinstance(url,str):
        return ""
    try:
        parts=urlsplit(url)
    except ValueError:
        return ""
    host=(parts.hostname or "").removeprefix("www.")
    if parts.netloc.lower() not in {host,"www."+host}:
        return ""
    folder={"contestkorea.com":"/admincenter/files/meet/", "wevity.com":"/upload/contest/"}.get(host)
    if not folder or parts.scheme not in ("http","https") or not parts.path.startswith(folder):
        return ""
    name=parts.path[len(folder):]
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+[.](?:jpe?g|png|webp)",name,re.I) or re.search("banner|review|logo|default|no_?image|placeholder|blank|icon",name,re.I):
        return ""
    return "https://"+parts.netloc+parts.path

def extract(doc,page,title):
    target=normalize_text(title)
    og=doc.select_one('meta[property="og:image"]')
    primary=valid(urljoin(page,og.get("content",""))) if og else ""
    og_title=(doc.select_one('meta[property="og:title"]') or {}).get("content","")
    for img in doc.select("img"):
        alt=normalize_text(img.get("alt") or img.get("title",""))
        for key in ("data-src","data-original","src"):
            candidate=valid(urljoin(page,img.get(key) or ""))
            if not candidate or urlsplit(candidate).hostname.removeprefix("www.")!=urlsplit(page).hostname.removeprefix("www."):
                continue
            if target and (alt==target or (len(target)>=5 and target in alt) or (candidate==primary and not alt and target and target in normalize_text(og_title))):
                return candidate
    return ""

def resolve(row, clients):
    from crawlers.common import PoliteSession, soup
    image = valid(row.get("image_url"))
    if image:
        return image
    for url in row.get("source_urls", {}).values():
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc not in {
            "www.contestkorea.com", "contestkorea.com", "www.wevity.com", "wevity.com"
        }:
            continue
        host = parts.hostname.removeprefix("www.")
        if host not in clients:
            clients[host] = PoliteSession()
        response = clients[host].get(url)
        if response is None:
            continue
        image = extract(soup(response), url, row["title"])
        if image:
            return image
    return ""


def backfill(rows, checkpoint=None):
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime
    from threading import Lock
    from config import KST
    from services.preprocessing import safe_date

    today = datetime.now(KST).date()
    lock = Lock()
    pending = [row for row in rows if not valid(row.get("image_url"))
               and (safe_date(row.get("deadline")) or today) >= today]
    def collect(host, fallback=False):
        client = {}
        for row in pending:
            urls = list(row.get("source_urls", {}).items())
            selected = urls[1:] if fallback else urls[:1]
            links = {k: v for k, v in selected
                     if (urlsplit(v).hostname or "").removeprefix("www.") == host}
            if not links or valid(row.get("image_url")):
                continue
            image = resolve({**row, "source_urls": links}, client)
            if image:
                with lock:
                    row["image_url"] = image
                    if checkpoint:
                        checkpoint(rows)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for fallback in (False, True):
            jobs = [pool.submit(collect, host, fallback) for host in ("contestkorea.com", "wevity.com")]
            for job in jobs:
                job.result()
