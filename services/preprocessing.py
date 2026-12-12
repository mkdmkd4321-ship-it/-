"""Normalize source fields and derive clearly labeled inference fields."""
from __future__ import annotations
import re
from datetime import date

from services.categories import classify

MAJOR_RULES={"통계학 및 데이터사이언스":["통계","데이터","빅데이터","분석"],"컴퓨터공학 및 AI":["ai","인공지능","소프트웨어","코딩","앱","웹"],"수학":["수학","통계","알고리즘"],"경영학":["경영","마케팅","창업","브랜드"],"경제학":["경제","금융","정책"],"기계공학":["기계","로봇","모빌리티"],"전기전자공학":["전기","전자","반도체","회로"],"산업공학":["산업","물류","최적화"],"인문학":["문학","문예","신춘문예","소설","시나리오","글쓰기","글짓기","역사","문화"],"사회과학":["사회","정책","복지","청년"],"디자인 및 예체능":["디자인","영상","사진","예술","미술"]}
MAJOR_RULES["컴퓨터공학 및 AI"].remove("웹")
MAJOR_RULES["컴퓨터공학 및 AI"] += ["웹 개발","웹개발","프로그래밍"]
MAJOR_RULES["디자인 및 예체능"] += ["회화","아트토이","음원"]
SHORT={"문학 및 글쓰기":"문학·글쓰기","AI 및 인공지능":"AI·인공지능","데이터 분석 및 통계":"데이터·통계"}
def matches(title,word):
    if word=="캐릭터" and "캐릭터챗" in title:
        return "캐릭터" in title.replace("캐릭터챗","")
    if word=="투자":
        return "투자" in title.replace("한국벤처투자","")
    if word in ("ai","it","esg"):
        return bool(re.search(r"(?<![a-z0-9])"+word+r"(?![a-z0-9])", title))
    if word=="앱":
        return bool(re.search(r"앱(?:개발|서비스|디자인|기획|\s|$)",title))
    return word in title

def tags(title, rules):
    return [name for name,words in rules.items() if any(matches(title,w) for w in words)]

def normalize_text(s: str)->str: return re.sub(r"[^0-9a-z가-힣]+","",(s or "").lower())
def prize_label(item:dict)->str:
    value=str(item.get("top_prize_raw") or item.get("total_prize_raw") or "").strip()
    if len(value)>80 or any(token in value for token in ("대회·공모전", "정보광장", "The 다양한 분야")):
        return "정보 미제공"
    return value or "정보 미제공"

def safe_date(value: str|None):
    try: return date.fromisoformat(value) if value else None
    except (TypeError,ValueError): return None
def prize_number(s: str)->int|None:
    if not s: return None
    s=str(s)
    total=0; found=False
    for n,unit in re.findall(r"([\d,.]+)\s*(억|천만|백만|만원|만|원)",s):
        found=True; total+=int(float(n.replace(",","")))*{"억":100_000_000,"천만":10_000_000,"백만":1_000_000,"만원":10_000,"만":10_000,"원":1}[unit]
    return total if found else None
def enrich(item: dict)->dict:
    # Source pages include large navigation/footer menus. Classifying the full
    # page text made every listing appear to belong to every category. Keep
    # automated tags conservative until source-specific clean text is parsed.
    full=(item.get("title","") or "").lower()
    item["categories"],item["category_basis"]=classify(item)
    item["major_tags"]=tags(full,MAJOR_RULES)
    item["category_inferred"]=item["category_basis"]=="제목"
    item["major_inferred"]=True
    item["keywords"]=[SHORT.get(c,c.replace(" 및 ","·")) for c in item["categories"]][:3]
    item["total_prize_won"]=item.get("total_prize_won") or prize_number(item.get("total_prize_raw",""))
    item["top_prize_won"]=item.get("top_prize_won") or prize_number(item.get("top_prize_raw",""))
    raw=(item.get("eligibility_raw") or "").replace(" ","")
    if len(raw)>250 or "정보광장" in raw:
        raw=""
    item["audience_tags"]=[a for a in ["일반인","대학생","대학원생","휴학생","청소년","어린이"] if a in raw]
    if "대학(원)생" in raw or "대학(원)생" in full:
        item["audience_tags"].extend(["대학생","대학원생"])
    if not item["audience_tags"] and raw in ("누구나","제한없음","전국민","대상제한없음"):
        item["audience_tags"]=["제한 없음"]
    # Older snapshots included site footers such as the Seoul office address.
    body=(item.get("description") or "").split("정보광장")[0]
    place=re.search(r"(?:개최지역|개최장소|행사장소|개최 지역|행사 장소)\s*[:：]?\s*(서울|경기|인천|부산|울산|경남|대구|경북|대전|세종|충남|충북|광주|전남|전북|강원|제주|전국)",body)
    item["location"]=place[1] if place else ""
    item["online"]=bool(re.search(r"온라인\s*(?:접수|제출|으로|진행|개최)",body))
    both=re.search(r"개인\s*(?:또는|및|·|/|,|혹은)\s*(?:단체|팀)|팀\s*(?:또는|및|·|/)\s*개인",body)
    item["participation"]="팀/개인" if both else "팀" if re.search(r"팀\s*(?:단위|참가|으로만)",body) else "개인" if re.search(r"개인\s*(?:참가|단위|으로만)",body) else ""
    return item
