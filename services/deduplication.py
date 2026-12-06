"""Conservative duplicate merge: fuzzy title alone never merges records."""
from rapidfuzz.fuzz import ratio
from services.preprocessing import normalize_text,enrich
def _same(a:dict,b:dict)->bool:
    ta,tb=normalize_text(a.get("title","")),normalize_text(b.get("title",""))
    if not ta or not tb: return False
    similarity=ratio(ta,tb); ha,hb=normalize_text(a.get("host","")),normalize_text(b.get("host","")); da,db=a.get("deadline"),b.get("deadline")
    ua=a.get("official_url","").split("?")[0].rstrip("/").lower(); ub=b.get("official_url","").split("?")[0].rstrip("/").lower()
    same_official=bool(ua and ub and ua==ub); same_host=bool(ha and hb and (ha in hb or hb in ha)); same_date=bool(da and db and da==db)
    return same_official or (similarity>=94 and (same_host or same_date)) or (similarity>=98 and same_host)
def merge(records:list[dict])->list[dict]:
    groups=[]
    for original in records:
        item=enrich(dict(original)); match=next((g for g in groups if any(_same(item,old) for old in g)),None)
        if match is None: groups.append([item])
        else: match.append(item)
    merged=[]
    for group in groups:
        group=sorted(group,key=lambda x:sum(bool(x.get(k)) for k in ("host","deadline","description","official_url","image_url","total_prize_raw")),reverse=True)
        out=dict(group[0]); sources=[]; urls={}
        for row in group:
            for source in row.get("source",[]):
                if source not in sources: sources.append(source)
            urls.update(row.get("source_urls",{}))
            for key,value in row.items():
                if value not in (None,"",[],{}) and out.get(key) in (None,"",[],{}): out[key]=value
        out["source"],out["source_urls"]=sources,urls; out["source_url"]=out.get("official_url") or next(iter(urls.values()),"")
        merged.append(out)
    return merged
