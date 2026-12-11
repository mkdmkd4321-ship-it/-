from __future__ import annotations
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import hashlib, json, os
import pandas as pd
import requests
import streamlit as st
from config import CATEGORIES, MAJORS, REGIONS
from components.cards import render_card
from components.analytics import show as show_analytics
from services.preprocessing import enrich, normalize_text, safe_date
from services.recommendation import score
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
html,body,[class*="css"]{font-family:'Noto Sans KR',sans-serif}.block-container{max-width:1320px;padding-top:1.6rem}
.hero{padding:1.7rem 2rem;border-radius:22px;background:linear-gradient(120deg,#142B5C,#3157D5);color:#fff;margin-bottom:1.1rem}.hero h1{font-size:2rem;margin:0;color:#fff}.hero p{margin:.45rem 0 0;color:#e1e9ff}
.metric{background:white;border:1px solid #e7ebf3;border-radius:14px;padding:1rem 1.2rem}.contest-card{background:white;border:1px solid #e5eaf2;border-radius:18px;overflow:hidden;margin:0 0 .45rem;box-shadow:0 4px 18px #15264a0a}
.cover{height:170px;background:#eef2f8;display:flex;align-items:center;justify-content:center;overflow:hidden}.cover img{width:100%;height:100%;object-fit:cover;filter:grayscale(100%) !important}.fallback{width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:#334155 !important;color:#ffffff !important;font-weight:700;font-size:1.2rem}.card-content{padding:1rem}.topline{display:flex;align-items:center;justify-content:space-between;gap:.5rem}.pill{font-size:.72rem;background:#edf2ff;color:#3157d5;padding:.3rem .55rem;border-radius:99px}.dday{font-weight:800}.urgent{color:#d9363e}.soon{color:#e58a1c}.normal{color:#3157d5}
.contest-card h3{font-size:1.08rem;line-height:1.48;margin:.7rem 0 .25rem;color:#14213d}.host,.meta,.why{font-size:.82rem;color:#69758a;margin:.28rem 0}.match{font-weight:700;color:#3157d5;margin:.45rem 0}.stButton>button,.stLinkButton>a{border-radius:10px}.stTabs [data-baseweb="tab"]{font-weight:650}
</style>""",
    unsafe_allow_html=True,
)

def _read_latest():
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
            return response.json()
        except Exception:
            pass
    return read()

if "data_cache" not in st.session_state:
    st.session_state.data_cache = _read_latest()

@st.fragment(run_every="5m")
def check_for_new_snapshot():
    latest = _read_latest()
    if latest.get("updated_at") and latest.get("updated_at") != st.session_state.data_cache.get("updated_at"):
        st.session_state.data_cache = latest
        st.rerun()

check_for_new_snapshot()
payload = st.session_state.data_cache if isinstance(st.session_state.data_cache, dict) else {"updated_at": "", "items": []}
items = []
for x in payload.get("items", []) or []:
    x = enrich(dict(x))
    x["id"] = hashlib.sha1((x.get("title", "") + "|" + x.get("deadline", "")).encode()).hexdigest()[:12]
    items.append(x)

now = datetime.now(ZoneInfo("Asia/Seoul")).date()
items = [x for x in items if not safe_date(x.get("deadline")) or safe_date(x.get("deadline")) >= now]
active = [x for x in items if safe_date(x.get("start_date")) and safe_date(x.get("start_date")) <= now and (not safe_date(x.get("deadline")) or safe_date(x.get("deadline")) >= now)]
closing = [x for x in items if safe_date(x.get("deadline")) and 0 <= (safe_date(x.get("deadline")) - now).days <= 7]

st.markdown('<div class="hero"><h1>🎯 나만의 공모전</h1><p>나에게 맞는 공모전을 찾는 가장 쉬운 방법 · 여러 출처의 공모전을 한곳에서 비교해 보세요.</p></div>', unsafe_allow_html=True)
current_time = datetime.now(ZoneInfo("Asia/Seoul"))
next_check = current_time.replace(second=0, microsecond=0) + timedelta(minutes=15 - current_time.minute % 15)
st.caption(f"다음 GitHub Actions 점검 예정: {next_check.strftime('%m-%d %H:%M')} KST · 예약은 지연될 수 있습니다.")
q = st.text_input("공모전 통합 검색", placeholder="제목, 주최 기관, 내용, 키워드를 검색하세요", label_visibility="collapsed", key="search")
m1, m2, m3, m4 = st.columns(4)
for col, label, val in [
    (m1, "검색 가능한 공모전", len(items)),
    (m2, "현재 접수 중", len(active)),
    (m3, "7일 이내 마감", len(closing)),
    (m4, "마지막 업데이트", (payload.get("updated_at") or "정보 없음")[:16].replace("T", " ")),
]:
    with col:
        st.markdown(f'<div class="metric"><div style="color:#77839a;font-size:.82rem">{label}</div><div style="font-size:1.3rem;font-weight:800;margin-top:.2rem">{val}</div></div>', unsafe_allow_html=True)

def reset_filters():
    for key in ["major", "interests", "location", "status", "participation", "fcat", "fmajor", "fregion", "faud", "fpart", "fstate", "max_days", "prize_only", "include_unknown", "sort", "search", "recommendation_min_score", "fit_only"]:
        st.session_state.pop(key, None)

with st.sidebar:
    st.markdown("## 내 조건")
    major = st.selectbox("전공", ["선택 안 함"] + MAJORS, index=0, key="major")
    interests = st.multiselect("관심 분야", CATEGORIES, key="interests")
    location = st.selectbox("선호 지역", ["선택 안 함"] + REGIONS, index=0, key="location")
    status = st.selectbox("현재 학적", ["선택 안 함", "대학생", "휴학생", "대학원생", "일반인"], key="status")
    participation = st.selectbox("참가 방식", ["선택 안 함", "개인", "팀"], key="participation")
    st.checkbox("내 조건에 맞는 공모전만 보기", value=True, key="fit_only")
    st.slider("최소 적합도", 0, 100, 75, 5, key="recommendation_min_score")
    st.divider()
    st.markdown("### 탐색 필터")
    f_cats = st.multiselect("분야", CATEGORIES, key="fcat")
    f_majors = st.multiselect("관련 전공", MAJORS, key="fmajor")
    f_regions = st.multiselect("개최 지역 / 온라인", REGIONS, key="fregion")
    f_aud = st.multiselect("참가 대상", ["대학생", "휴학생", "대학원생", "일반인"], key="faud")
    f_part = st.multiselect("개인/팀", ["개인", "팀"], key="fpart")
    f_state = st.multiselect("접수 상태", ["접수 중", "접수 예정"], key="fstate")
    max_days = st.slider("마감까지 남은 기간", 1, 180, 180, key="max_days")
    prize_only = st.checkbox("상금 정보가 있는 공모전만", key="prize_only")
    include_unknown = st.checkbox("정보 부족 공모전 포함", value=True, key="include_unknown")
    sort = st.selectbox("정렬", ["추천 적합도 높은 순", "마감 임박 순", "신규 등록 순", "최고 상금 높은 순", "총상금 높은 순", "공모전 제목 순"], key="sort")
    st.button("필터 초기화", use_container_width=True, on_click=reset_filters)

profile = {
    "major": "" if major in ("선택 안 함", "전공 무관") else major,
    "interests": interests,
    "location": "" if location == "선택 안 함" else location,
    "status": "" if status in ("선택 안 함", "일반인") else status,
    "participation": "" if participation == "선택 안 함" else participation,
}
tab_all, tab_rec, tab_closing, tab_fav, tab_analytics, tab_help = st.tabs(["전체 공모전", "맞춤 추천", "마감 임박", "즐겨찾기", "현황 분석", "이용 안내"])

def filter_items(data, apply_fit=False):
    out = []
    for x in data:
        haystack = normalize_text(" ".join(str(x.get(k, "")) for k in ("title", "host", "organizer", "description", "category_raw")))
        if q and normalize_text(q) not in haystack:
            continue
        if f_cats and not set(f_cats).intersection(x.get("categories", [])):
            continue
        if f_majors and not set(f_majors).intersection(x.get("major_tags", [])):
            continue
        if f_regions:
            region_match = any((r == "온라인" and x.get("online") is True) or x.get("location") == r for r in f_regions)
            region_known = bool(x.get("location")) or x.get("online") is not None
            if not region_match and (region_known or not include_unknown):
                continue
        if f_aud and not set(f_aud).intersection(x.get("audience_tags", [])) and (x.get("eligibility_raw") or not include_unknown):
            continue
        if f_part and not set(f_part).intersection((x.get("participation") or "").split("/")) and (x.get("participation") or not include_unknown):
            continue
        if f_state:
            start = safe_date(x.get("start_date"))
            end = safe_date(x.get("deadline"))
            states = set()
            if start and start > now:
                states.add("접수 예정")
            if (not start or start <= now) and (not end or end >= now):
                states.add("접수 중")
            if not set(f_state).intersection(states):
                continue
        parsed_deadline = safe_date(x.get("deadline"))
        if parsed_deadline and (parsed_deadline - now).days > max_days:
            continue
        if prize_only and x.get("total_prize_won") is None:
            continue
        if not include_unknown and (not x.get("deadline") or not x.get("eligibility_raw")):
            continue
        has_profile = any([profile["major"], interests, profile["location"], profile["status"], profile["participation"]])
        if apply_fit and has_profile:
            points, _, eligible = score(x, profile)
            if not eligible or points < st.session_state.get("recommendation_min_score", 75):
                continue
        out.append(x)
    return out

def render_list(data, recommendation=False, namespace="list"):
    rows = []
    for x in data:
        points, why, eligible = score(x, profile)
        if recommendation and (not eligible or not any([profile["major"], interests, profile["location"], profile["status"], profile["participation"]])):
            continue
        if recommendation and points < st.session_state.get("recommendation_min_score", 75):
            continue
        rows.append((x, points, why))
    if sort == "마감 임박 순":
        rows.sort(key=lambda r: r[0].get("deadline") or "9999")
    elif sort == "신규 등록 순":
        rows.sort(key=lambda r: r[0].get("first_seen") or "", reverse=True)
    elif sort == "최고 상금 높은 순":
        rows.sort(key=lambda r: r[0].get("top_prize_won") or -1, reverse=True)
    elif sort == "총상금 높은 순":
        rows.sort(key=lambda r: r[0].get("total_prize_won") or -1, reverse=True)
    elif sort == "공모전 제목 순":
        rows.sort(key=lambda r: r[0].get("title", ""))
    else:
        rows.sort(key=lambda r: r[1], reverse=True)
    st.caption(f"검색 결과 {len(rows)}건")
    if not rows:
        if recommendation:
            st.info("현재 조건과 최소 적합도를 충족하는 공모전이 없습니다. 최소 적합도를 낮추거나 왼쪽의 ‘내 조건에 맞는 공모전만 보기’를 끄면 전체 목록을 볼 수 있습니다.")
        else:
            st.info("조건에 맞는 공모전이 없습니다. 전공·지역 필터를 줄이거나 정보 부족 공모전 포함을 켜 보세요.")
        return
    for i in range(0, len(rows), 3):
        cols = st.columns(3)
        for col, (item, points, why) in zip(cols, rows[i:i + 3]):
            with col:
                render_card(
                    item,
                    item["id"] in st.session_state.get("favorites", []),
                    points if recommendation else None,
                    why if recommendation else None,
                    key=namespace + item["id"],
                )

has_profile = any([profile["major"], interests, profile["location"], profile["status"], profile["participation"]])
with tab_all:
    render_list(filter_items(items, apply_fit=st.session_state.get("fit_only", True)), recommendation=st.session_state.get("fit_only", True) and has_profile, namespace="all")
with tab_rec:
    st.caption(f"설정한 기준({st.session_state.get('recommendation_min_score', 75)}점) 이상인 공모전만 표시합니다. 전체 목록은 왼쪽의 기준 적용을 끄면 볼 수 있습니다.")
    st.caption("적합도는 입력 조건과 공모전 특성의 일치 정도이며 수상 확률이 아닙니다. 자격 미제공 항목은 주최기관 공고에서 확인하세요.")
    if not any([profile["major"], interests, profile["location"], profile["status"], profile["participation"]]):
        st.info("왼쪽에서 전공이나 관심 분야를 입력하면 추천 결과를 볼 수 있습니다.")
    render_list(filter_items(items), True, "recommend")
with tab_closing:
    render_list([x for x in filter_items(items, apply_fit=st.session_state.get("fit_only", True)) if x in closing], recommendation=st.session_state.get("fit_only", True) and has_profile, namespace="closing")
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
    show_analytics(filter_items(items) if scope == "현재 필터 결과" else items)
with tab_help:
    st.markdown("""### 이용 안내
- 공모전 정보는 수집 대상 사이트의 원문을 바탕으로 합니다. 신청 전에 주최기관의 공식 공고를 확인하세요.
- 공식 공고 링크를 확인하지 못하면 출처 사이트 상세페이지를 안내합니다.
- 관심 분야와 전공 태그는 자동 추론이며 참가 자격을 뜻하지 않습니다.
- 데이터는 GitHub Actions가 저장소 JSON을 갱신한 뒤 업데이트됩니다. 예약은 지연될 수 있습니다.
- 즐겨찾기는 로그인 없이 세션에 유지되며 재접속 시 사라질 수 있습니다. 내려받기 기능을 이용하세요.
- 분석은 현재 수집된 공모전의 분포이며 시장 전체 통계가 아닙니다.
""")
    if st.button("최신 저장 데이터 다시 불러오기"):
        st.session_state.data_cache = _read_latest()
        st.rerun()
    uploaded=st.file_uploader("저장한 즐겨찾기 JSON 불러오기",type=["json"],key="favorite_upload")
    if uploaded and st.button("즐겨찾기 복원",key="restore_favorites"):
        try:
            saved=json.loads(uploaded.getvalue().decode("utf-8")); known={x["id"] for x in items}
            restored={row.get("id") for row in saved if isinstance(row,dict) and row.get("id") in known}
            st.session_state.favorites=sorted(restored); st.success(f"현재 목록과 일치하는 즐겨찾기 {len(restored)}건을 불러왔습니다."); st.rerun()
        except (UnicodeDecodeError,json.JSONDecodeError,AttributeError): st.error("올바른 즐겨찾기 JSON 파일을 선택해 주세요.")
with tab_analytics:
    scope=st.radio("분석 범위",["전체 데이터","현재 필터 결과"],horizontal=True); show_analytics(filter_items(items) if scope=="현재 필터 결과" else items)
with tab_help:
    st.markdown("""### 이용 안내
- 공모전 정보는 수집 대상 사이트의 원문을 바탕으로 합니다. 신청 전에 주최기관의 공식 공고를 확인하세요.
- 공식 공고 링크를 확인하지 못하면 출처 사이트 상세페이지를 안내합니다.
- 관심 분야와 전공 태그는 자동 추론이며 참가 자격을 뜻하지 않습니다.
- 데이터는 GitHub Actions가 저장소 JSON을 갱신한 뒤 업데이트됩니다. 예약은 지연될 수 있습니다.
- 즐겨찾기는 로그인 없이 세션에 유지되며 재접속 시 사라질 수 있습니다. 내려받기 기능을 이용하세요.
- 분석은 현재 수집된 공모전의 분포이며 시장 전체 통계가 아닙니다.
""")
    if st.button("최신 저장 데이터 다시 불러오기"):
        st.session_state.data_cache=_read_latest(); st.rerun()
