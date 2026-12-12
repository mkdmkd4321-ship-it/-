"""Wevity crawler based on live URL and visible-label patterns."""
from __future__ import annotations
import logging, re
from datetime import datetime, timedelta
from config import KST
from urllib.parse import urlparse, parse_qs
from .common import PoliteSession, soup, text, absolute, date_range
LOG = logging.getLogger(__name__)
BASE = "https://www.wevity.com/"
LIST_URLS = ["https://www.wevity.com/?c=find&s=1&mode=ing&gp=1", "https://www.wevity.com/?c=find&s=1&mode=future&gp=1"]
def _detail_url(url: str) -> bool:
    # Current Wevity list links use gbn=view (older pages used viewok).
    return "ix=" in url and ("gbn=view" in url or "gbn=viewok" in url) and urlparse(url).netloc.endswith("wevity.com")

def _parse_detail(client: PoliteSession, url: str) -> dict | None:
    r = client.get(url)
    if not r: return None
    doc = soup(r); title_node = doc.find("h6") or doc.find(["h1", "h2", "h3", "h4", "h5"]) or doc.find("title"); title = text(title_node)
    if not title or title.lower().startswith("공모전 대외활동"): return None
    content_node=title_node
    for _ in range(8):
        if content_node and "접수기간" in text(content_node) and title in text(content_node): break
        content_node=content_node.parent if content_node else None
    body=text(content_node or doc); labels = {}
    patterns = {
        "host": r"주최\s*/\s*주관\s*(.*?)(?=후원\s*/\s*협찬|접수기간|분야|응모대상|$)",
        "period": r"접수기간\s*(.*?)(?=총\s*상금|1등\s*상금|홈페이지|첨부파일|$)",
        "reward": r"총\s*상금\s*(.*?)(?=1등\s*상금|홈페이지|첨부파일|$)",
        "top_reward": r"1등\s*상금\s*(.*?)(?=홈페이지|첨부파일|$)",
        "audience": r"응모대상\s*(.*?)(?=주최\s*/\s*주관|후원\s*/\s*협찬|접수기간|$)",
        "category": r"분야\s*(.*?)(?=응모대상|주최\s*/\s*주관|접수기간|$)"}
    for key, pattern in patterns.items():
        m = re.search(pattern, body, re.I)
        if m: labels[key] = m.group(1).strip()
    start, end = date_range(labels.get("period", "")); official = ""; item_type="확인 불가"
    excluded=("wevity.com","facebook.com","instagram.com","youtube.com","twitter.com","x.com","kakao.com")
    for a in doc.find_all("a", href=True):
        href=absolute(url,a.get("href")); host=urlparse(href).netloc.lower()
        context=text(a.parent).lower() if a.parent else ""
        if href and "홈페이지" in context and host and not any(domain in host for domain in excluded):
            official=href; path=urlparse(href).path.strip("/")
            item_type="기관 홈페이지" if len(path.split("/"))<=2 else "공식 안내 페이지"
            break
    from services.posters import extract
    image = extract(doc,url,title)
    return {"title":title,"host":labels.get("host",""),"organizer":"","image_url":image,"source":["위비티"],"source_urls":{"위비티":url},"source_url":url,"category_raw":labels.get("category",""),"major_tags":[],"eligibility_raw":labels.get("audience",""),"participation":"","location":"","online":None,"start_date":start,"deadline":end,"total_prize_raw":labels.get("reward",""),"total_prize_won":None,"top_prize_raw":labels.get("top_reward",""),"top_prize_won":None,"benefits":"","description":body[-5000:],"official_url":official,"official_link_type":item_type,"application_url":"","field_source":"원문 표시 항목은 원문 수집; 관심 분야·전공 분류는 자동 추론","first_seen":"","updated_at":""}

def _listing_rows(doc):
    from services.posters import valid

    today = datetime.now(KST).date()
    for card in doc.select("li"):
        summary = card.find("div", class_=["tit", "hide-info"], recursive=False)
        anchor = summary.find("a", href=True) if summary else None
        url = absolute(BASE, anchor["href"]) if anchor else ""
        if not _detail_url(url):
            continue
        title = " ".join(str(part).strip() for part in anchor.find_all(string=True, recursive=False)).strip()
        if not title:
            continue
        category = re.sub(r"^분야\s*:\s*", "", text(card.select_one(".sub-tit, .hide-cat")))
        timing = text(card.select_one(".day, .hide-dday"))
        status = text(card.select_one(".day .dday"))
        match = re.search(r"D\s*-\s*(\d+)|D\s*-?\s*DAY", timing, re.I)
        deadline = ""
        if match and "예정" not in status and "마감" not in status:
            deadline = (today + timedelta(days=int(match[1] or 0))).isoformat()
        image = card.find("img")
        poster = valid(absolute(BASE, image.get("src"))) if image and text(anchor) == image.get("alt") else ""
        yield {
            "title": title, "host": text(card.select_one(".organ")),
            "source": ["위비티"], "source_urls": {"위비티": url}, "source_url": url,
            "image_url": poster, "category_raw": category, "source_category_raw": category,
            "deadline": deadline, "listing_status": status, "field_source": "위비티 목록 표시 정보",
        }


def crawl(max_pages=None, max_details=None, client=None, known_urls=None,
          refresh_existing=True, report=None):
    report = {} if report is None else report
    report.update(found=0, failed=False, more=False, pages=0)
    client = client or PoliteSession()
    records = {}
    queue = [(mode, 1) for mode in ("ing", "future")]
    visited = set()
    while queue:
        mode, page = queue.pop(0)
        if (mode, page) in visited or (max_pages is not None and page > max_pages):
            continue
        visited.add((mode, page))
        listing = f"{BASE}?c=find&s=1&mode={mode}&gp={page}"
        response = client.get(listing)
        if response is None:
            report["failed"] = True
            continue
        report["pages"] += 1
        doc = soup(response)
        for row in _listing_rows(doc):
            key = parse_qs(urlparse(row["source_url"]).query)["ix"][0]
            prior = records.get(key, {})
            records[key] = {**prior, **{k: v for k, v in row.items() if v or k not in prior}}
        for anchor in doc.select('a[href*="gp="]'):
            query = parse_qs(urlparse(absolute(BASE, anchor["href"])).query)
            value = query.get("gp", [""])[0]
            if "ix" not in query and query.get("mode") == [mode] and value.isdecimal():
                target = (mode, int(value))
                if target not in visited and target not in queue:
                    queue.append(target)
    rows = list(records.values())
    report["found"] = len(rows)
    report["more"] = max_details is not None and len(rows) > max_details
    return rows[:max_details]
