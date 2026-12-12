from __future__ import annotations

from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from services.preprocessing import safe_date


def _top_label(counts: Counter) -> tuple[str, int]:
    return counts.most_common(1)[0] if counts else ("집계 가능한 정보 없음", 0)


def _primary_category(item: dict) -> str:
    """Use the visible, title-derived keyword first for consistent analysis."""
    return (item.get("keywords") or item.get("categories") or ["기타"])[0]


def show(items: list[dict]) -> None:
    if not items:
        st.info("현재 분석 범위에 공모전이 없습니다. 필터를 줄이거나 전체 데이터로 바꿔 보세요.")
        return

    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    categories = Counter(_primary_category(item) for item in items)
    regions = Counter(item.get("location") or ("온라인" if item.get("online") else "정보 미제공") for item in items)
    audience = Counter(tag for item in items for tag in (item.get("audience_tags") or []))
    deadlines = [safe_date(item.get("deadline")) for item in items]
    deadlines_known = [value for value in deadlines if value]
    closing_7d = sum(0 <= (value - today).days <= 7 for value in deadlines_known)
    missing_deadline = sum(value is None for value in deadlines)
    missing_location = sum(not item.get("location") and item.get("online") is not True for item in items)
    known_prize = sum(item.get("total_prize_won") is not None for item in items)
    top_category, top_category_count = _top_label(categories)
    top_region, top_region_count = _top_label(regions)

    a, b, c, d = st.columns(4)
    a.metric("분석 대상", f"{len(items)}건")
    b.metric("7일 이내 마감", f"{closing_7d}건")
    c.metric("상금 정보 확인", f"{known_prize}건")
    d.metric("마감일 확인 필요", f"{missing_deadline}건")

    st.markdown("#### 데이터에서 보이는 점")
    notes = [
        f"가장 많이 모인 분야는 **{top_category}**로 {top_category_count}건입니다.",
        f"지역 정보 기준으로 **{top_region}**이 가장 많습니다 ({top_region_count}건).",
        f"현재 목록 중 {closing_7d}건은 오늘부터 7일 안에 마감하고, {missing_deadline}건은 마감일을 확인할 수 없습니다.",
        f"상금 정보가 있는 공모전은 {known_prize}/{len(items)}건이며, 지역 정보가 없는 공모전은 {missing_location}건입니다.",
    ]
    st.markdown("\n".join(f"- {note}" for note in notes))

    frame = pd.DataFrame(
        [
            {
                "분야": _primary_category(item),
                "지역": item.get("location") or ("온라인" if item.get("online") else "정보 미제공"),
                "마감": safe_date(item.get("deadline")),
                "총상금": item.get("total_prize_won"),
            }
            for item in items
        ]
    )
    left, right = st.columns(2)
    with left:
        st.markdown("#### 분야별 공모전 수")
        st.bar_chart(frame["분야"].value_counts().rename("공모전 수"))
    with right:
        st.markdown("#### 지역별 공모전 수")
        st.bar_chart(frame["지역"].value_counts().rename("공모전 수"))

    left, right = st.columns(2)
    with left:
        st.markdown("#### 월별 마감 예정 공모전 수")
        dated = frame.dropna(subset=["마감"]).copy()
        future = dated[dated["마감"] >= today]
        if future.empty:
            st.caption("앞으로 마감하는 공모전의 날짜 정보가 없습니다.")
        else:
            future["마감 월"] = pd.to_datetime(future["마감"]).dt.strftime("%Y-%m")
            st.bar_chart(future["마감 월"].value_counts().sort_index().rename("공모전 수"))
    with right:
        st.markdown("#### 총상금 구간별 공모전 수")
        prize = frame["총상금"]
        buckets = prize.map(
            lambda value: "정보 미제공"
            if pd.isna(value)
            else "100만원 미만"
            if value < 1_000_000
            else "100만~500만원"
            if value < 5_000_000
            else "500만~1,000만원"
            if value < 10_000_000
            else "1,000만원 이상"
        )
        st.bar_chart(buckets.value_counts().rename("공모전 수"))

    if audience:
        st.markdown("#### 참가 대상이 명시된 공모전")
        st.bar_chart(pd.Series(audience).sort_values(ascending=False).rename("공모전 수"))
    st.caption("분야·지역은 수집된 원문을 바탕으로 한 분류이며 오분류 또는 누락이 있을 수 있습니다. 이 표본은 수집 범위에 한정되며 공모전 시장 전체를 대표하지 않습니다.")
