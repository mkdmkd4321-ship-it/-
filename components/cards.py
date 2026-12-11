from __future__ import annotations
from datetime import date,datetime
from html import escape
from zoneinfo import ZoneInfo
import streamlit as st
from services.preprocessing import prize_label,safe_date

def render_card(item:dict,favorite:bool,fit:int|None=None,reasons:list[str]|None=None,key="card"):
    title=escape(item.get("title") or "제목 정보 미제공"); host=escape(item.get("host") or "주최 정보 미제공")
    deadline=item.get("deadline",""); parsed_deadline=safe_date(deadline); dday=(parsed_deadline-datetime.now(ZoneInfo("Asia/Seoul")).date()).days if parsed_deadline else None
    label="마감일 확인 필요" if dday is None else ("마감" if dday<0 else f"D-{dday}")
    tone="urgent" if dday is not None and 0<=dday<=3 else ("soon" if dday is not None and 4<=dday<=7 else "normal")
    BAD_IMG_KEYWORDS=("noimage","no_image","default","blank")  # 1단계에서 확인한 글자로 수정
    img=item.get("image_url","")
    use_img=bool(img) and not any(k in img for k in BAD_IMG_KEYWORDS)
    image = (
        f'<img src="{escape(img, quote=True)}" alt="공모전 대표 이미지">'
        if use_img
        else '<div class="fallback" style="height:170px;display:flex;align-items:center;justify-content:center;background:#334155;color:#FFFFFF;font-weight:700;font-size:18px;">공모전</div>'
    )
    categories=escape(" · ".join((item.get("keywords") or [])[:3]) or "키워드 확인 필요")
    prize=escape(prize_label(item))
    score_html=f'<p class="match">추천 적합도 {fit}점</p>' if fit is not None else ""; why_html=f'<p class="why">{escape(" · ".join(reasons or []))}</p>' if reasons else ""
    destination=item.get("official_url") or item.get("source_url") or ""
    title_html=f'<a href="{escape(destination,quote=True)}" target="_blank" rel="noopener noreferrer">{title}</a>' if destination else title
    st.markdown(f'<div class="contest-card"><div class="cover">{image}</div><div class="card-content"><div class="topline"><span class="pill">{categories}</span><span class="dday {tone}">{label}</span></div><h3>{title_html}</h3><p class="host">{host}</p><p class="meta">마감일 · {escape(deadline or "정보 미제공")}</p><p class="meta">상금 · {prize}</p>{score_html}{why_html}</div></div>',unsafe_allow_html=True)
    left,right=st.columns([3,1])
    with left:
        official=item.get("official_url")
        if official:
            label="주최기관 홈페이지" if item.get("official_link_type")=="기관 홈페이지" else "공식 공고 보기"
            st.link_button(label,official,use_container_width=True,key=key+"official")
        elif item.get("source_url"): st.link_button("공식 링크 확인 불가 · 출처 페이지",item["source_url"],use_container_width=True,key=key+"source")
        else: st.button("공식 링크 확인 불가",disabled=True,use_container_width=True,key=key+"noofficial")
    with right:
        if item.get("application_url"): st.link_button("신청하기",item["application_url"],use_container_width=True,key=key+"apply")
        if st.button("★" if favorite else "☆",key=key+"fav",help="즐겨찾기 추가/삭제",use_container_width=True):
            favs=set(st.session_state.get("favorites",[]))
            if item["id"] in favs: favs.remove(item["id"])
            else: favs.add(item["id"])
            st.session_state.favorites=sorted(favs); st.rerun()
