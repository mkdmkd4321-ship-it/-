"""Atomic JSON storage for scheduled GitHub Actions collector."""
from __future__ import annotations
import json,os,tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
KST=ZoneInfo("Asia/Seoul")
def read(path="data/contests.json")->dict:
    p=Path(path)
    if not p.exists(): return {"updated_at":"","items":[]}
    try:
        payload=json.loads(p.read_text(encoding="utf-8"))
        return payload if isinstance(payload,dict) else {"updated_at":"","items":[]}
    except (OSError,json.JSONDecodeError): return {"updated_at":"","items":[]}
def write(items:list[dict],path="data/contests.json",last_full_scan:str|None=None)->None:
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True); payload={"updated_at":datetime.now(KST).isoformat(timespec="seconds"),"items":items}
    if last_full_scan: payload["last_full_scan"]=last_full_scan
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix=".contests-",suffix=".json")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(payload,f,ensure_ascii=False,indent=2)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
