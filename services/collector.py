"""Preserve last good snapshot if neither source yields a usable refresh."""
from datetime import datetime
import json
from zoneinfo import ZoneInfo
from crawlers import contestkorea,wevity
from services.deduplication import merge
from services.storage import read,write
from services.posters import backfill
KST=ZoneInfo("Asia/Seoul")
def update(path="data/contests.json",max_pages=None,max_details=None)->tuple[int,list[str]]:
    previous=read(path); gathered=[]; failures=[]
    now_dt=datetime.now(KST); full_scan=True
    if previous.get("last_full_scan"):
        try: full_scan=(now_dt-datetime.fromisoformat(previous["last_full_scan"])).total_seconds()>=6*60*60
        except ValueError: full_scan=True
    known_urls={url for item in previous.get("items",[]) if item.get("image_url") for url in (item.get("source_urls",{}) or {}).values()}
    for name,fn in (("콘테스트코리아",contestkorea.crawl),("위비티",wevity.crawl)):
        try:
            report={}
            rows=fn(report=report,max_pages=max_pages,max_details=max_details,known_urls=known_urls,refresh_existing=full_scan)
            if rows: gathered.extend(rows)
            if report["failed"] or not report["found"]: failures.append(f"{name}: 접근 거부, robots 차단 또는 수집 결과 없음")
        except Exception as exc: failures.append(f"{name}: {type(exc).__name__}: {exc}")
    if not gathered: return len(previous.get("items",[])),failures or ["이번 증분 실행에서 신규 항목이 없었습니다."]
    old={}
    for row in previous.get("items",[]): old[(row.get("title","").casefold(),row.get("deadline",""))]=row
    now=datetime.now(KST).isoformat(timespec="seconds")
    for row in gathered:
        key=(row.get("title","").casefold(),row.get("deadline","")); prior=old.get(key,{})
        row["first_seen"]=prior.get("first_seen") or now
        row["updated_at"]=prior.get("updated_at") or now
        if prior:
            before={k:v for k,v in prior.items() if k not in ("updated_at","first_seen")}
            after={k:v for k,v in row.items() if k not in ("updated_at","first_seen")}
            if before != after: row["updated_at"]=now
    for row in gathered:
        key=(row["title"].casefold(),row.get("deadline",""))
        if key in old and row.get("image_url"):
            old[key]["image_url"]=row.get("image_url","")
    combined=merge(gathered+list(old.values()))
    fresh_images={url:row["image_url"] for row in gathered if row.get("image_url") for url in row.get("source_urls",{}).values()}
    for row in combined:
        urls=list(row.get("source_urls",{}).values())
        refreshed=[fresh_images[url] for url in urls if url in fresh_images]
        if refreshed:
            row["image_url"]=next((value for value in refreshed if value), "" if len(refreshed)==len(urls) else row.get("image_url",""))
    backfill(combined)
    old_payload={json.dumps(x,ensure_ascii=False,sort_keys=True) for x in previous.get("items",[])}
    new_payload={json.dumps(x,ensure_ascii=False,sort_keys=True) for x in combined}
    # Record a full-scan attempt once at least one source returned usable records.
    # Failed sources are retried for newly listed URLs on every run and detail pages
    # are revisited on the next 6-hour full pass.
    last_full_scan=now if full_scan else previous.get("last_full_scan")
    if old_payload != new_payload or last_full_scan!=previous.get("last_full_scan"):
        write(combined,path,last_full_scan=last_full_scan)
    return len(combined),failures
