from __future__ import annotations
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib, json, os
import pandas as pd
import requests
import streamlit as st
from config import CATEGORIES, MAJORS, REGIONS
from components.cards import render_card
from components.analytics import show as show_analytics
from services.preprocessing import enrich, normalize_text, safe_date
from services.live import SharedFeed, tokens
from services.storage import read


st.set_page_config(
    page_title="나만의 공모전",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:'Noto Sans KR',sans-serif}.block-container{max-width:1380px;padding-top:1.4rem;padding-bottom:3rem}
.hero{padding:1.7rem 2rem;border-radius:22px;background:linear-gradient(120deg,#142B5C,#3157D5);color:#fff;margin-bottom:1.1rem}.hero h1{font-size:2rem;margin:0;color:#fff}.hero p{margin:.45rem 0 0;color:#e1e9ff;font-size:1rem}
.metric{background:#fff;border:1px solid #e7ebf3;border-radius:14px;padding:1rem 1.2rem;min-height:82px}.contest-card{background:#fff;border:1px solid #e5eaf2;border-radius:16px;overflow:hidden;margin:0 0 .5rem;box-shadow:0 4px 18px #15264a0a;min-height:465px}
.cover{height:244px;background:#edf2ff;display:flex;align-items:center;justify-content:center;overflow:hidden}.cover img{width:100%;height:100%;object-fit:cover;display:block;background:linear-gradient(135deg,#edf2ff,#e9e7ff);font-size:0}.fallback{width:100%;height:176px;display:flex;align-items:center;justify-content:center;color:#34446a;font-weight:700;font-size:1.05rem;background:linear-gradient(135deg,#eef2ff,#f5f3ff)}
.card-content{padding:1rem 1rem 1.1rem}.topline{display:flex;justify-content:space-between;align-items:center;gap:.4rem;min-height:28px}.pill{display:inline-block;max-width:75%;white-space:normal;word-break:keep-all;overflow-wrap:anywhere;background:#eef2ff;color:#3446a3;border-radius:999px;padding:.22rem .62rem;font-size:.75rem;font-weight:700}.dday{white-space:nowrap;border-radius:999px;padding:.22rem .58rem;font-size:.74rem;font-weight:800}.dday.urgent{background:#fff0ed;color:#b42318}.dday.soon{background:#fff7e6;color:#9a5b00}.dday.normal{background:#edf7f0;color:#237443}
.contest-card h3{font-size:1.02rem;line-height:1.5;margin:.75rem 0 .3rem;color:#18243b;min-height:3.05em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.contest-card h3 a{color:#18243b !important;text-decoration:none}.contest-card h3 a:hover{color:#3157d5 !important;text-decoration:underline}.host{color:#536179;font-size:.86rem;min-height:1.4em;margin:.25rem 0 .65rem}.meta{font-size:.82rem;color:#46536a;margin:.28rem 0}.match{font-weight:800;color:#3157d5;margin:.55rem 0 .2rem}.why{color:#536179;font-size:.8rem;line-height:1.45;margin:.2rem 0}.stTabs [data-baseweb="tab"]{font-weight:650}.stButton button,.stLinkButton a{border-radius:10px}
@media(max-width:1100px){div[data-testid="stHorizontalBlock"]{flex-wrap:wrap !important}div[data-testid="stHorizontalBlock"]>div[data-testid="stColumn"]{flex:1 1 45% !important;min-width:160px !important}}
@media(max-width:700px){.block-container{padding-left:1rem;padding-right:1rem}.hero{padding:1.3rem}.hero h1{font-size:1.55rem}.contest-card{min-height:0}}
</style>""",
    unsafe_allow_html=True,
)

@st.cache_data(ttl=240, show_spinner=False)
def _read_latest(local_version):
    repo = os.getenv("GITHUB_REPOSITORY", "")
    branch = os.getenv("DATA_BRANCH", "main")
    try:
        repo = repo or st.secrets.get("GITHUB_REPOSITORY", "")
        branch = st.secrets.get("DATA_BRANCH", branch)
    except Exception:
        # Local preview commonly has no secrets.toml; then use the checked-in snapshot.
        pass
    if repo:
        url = f"https://raw.githubusercontent.com/{repo}/{branch}/data/contests.json?t={int(pd.Timestamp.now().timestamp()//60)}"
        try:
            response = requests.get(url, timeout=8)
            response.raise_for_status()
            remote = response.json()
            local = read()
            if isinstance(remote,dict) and remote.get("items") and (remote.get("updated_at") or "") > (local.get("updated_at") or ""):
                return remote
        except Exception:
            pass
    return read()

@st.cache_resource
def shared_feed(cache_version: str):
    """Shared feed with a post-collection 60 second cooldown."""
    return SharedFeed()

# Change this token when the collector implementation changes so a live server
# replaces a previously cached SharedFeed object instead of keeping old methods.
feed = shared_feed("both-source-posters-v3")
state = st.session_state
now = datetime.now(ZoneInfo("Asia/Seoul")).date()

def visible_rows(payload):
    rows=[]
    for row in payload.get("items",[]):
        if (safe_date(row.get("deadline")) or now) < now or row.get("listing_status") in {"접수마감", "마감", "심사중", "발표완료"}:
            continue
        x=enrich(dict(row))
        x["id"]=hashlib.sha1((x["title"]+"|"+(x.get("deadline") or "")).encode()).hexdigest()[:12]
        rows.append(x)
    from collections import Counter
    ids = Counter(row["id"] for row in rows)
    for row in rows:
        if ids[row["id"]] > 1:
            source_url = next(iter(sorted(row.get("source_urls", {}).values())), "")
            row["id"] += hashlib.sha1(source_url.encode()).hexdigest()[:12]
    return rows

def phase_label(row):
    status = row.get("listing_status")
    if status == "접수예정":
        return "접수 예정"
    if status in {"접수중", "마감임박"}:
        return "접수 중"
    start = safe_date(row.get("start_date"))
    return "시작일 미확인" if not start else "접수 예정" if start > now else "접수 중"

@st.fragment(run_every="5m")
def sync_remote():
    before=feed.payload
    if feed.sync(_read_latest(os.path.getmtime("data/contests.json") if os.path.exists("data/contests.json") else 0)) is not before:
        st.rerun()

sync_remote()
payload=feed.payload
items=visible_rows(payload)
active=[x for x in items if phase_label(x) == "접수 중"]
closing=[x for x in items if safe_date(x.get("deadline")) and (safe_date(x["deadline"])-now).days<=7]
if "seen_keys" not in state:
    initial_busy,_,initial_task=feed.status()
    state.last_job=None if initial_busy else initial_task
    state.seen_keys={key for x in items for key in tokens(x)}

st.markdown('<div class="hero"><h1>나만의 공모전</h1><p>콘테스트코리아와 위비티의 공고를 한곳에서 찾아보세요.</p></div>',unsafe_allow_html=True)
pending=state.get("pending")
if pending is not None and pending.done():
    state.pop("pending")
    state.last_job=pending
    try:
        notices=pending.result()
    except Exception:
        notices=["새 공고 확인에 실패했습니다. 잠시 후 다시 시도해 주세요."]
    items=visible_rows(feed.payload)
    state.fresh={x["id"] for x in items if state.seen_keys.isdisjoint(tokens(x))}
    state.seen_keys.update(key for x in items for key in tokens(x))
    state.result=(len(state.fresh),notices)
    st.rerun()

running,remaining,job=feed.status()

@st.fragment(run_every="1s" if running or remaining or pending is not None else None)
def refresh_control():
    busy,seconds,current=feed.status()
    if pending is not None and pending.done():
        st.rerun()
    if (busy or seconds) and current is not None and pending is None and current is not state.get("last_job"):
        state.pending=current
        st.rerun()
    if (running or remaining) and not busy and not seconds and pending is None:
        st.rerun()
    left,right=st.columns([1,3])
    if left.button("새로운 공고 확인",type="primary",use_container_width=True,
                   disabled=bool(busy or seconds or pending is not None),key="check_new"):
        state.pending=feed.request()
        state.pop("result",None)
        st.rerun()
    if busy or pending is not None:
        right.info("새로운 공고를 확인하고 있어요. 검색은 계속 이용할 수 있습니다.")
    elif seconds:
        right.info(f"다음 확인까지 {seconds}초 남았습니다.")
    else:
        right.caption("수집 완료 후 1분이 지나면 다시 확인할 수 있습니다.")

refresh_control()
st.caption("저장 데이터 기준 "+(payload.get("updated_at") or "정보 없음")[:16].replace("T"," ")+
           " KST  ·  마지막 확인 "+(feed.checked or "아직 확인 전"))
if pending is None and "result" in state:
    count,notices=state.result
    if count:
        st.success(f"새 공모전 {count}건을 찾았습니다. ‘새 공고’ 탭에서 확인하세요.")
    elif not notices:
        st.info("새로 업데이트된 공고가 없습니다.")

def reset():
    for page_key in ("all_page","closing_page","new_page","favorites_page"):
        state.pop(page_key,None)
    for key in ("search","cats","majors","regions","aud","modes","phase","period","prizes","sort","sources"):
        state.pop(key,None)

q=st.text_input("통합 검색",placeholder="공모전 제목, 주최 기관, 분야 또는 키워드",key="search",label_visibility="collapsed")
cats=st.multiselect("관심 분야",CATEGORIES,placeholder="전체 분야 · 여러 개 선택 가능",key="cats")
with st.sidebar:
    st.header("탐색 필터")
    st.caption("같은 항목에서는 하나만 맞아도 됩니다. 다른 항목은 모두 충족해야 합니다.")
    st.button("필터 초기화",on_click=reset,use_container_width=True)
    def choose(label,values,key):
        return st.multiselect(label,values,placeholder="전체",key=key)
    majors=choose("관련 전공",[m for m in MAJORS if m not in ("기타","전공 무관")],"majors")
    regions=choose("개최 지역 / 온라인 접수",REGIONS,"regions")
    aud=choose("참가 대상",["대학생","휴학생","대학원생","일반인","청소년","어린이","제한 없음"],"aud")
    modes=choose("참가 방식",["개인","팀"],"modes")
    phase=choose("접수 상태",["접수 중","접수 예정","시작일 미확인"],"phase")
    sources=choose("출처",["콘테스트코리아","위비티"],"sources")
    period=st.selectbox("마감까지 남은 기간",[None,3,7,14,30,60,90],format_func=lambda n:f"{n}일 이내" if n else "전체",key="period")
    prizes=st.checkbox("상금 금액이 있는 공고만",key="prizes")
    st.caption("선택한 항목의 정보가 없으면 결과에서 제외됩니다. 온라인 접수는 현장 참석이 필요할 수 있습니다.")
sort=st.selectbox("정렬",["신규 등록 순","마감 임박 순","최고 상금 높은 순","총상금 높은 순","공모전 제목 순"],key="sort")

def matches(x):
    end=safe_date(x.get("deadline"))
    status=phase_label(x)
    audience=set(x["audience_tags"])
    if "제한 없음" in audience:
        audience.update(aud)
    fields=[(cats,x["categories"]),(majors,x["major_tags"]),(aud,audience),
            (regions,[x["location"],"온라인" if x["online"] else ""]),
            (modes,x["participation"].split("/")),(phase,[status]),(sources,x.get("source",[]))]
    if any(selected and set(selected).isdisjoint(values) for selected,values in fields):
        return False
    if period and (not end or (end-now).days>period):
        return False
    if prizes and not (x.get("total_prize_won") or x.get("top_prize_won")):
        return False
    searchable=[x.get(k) or "" for k in ("title","host","organizer")]+x["categories"]+x["keywords"]
    if q.strip().lower() in ("ai","it","esg"):
        return any(q.strip().lower() in c.lower() for c in x["categories"])
    return not q or any(normalize_text(q) in normalize_text(t) for t in searchable)

filtered=[x for x in items if matches(x)]
fresh=state.get("fresh",set())
st.caption(f"조건에 맞는 공고 {len(filtered)}건 / 전체 {len(items)}건  ·  접수 중 {len(active)}건 및 7일 이내 마감 {len(closing)}건은 전체 기준")
tab_all,tab_new,tab_closing,tab_fav,tab_analytics,tab_help=st.tabs(["전체 공모전",f"새 공고 {len(fresh)}","마감 임박","즐겨찾기","현황 분석","이용 안내"])

def render_list(data,namespace):
    signature=tuple(x["id"] for x in data)+(sort,)
    if state.get(namespace+"_signature")!=signature:
        state[namespace+"_signature"]=signature
        state.pop(namespace+"_page",None)
    rows=list(data)
    if sort=="마감 임박 순" or namespace=="closing":
        rows.sort(key=lambda x:x.get("deadline") or "9999")
    elif sort=="공모전 제목 순":
        rows.sort(key=lambda x:x["title"])
    else:
        key={"최고 상금 높은 순":"top_prize_won","총상금 높은 순":"total_prize_won"}.get(sort,"first_seen")
        rows.sort(key=lambda x:x.get(key) or ("" if key=="first_seen" else 0),reverse=True)
    if not rows:
        st.info({"new":"최근 확인한 새 공고가 없습니다.","favorites":"공고 아래의 ☆를 눌러 저장하세요.","closing":"현재 조건에서 일주일 이내에 마감하는 공고가 없습니다."}.get(namespace,"조건에 맞는 공고가 없습니다. 필터 초기화를 눌러 다시 찾아보세요."))
        return
    if len(rows)>24:
        page=st.selectbox("페이지",range(1,(len(rows)+23)//24+1),key=namespace+"_page")
        rows=rows[(page-1)*24:page*24]
    for i in range(0,len(rows),3):
        for col,x in zip(st.columns(3),rows[i:i+3]):
            with col:
                why=[]
                if namespace in ("all","closing"):
                    for selection,values in [(cats,x["categories"]),(majors,x["major_tags"]),(aud,x["audience_tags"]),(modes,x["participation"].split("/")),(regions,[x["location"],"온라인" if x["online"] else ""])]:
                        why.extend(v for v in selection if v in values)
                    if aud and "제한 없음" in x["audience_tags"] and "제한 없음" not in why:
                        why.append("참가 대상 제한 없음")
                render_card(x,x["id"] in state.get("favorites",[]),x["id"] in fresh,why,key=namespace+x["id"])

with tab_all:
    render_list(filtered,"all")
with tab_new:
    st.caption("마지막으로 버튼을 눌렀을 때 새로 확인한 공고입니다. 검색 조건과 관계없이 표시합니다.")
    render_list([x for x in items if x["id"] in fresh],"new")
with tab_closing:
    render_list([x for x in filtered if x in closing],"closing")
with tab_fav:
    favorites = set(st.session_state.get("favorites", []))
    render_list([x for x in items if x["id"] in favorites], namespace="favorites")
    st.caption("즐겨찾기는 현재 브라우저 세션에서만 유지됩니다.")
    if favorites:
        st.download_button("즐겨찾기 내려받기(JSON)", json.dumps([x for x in items if x["id"] in favorites], ensure_ascii=False, indent=2), "gongmo_favorites.json", "application/json")
    uploaded = st.file_uploader("저장한 즐겨찾기 JSON 불러오기", type=["json"], key="favorite_upload")
    if uploaded and st.button("즐겨찾기 복원", key="restore_favorites"):
        try:
            saved = json.loads(uploaded.getvalue().decode("utf-8"))
            known = {x["id"] for x in items}
            restored = {row.get("id") for row in saved if isinstance(row, dict) and row.get("id") in known}
            st.session_state.favorites = sorted(restored)
            st.success(f"현재 목록과 일치하는 즐겨찾기 {len(restored)}건을 불러왔습니다.")
            st.rerun()
        except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
            st.error("올바른 즐겨찾기 JSON 파일을 선택해 주세요.")
with tab_analytics:
    scope = st.radio("분석 범위", ["전체 데이터", "현재 필터 결과"], horizontal=True)
    st.caption("현재 저장된 수집 데이터 기준입니다. 전체 공모전 시장 통계가 아니며, 자동 분류·지역 추정은 원문과 다를 수 있습니다.")
    show_analytics(filtered if scope == "현재 필터 결과" else items)
with tab_help:
    st.markdown("""### 공고 찾기
1. 처음에는 마감일이 지나지 않았거나 마감일을 알 수 없는 모든 공고가 표시됩니다. 아래 페이지 선택으로 다른 공고를 볼 수 있습니다.
2. 관심 분야에서 AI를 선택하면 제목에 AI·인공지능·머신러닝·딥러닝 단서가 있는 공고만 남습니다. 여러 분야를 고르면 그중 하나 이상이 포함됩니다.
3. 왼쪽에서 참가 대상이나 지역을 추가하면 결과가 더 좁아집니다. 분야는 공고 제목과 모집 분야를 기준으로 분류하며 불분명하면 분류 확인 필요로 표시합니다. 전공은 제목을 바탕으로 추정합니다. 참가 가능 여부와 마감 시각은 원문에서 확인하세요.
4. 포스터를 누르면 크게 볼 수 있습니다. 이미지가 없으면 파스텔 배경이 표시됩니다. 별표로 저장한 공고는 재접속 전에 JSON으로 내려받으세요.

### 새로운 공고 확인
버튼을 누르면 새로운 공고를 확인합니다. 첫 방문 또는 지난 확인 이후 처음 발견한 공고는 새 공고 탭에 표시됩니다. 같은 서버에서는 확인 종료 후 60초간 버튼이 잠기고 남은 초가 표시됩니다.

### 현황 분석
전체와 필터 결과를 비교할 수 있습니다. 분야는 대표 키워드 하나를 기준으로 집계합니다. 수집한 공고만 반영되므로 전체 시장을 대표하지 않습니다.""")
