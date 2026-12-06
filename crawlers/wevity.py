"""Wevity crawler based on live URL and visible-label patterns."""
from __future__ import annotations
import logging, re
from urllib.parse import urlparse
from .common import PoliteSession, soup, text, absolute, date_range
LOG = logging.getLogger(__name__)
BASE = "https://www.wevity.com/"
LIST_URLS = ["https://www.wevity.com/?c=find&cidx=&gbn=list&gub=&mode=ing&s=1", "https://www.wevity.com/?c=find&cidx=&gbn=list&gub=&mode=future&s=1"]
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
    img = doc.find("img", alt=re.compile(re.escape(title[:12]), re.I)) or doc.find("img")
    image = absolute(url, img.get("src") or img.get("data-src")) if img else ""
    return {"title":title,"host":labels.get("host",""),"organizer":"","image_url":image,"source":["위비티"],"source_urls":{"위비티":url},"source_url":url,"category_raw":labels.get("category",""),"major_tags":[],"eligibility_raw":labels.get("audience",""),"participation":"","location":"","online":None,"start_date":start,"deadline":end,"total_prize_raw":labels.get("reward",""),"total_prize_won":None,"top_prize_raw":labels.get("top_reward",""),"top_prize_won":None,"benefits":"","description":body[-5000:],"official_url":official,"official_link_type":item_type,"application_url":"","field_source":"원문 표시 항목은 원문 수집; 관심 분야·전공 분류는 자동 추론","first_seen":"","updated_at":""}

def crawl(max_pages: int=5, max_details: int=120, client: PoliteSession|None=None, known_urls:set[str]|None=None, refresh_existing:bool=True) -> list[dict]:
    client=client or PoliteSession(); items=[]; seen=set()
    known_urls=known_urls or set()
    queue=list(LIST_URLS); visited=set()
    while queue and len(visited)<max_pages*len(LIST_URLS):
        listing=queue.pop(0)
        if listing in visited: continue
        visited.add(listing); r=client.get(listing)
        if not r: continue
        doc=soup(r); found=[]
        for a in doc.find_all("a",href=True):
            url=absolute(BASE,a.get("href"))
            if _detail_url(url) and url not in seen: seen.add(url); found.append(url)
            elif url and "wevity.com" in urlparse(url).netloc and "gbn=list" in url and "gp=" in url and url not in visited and len(visited)+len(queue)<max_pages*len(LIST_URLS): queue.append(url)
        for url in found:
            if not refresh_existing and url in known_urls: continue
            if len(items)>=max_details: return items
            item=_parse_detail(client,url)
            if item: items.append(item)
    return items
