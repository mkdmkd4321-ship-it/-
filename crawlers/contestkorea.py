"""Contest Korea crawler using observed URL families and visible text."""
from __future__ import annotations
import re
from urllib.parse import urlparse, parse_qs
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from .common import PoliteSession, soup, text, absolute, date_range
BASE="https://www.contestkorea.com/"
LIST_URL=BASE+"index.php?Txt_key=all&Txt_sortkey=a.int_sort&Txt_sortword=desc&displayrow=12&int_gbn=1&page={page}"
def _detail_url(url: str) -> bool:
    p=urlparse(url); return p.netloc.endswith("contestkorea.com") and p.path.endswith("/sub/view.php") and "str_no" in parse_qs(p.query)
def _listing_identity(url: str) -> str:
    values=parse_qs(urlparse(url).query).get("str_no") or []
    return "str_no:"+values[0] if values else url.rstrip("/").lower()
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
    from services.posters import extract
    image = extract(doc,url,title)
    official_path=urlparse(official).path.strip("/") if official else ""
    link_type=("기관 홈페이지" if len(official_path.split("/"))<=2 else "공식 안내 페이지") if official else "확인 불가"
    return {"title":title,"host":host,"organizer":"","image_url":image,"source":["콘테스트코리아"],"source_urls":{"콘테스트코리아":url},"source_url":url,"category_raw":_field(body,r"분야|공모분야",r"주최|주관|접수기간|참가대상"),"major_tags":[],"eligibility_raw":_field(body,r"참가대상|응모자격",r"접수기간|주최|시상내역"),"participation":"","location":"","online":None,"start_date":start,"deadline":end,"total_prize_raw":_field(body,r"총\s*상금|시상내역",r"1등|최우수|우수|공식|접수"),"total_prize_won":None,"top_prize_raw":"","top_prize_won":None,"benefits":"","description":body[-5000:],"official_url":official,"official_link_type":link_type,"application_url":application,"field_source":"원문 표시 항목은 원문 수집; 관심 분야·전공 분류는 자동 추론","first_seen":"","updated_at":""}

def _label_value(node) -> str:
    if not node:
        return ""
    label = node.find("strong")
    value = text(node)
    if label:
        value = value.replace(text(label), "", 1)
    return re.sub(r"^[\s.·:：]+", "", value).strip()

def _card_dates(card, period_raw: str) -> tuple[str, str]:
    """Use the listing's D-day as the authoritative year for month/day dates."""
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    explicit = date_range(period_raw)
    if explicit != ("", ""):
        return explicit
    day_node = card.select_one(".d-day .day")
    day_text = text(day_node)
    match = re.search(r"D\s*([+-])\s*(\d+)", day_text, re.I)
    if not match:
        return (today.isoformat(), today.isoformat()) if day_text.upper() in {"D-DAY", "D-0"} else ("", "")
    offset = int(match.group(2)) * (1 if match.group(1) == "-" else -1)
    end_date = today + timedelta(days=offset)
    numbers = re.findall(r"(\d{1,2})\s*[.]\s*(\d{1,2})", period_raw)
    start_date = ""
    if len(numbers) >= 2:
        month, day = map(int, numbers[0])
        year = end_date.year - (1 if (month, day) > (end_date.month, end_date.day) else 0)
        try:
            start_date = date(year, month, day).isoformat()
        except ValueError:
            pass
    return start_date, end_date.isoformat()

def _parse_listing_page(response) -> list[dict]:
    """Parse every contest card in the source's current-contests listing form."""
    doc = soup(response)
    listing = doc.select_one("form#frm")
    if not listing:
        return []
    rows = []
    for card in listing.select("li"):
        title_box = card.select_one(".title")
        anchor = title_box.find("a", href=True) if title_box else None
        url = absolute(BASE, anchor.get("href")) if anchor else ""
        if not url or not _detail_url(url):
            continue
        title_node = anchor.select_one(".txt")
        title = text(title_node) or text(anchor)
        if not title:
            continue
        category = " · ".join(text(node) for node in anchor.select(".category"))
        host_node = card.select_one("ul.host li.icon_1")
        audience_node = card.select_one("ul.host li.icon_2")
        date_node = card.select_one(".date-detail .step-1")
        period_raw = text(date_node)
        period_raw = re.sub(r"^접수\s*", "", period_raw).strip()
        start, end = _card_dates(card, period_raw)
        status = text(card.select_one(".d-day .condition"))
        rows.append({
            "title": title, "host": _label_value(host_node), "organizer": "",
            "image_url": "", "source": ["콘테스트코리아"],
            "source_urls": {"콘테스트코리아": url}, "source_url": url,
            "category_raw": category, "source_category_raw": category,
            "major_tags": [], "eligibility_raw": _label_value(audience_node),
            "participation": "", "location": "", "online": None,
            "start_date": start, "deadline": end, "period_raw": period_raw,
            "listing_status": status, "total_prize_raw": "",
            "total_prize_won": None, "top_prize_raw": "", "top_prize_won": None,
            "benefits": "", "description": "", "official_url": "",
            "official_link_type": "상세 페이지에서 확인", "application_url": "",
            "field_source": "콘테스트코리아 목록 표시 정보",
            "first_seen": "", "updated_at": "",
        })
    return rows
def crawl(max_pages: int|None=None,max_details: int|None=None,client: PoliteSession|None=None,known_urls:set[str]|None=None,refresh_existing:bool=True, report=None)->list[dict]:
    report = {} if report is None else report
    report.update(found=0, failed=False, more=False, pages=0, advertised_count=0)
    client=client or PoliteSession(); items=[]; seen=set()
    boards = (("a.str_aedate", "asc"), ("a.str_asdate", "desc"))
    for sort_key, direction in boards:
        page = last_page = 1
        while page <= last_page and (max_pages is None or page <= max_pages):
            url = LIST_URL.format(page=page).replace("a.int_sort", sort_key).replace("desc", direction)
            response = client.get(url)
            if response is None:
                report["failed"] = True
                break
            report["pages"] += 1
            doc = soup(response)
            listing = doc.select_one("form#frm")
            if listing is None:
                report["failed"] = True
                break
            for node in listing.select('a[href*="page="], button[onclick*="page="]'):
                link = node.get("href") or node.get("onclick", "")
                match = re.search(r"[?&]page=(\d+)", link)
                if match:
                    last_page = max(last_page, int(match[1]))
            for item in _parse_listing_page(response):
                if item["listing_status"] not in {"접수중", "마감임박", "접수예정"}:
                    continue
                key = _listing_identity(item["source_url"])
                if key in seen:
                    continue
                seen.add(key)
                items.append(item)
            page += 1
        if page <= last_page:
            report["more"] = True
    report["found"] = len(items)
    if max_details is not None and len(items) > max_details:
        report["more"] = True
    return items[:max_details]
