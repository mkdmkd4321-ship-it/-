"""Shared refresh for sessions served by one Streamlit process."""
import logging
from math import ceil

COOLDOWN_SECONDS = 60
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit,parse_qs

from config import KST
from crawlers import contestkorea, wevity
from crawlers.common import PoliteSession
from services.deduplication import merge
from services.preprocessing import normalize_text
from services.storage import read
from services.posters import backfill

def identity(url):
    query=parse_qs(urlsplit(url).query)
    for key in ("str_no","ix"):
        if query.get(key):
            return key+":"+query[key][0]
    return url

def tokens(row):
    return {identity(u) for u in (row.get("source_urls") or {}).values() if u} | {
        "title:"+normalize_text(row.get("title"))+"|"+str(row.get("deadline") or "")}

def combine(new,old):
    seen=set()
    out=[]
    for x in new+old:
        keys=tokens(x)
        if keys.isdisjoint(seen):
            out.append(x)
        seen.update(keys)
    return out

class KnownLinks:
    def __init__(self,urls):
        self.keys={identity(u) for u in urls}

    def __contains__(self,url):
        return identity(url) in self.keys

def fetch(name,crawler,known):
    report={}
    try:
        rows=crawler(client=PoliteSession(),max_pages=None,max_details=None,
                     known_urls=KnownLinks(known),refresh_existing=False,report=report)
        if not report["pages"] or report["failed"]:
            return rows,name+" 일부 또는 전체를 확인하지 못했습니다."
        return rows,""
    except Exception:
        logging.exception("Collection failed for %s",name)
        return [],name+"에 연결하지 못했습니다."

class SharedFeed:
    def __init__(self):
        self.lock=Lock()
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.payload=read()
        self.task=None
        self.finished=float("-inf")
        self.checked=""

    def sync(self,incoming):
        with self.lock:
            if incoming.get("items") and (incoming.get("updated_at") or "") > (self.payload.get("updated_at") or ""):
                self.payload={**incoming,"items":merge(incoming["items"]+self.payload["items"])}
            return self.payload

    def status(self):
        with self.lock:
            running = self.task is not None and not self.task.done()
            remaining = max(0, ceil(self.finished + COOLDOWN_SECONDS - monotonic())) if self.task and not running else 0
            return running, remaining, self.task

    def request(self):
        with self.lock:
            if self.task is None or (self.task.done() and monotonic()-self.finished>=COOLDOWN_SECONDS):
                self.task=self.pool.submit(self.collect)
            return self.task

    def collect(self):
        try:
            with self.lock:
                stored = {identity(u): x for x in self.payload["items"]
                          for u in x.get("source_urls", {}).values()}
                known = {u for x in self.payload["items"] for u in x.get("source_urls", {}).values()}
            sources=[("콘테스트코리아",contestkorea.crawl),("위비티",wevity.crawl)]
            with ThreadPoolExecutor(max_workers=2) as pool:
                jobs=[pool.submit(fetch,name,fn,known) for name,fn in sources]
                results=[job.result() for job in jobs]
            now=datetime.now(KST)
            batch=[]
            for rows,_ in results:
                for x in rows:
                    if x.get("title"):
                        previous = next((stored[identity(url)] for url in x.get("source_urls", {}).values()
                                         if identity(url) in stored), {})
                        x["first_seen"] = previous.get("first_seen") or now.isoformat(timespec="seconds")
                        x["updated_at"] = previous.get("updated_at") or x["first_seen"]
                        batch.append(x)
            notices=[msg for _,msg in results if msg]
            with self.lock:
                old = self.payload["items"]
            rows = merge(batch + old) if batch else old
            new_rows = [row for row in rows if not any(
                identity(url) in stored for url in row.get("source_urls", {}).values()
            )]
            backfill(new_rows)
            with self.lock:
                if self.payload["items"] is not old:
                    rows = merge(rows + self.payload["items"])

                if rows != old:
                    self.payload={**self.payload,"items":rows}
                if not notices:
                    self.checked=now.strftime("%m/%d %H:%M:%S")
            return notices
        finally:
            with self.lock:
                self.finished=monotonic()
