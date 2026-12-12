from __future__ import annotations

from datetime import datetime
from html import escape
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import streamlit as st

from services.preprocessing import prize_label, safe_date


def _safe_http_url(value: str | None) -> str:
    """Only render links that use an HTTP(S) scheme."""
    value = (value or "").strip()
    parsed = urlparse(value)
    return value if parsed.scheme in {"http", "https"} and parsed.netloc else ""


def _clean_label(value: str | None, fallback: str) -> str:
    value = (value or "").strip()
    return fallback if not value or value in {".", "-", "정보 없음", "미정"} else value


def render_card(
    item: dict,
    favorite: bool,
    fresh: bool = False,
    reasons: list[str] | None = None,
    key: str = "card",
) -> None:
    title = escape(_clean_label(item.get("title"), "공모전 제목 정보 미제공"))
    host = escape(_clean_label(item.get("host") or item.get("organizer"), "주최 기관 확인 필요"))
    deadline = item.get("deadline") or ""
    parsed_deadline = safe_date(deadline)
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    dday = (parsed_deadline - today).days if parsed_deadline else None

    if dday is None:
        deadline_label, tone = "마감일 확인 필요", "normal"
    elif dday < 0:
        deadline_label, tone = "마감", "normal"
    elif dday == 0:
        deadline_label, tone = "오늘 마감", "urgent"
    else:
        deadline_label = f"D-{dday}"
        tone = "urgent" if dday <= 3 else "soon" if dday <= 7 else "normal"

    from services.posters import valid
    image_url = valid(item.get("image_url"))
    colors = ("#E6EFFC","#FCE7E3","#E2F5EE","#F1E8FB","#FFF1D7","#F9E6F1")
    color = colors[sum(map(ord,title)) % len(colors)]
    image = ""
    if image_url:
        url = escape(image_url,quote=True)
        image = f'<a href="{url}" target="_blank" rel="noopener noreferrer" aria-label="{title} 포스터 확대" style="display:block;width:100%;height:100%;background:center / contain no-repeat url(&quot;{url}&quot;)"></a>'

    keywords = item.get("keywords") or []
    category_label = escape(item.get("source_category_raw") or " · ".join(keywords[:3]) or "분야 확인 필요")
    prize = escape(prize_label(item))
    score_html = '<p class="match">새 공고</p>' if fresh else ""
    why_text = " · ".join(reasons or [])
    why_html = f'<p class="why">{escape(why_text)}</p>' if why_text else ""

    official_url = _safe_http_url(item.get("official_url"))
    source_url = _safe_http_url(item.get("source_url"))
    title_url = official_url or source_url
    title_html = (
        f'<a href="{escape(title_url, quote=True)}" target="_blank" rel="noopener noreferrer">{title}</a>'
        if title_url
        else title
    )
    deadline_text = escape(deadline or item.get("period_raw") or "정보 미제공")

    st.markdown(
        f'<article class="contest-card"><div class="cover" style="background-color:{color};background-image:none">{image}</div>'
        f'<div class="card-content"><div class="topline"><span class="pill" title="{category_label}">{category_label}</span>'
        f'<span class="dday {tone}">{escape(deadline_label)}</span></div>'
        f'<h3>{title_html}</h3><p class="host">{host}</p>'
        f'<p class="meta">마감일 · {deadline_text}</p><p class="meta">{"최고 상금" if item.get("top_prize_raw") else "총상금"} · {prize}</p>'
        f'{score_html}{why_html}</div></article>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([3, 1])
    with left:
        if official_url:
            label = "주최기관 홈페이지" if item.get("official_link_type") == "기관 홈페이지" else "공식 공고 보기"
            st.link_button(label, official_url, use_container_width=True, key=key + "official")
        elif source_url:
            st.link_button("출처 사이트에서 확인", source_url, use_container_width=True, key=key + "source")
        else:
            st.button("공식 링크 정보 없음", disabled=True, use_container_width=True, key=key + "noofficial")
        sources = item.get("source_urls") or {}
        if len(sources) > 1:
            links = " · ".join(
                f"[{name}]({link})" for name, value in sources.items()
                if (link := _safe_http_url(value))
            )
            if links:
                st.caption(links)
    with right:
        application_url = _safe_http_url(item.get("application_url"))
        if application_url:
            st.link_button("신청하기", application_url, use_container_width=True, key=key + "apply")
        if st.button("★" if favorite else "☆", key=key + "fav", help="즐겨찾기 추가 또는 삭제", use_container_width=True):
            favorites = set(st.session_state.get("favorites", []))
            item_id = item.get("id")
            if item_id in favorites:
                favorites.remove(item_id)
            elif item_id:
                favorites.add(item_id)
            st.session_state.favorites = sorted(favorites)
            st.rerun()
