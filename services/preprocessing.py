"""Normalize source fields and derive clearly labeled inference fields."""
from __future__ import annotations
import re
from datetime import date

CATEGORY_RULES={"AI 및 인공지능":["ai","인공지능","머신러닝","딥러닝"],"데이터 분석 및 통계":["데이터","통계","빅데이터","분석"],"IT 및 소프트웨어":["소프트웨어","앱","웹","코딩","정보기술","it"],"과학 및 공학":["과학","공학","기술","연구"],"경제 및 금융":["경제","금융","투자","핀테크"],"경영 및 마케팅":["경영","마케팅","광고","브랜드"],"창업 및 아이디어":["창업","아이디어","사업계획","스타트업"],"디자인":["디자인","캐릭터","웹툰","건축"],"영상 및 콘텐츠":["영상","콘텐츠","사진","영화","숏폼","뮤직비디오"],"문학 및 글쓰기":["문학","글짓기","에세이","시나리오","논문"],"사회 및 공공정책":["사회","정책","공공","복지","청년"],"환경 및 ESG":["환경","esg","탄소","기후","친환경"],"문화 및 예술":["문화","예술","미술","음악","공연"]}
MAJOR_RULES={"통계학 및 데이터사이언스":["통계","데이터","빅데이터","분석"],"컴퓨터공학 및 AI":["ai","인공지능","소프트웨어","코딩","앱","웹"],"수학":["수학","통계","알고리즘"],"경영학":["경영","마케팅","창업","브랜드"],"경제학":["경제","금융","정책"],"기계공학":["기계","로봇","모빌리티"],"전기전자공학":["전기","전자","반도체","회로"],"산업공학":["산업","물류","최적화"],"인문학":["문학","문예","신춘문예","소설","시나리오","글쓰기","글짓기","역사","문화"],"사회과학":["사회","정책","복지","청년"],"디자인 및 예체능":["디자인","영상","사진","예술","미술"]}
KEYWORD_RULES=[
    ("AI·인공지능",("인공지능","머신러닝","생성형 ai"," ai ")),
    ("데이터·통계",("데이터사이언스","빅데이터","데이터 분석","통계 분석","통계학")),
    ("문학·글쓰기",("신춘문예","문학상","문학","시나리오","소설","글쓰기")),
    ("영상·콘텐츠",("뮤직비디오","숏폼","영상","콘텐츠","ucc")),
    ("음악·공연",("음원","음악","공연")),
    ("미술·디자인",("디자인","미술","회화","아트토이","웹툰","사진 공모","꾸미기","인테리어")),
    ("창업·아이디어",("창업","아이디어","해커톤","문제해결","스타트업")),
    ("과학·공학",("과학","공학","바이오","biosimulation","기술 개발")),
    ("환경·ESG",("환경","esg","친환경","탄소중립","농업가치")),
    ("교육·학술",("논문","학술","장학","멘토링","학습","scholar")),
    ("사회·공공",("사회문제","social problems","사회연대","공공정책","공공","지역 문제","대국민")),
    ("문화·예술",("문화","예술","공연","관광","한옥")),
    ("경영·마케팅",("경영","마케팅","브랜드","광고")),
]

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
    rawcat=item.get("category_raw","")
    cats=[name for name,words in CATEGORY_RULES.items() if any(w in full for w in words)]
    item["categories"]=cats or ["기타"]; item["category_inferred"]=True
    item["major_tags"]=[n for n,words in MAJOR_RULES.items() if any(w in full for w in words)]; item["major_inferred"]=True
    # Site category menus are broad and may include unrelated disciplines.
    # Derive visible keywords from the title, where each label has explicit evidence.
    keyword_text=" "+full+" "
    keywords=[label for label,words in KEYWORD_RULES if any((re.search(r"(?<![a-z0-9])"+re.escape(word.strip())+r"(?![a-z0-9])",keyword_text) if word.isascii() else word in keyword_text) for word in words)]
    item["keywords"]=(keywords or ([] if item["categories"]==["기타"] else item["categories"]))[:3]
    item["total_prize_won"]=item.get("total_prize_won") or prize_number(item.get("total_prize_raw",""))
    item["top_prize_won"]=item.get("top_prize_won") or prize_number(item.get("top_prize_raw",""))
    raw=((item.get("eligibility_raw") or "")+" "+(item.get("description") or "")).lower()
    item["audience_tags"]=[x for x,ws in {"대학생":["대학생","대학(원)생","대학(원)"],"휴학생":["휴학생"],"대학원생":["대학원생"],"일반인":["일반인","누구나","제한없음"]}.items() if any(w in raw for w in ws)]
    item["participation"]="팀/개인" if "개인 또는" in raw or "팀 단위" in raw or "개인·팀" in raw else ("팀" if "팀 참가" in raw or "팀 단위" in raw else ("개인" if "개인 참가" in raw else ""))
    if any(w in raw for w in ["온라인 접수","온라인으로","온라인 제출"]): item["online"]=True
    if not item.get("location"): item["location"]=next((x for x in ["서울","경기","인천","부산","울산","경남","대구","경북","대전","세종","충남","충북","광주","전남","전북","강원","제주"] if x in raw),"")
    return item
