"""Conservative duplicate merge: fuzzy title alone never merges records."""
from rapidfuzz.fuzz import ratio
from urllib.parse import parse_qs, urlsplit
from functools import lru_cache
from services.preprocessing import normalize_text,enrich
@lru_cache(maxsize=16000)
def _source_id(url):
    query = parse_qs(urlsplit(url).query)
    return (query.get("str_no") or query.get("ix") or [url])[0]

def _source_ids(row):
    return {source: _source_id(url) for source, url in row.get("source_urls", {}).items()}

def _same(a:dict,b:dict)->bool:
    a_ids, b_ids = _source_ids(a), _source_ids(b)
    common = a_ids.keys() & b_ids.keys()
    if common:
        return any(a_ids[source] == b_ids[source] for source in common)
    ta,tb=normalize_text(a.get("title","")),normalize_text(b.get("title",""))
    if not ta or not tb: return False
    similarity=ratio(ta,tb); ha,hb=normalize_text(a.get("host","")),normalize_text(b.get("host","")); da,db=a.get("deadline"),b.get("deadline")
    ua=a.get("official_url","").split("?")[0].rstrip("/").lower(); ub=b.get("official_url","").split("?")[0].rstrip("/").lower()
    same_official=bool(ua and ub and ua==ub); same_host=bool(ha and hb and (ha in hb or hb in ha)); same_date=bool(da and db and da==db)
    if ta == tb and len(ta) >= 9 and (not da or not db): return True
    return (same_official and similarity>=94) or (similarity>=94 and (same_host or same_date)) or (similarity>=98 and same_host)
def merge(records:list[dict])->list[dict]:
    groups=[]
    for original in records:
        item=enrich(dict(original)); match=next((g for g in groups if any(_same(item,old) for old in g)),None)
        if match is None: groups.append([item])
        else: match.append(item)
    merged=[]
    for group in groups:
        newest = group[0]
        group=sorted(group,key=lambda x:sum(bool(x.get(k)) for k in ("host","deadline","description","official_url","image_url","total_prize_raw")),reverse=True)
        out=dict(group[0]); sources=[]; urls={}
        for row in group:
            for source in row.get("source",[]):
                if source not in sources: sources.append(source)
            urls.update(row.get("source_urls",{}))
            for key,value in row.items():
                if value not in (None,"",[],{}) and out.get(key) in (None,"",[],{}): out[key]=value
        for key in ("listing_status", "deadline", "source_category_raw", "period_raw"):
            if newest.get(key):
                out[key] = newest[key]
        out["source"],out["source_urls"]=sources,urls; out["source_url"]=out.get("official_url") or next(iter(urls.values()),"")
        merged.append(out)
    return merged
