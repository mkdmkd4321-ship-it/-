"""Contest Korea crawler using observed URL families and visible text."""
from __future__ import annotations
import re
from urllib.parse import urlparse, parse_qs
from .common import PoliteSession, soup, text, absolute, date_range
BASE="https://www.contestkorea.com/"
LIST_URL=BASE+"index.php?Txt_key=all&Txt_sortkey=a.int_sort&Txt_sortword=desc&displayrow=12&int_gbn=1&page={page}"
def _detail_url(url: str) -> bool:
    p=urlparse(url); return p.netloc.endswith("contestkorea.com") and p.path.endswith("/sub/view.php") and "str_no" in parse_qs(p.query)
def _field(body: str,label: str,following: str) -> str:
    m=re.search(r"(?:"+label+r")\s*[:：]?\s*(.*?)(?=(?:"+following+r")\s*[:：]?|$)",body,re.I)
    return (m.group(1) or "").strip() if m else ""
def _parse_detail(client: PoliteSession,url: str) -> dict|None:
    r=client.get(url)
    if not r: return None
    doc=soup(r); title=text(doc.find("h1") or doc.find("h2") or doc.title)
    if not title: return None
    body=text(doc); host=_field(body,r"주최(?:\s*기관)?",r"주관|접수기간|참가대상|응모자격")
    period=_field(body,r"접수기간|응모기간",r"참가대상|응모자격|시상내역|주최"); start,end=date_range(period)
    official=application=""
    for a in doc.find_all("a",href=True):
        label=text(a); href=absolute(url,a.get("href")); domain=urlparse(href).netloc.lower()
        if not href or not domain or "contestkorea.com" in domain: continue
        if not official and re.search(r"홈페이지|공식\s*(사이트|페이지|공고)",label): official=href
        if not application and re.search(r"접수|신청|응모|참가",label): application=href
    img=doc.find("img",src=re.compile(r"(upload|editor|poster|view|image)",re.I)) or doc.find("img")
    image=absolute(url,img.get("src") or img.get("data-src")) if img else ""
    official_path=urlparse(official).path.strip("/") if official else ""
    link_type=("기관 홈페이지" if len(official_path.split("/"))<=2 else "공식 안내 페이지") if official else "확인 불가"
    return {"title":title,"host":host,"organizer":"","image_url":image,"source":["콘테스트코리아"],"source_urls":{"콘테스트코리아":url},"source_url":url,"category_raw":_field(body,r"분야|공모분야",r"주최|주관|접수기간|참가대상"),"major_tags":[],"eligibility_raw":_field(body,r"참가대상|응모자격",r"접수기간|주최|시상내역"),"participation":"","location":"","online":None,"start_date":start,"deadline":end,"total_prize_raw":_field(body,r"총\s*상금|시상내역",r"1등|최우수|우수|공식|접수"),"total_prize_won":None,"top_prize_raw":"","top_prize_won":None,"benefits":"","description":body[-5000:],"official_url":official,"official_link_type":link_type,"application_url":application,"field_source":"원문 표시 항목은 원문 수집; 관심 분야·전공 분류는 자동 추론","first_seen":"","updated_at":""}
def crawl(max_pages: int=5,max_details: int=120,client: PoliteSession|None=None,known_urls:set[str]|None=None,refresh_existing:bool=True)->list[dict]:
    client=client or PoliteSession(); items=[]; seen=set(); known_urls=known_urls or set()
    for page in range(1,max_pages+1):
        r=client.get(LIST_URL.format(page=page))
        if not r: break
        found=[]
        for a in soup(r).find_all("a",href=True):
            url=absolute(BASE,a.get("href"))
            if _detail_url(url) and url not in seen: seen.add(url); found.append(url)
        if not found: break
        for url in found:
            if not refresh_existing and url in known_urls: continue
            if len(items)>=max_details: return items
            item=_parse_detail(client,url)
            if item: items.append(item)
    return items
