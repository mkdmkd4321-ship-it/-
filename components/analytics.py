import pandas as pd
import streamlit as st

def show(items:list[dict]):
    if not items: st.info("분석할 데이터가 없습니다."); return
    rows=[{"분야":x.get("categories",["기타"])[0],"지역":x.get("location") or "정보 미제공","대상":", ".join(x.get("audience_tags",[])) or "정보 미제공","마감":x.get("deadline"),"상금":x.get("total_prize_won")} for x in items]
    df=pd.DataFrame(rows); a,b=st.columns(2)
    with a:
        st.markdown("#### 분야별 공모전 수")
        st.bar_chart(df["분야"].value_counts().rename("공모전 수"))
    with b:
        st.markdown("#### 개최 지역별 공모전 수")
        st.bar_chart(df["지역"].value_counts().rename("공모전 수"))
    a,b=st.columns(2)
    with a:
        st.markdown("#### 참가 대상별 공모전 수")
        st.bar_chart(df["대상"].value_counts().rename("공모전 수"))
    with b:
        st.markdown("#### 월별 마감 예정 공모전 수")
        dated=df.dropna(subset=["마감"]).copy()
        if not dated.empty:
            dated["마감 월"]=pd.to_datetime(dated["마감"],errors="coerce").dt.strftime("%Y-%m")
            st.bar_chart(dated["마감 월"].value_counts().sort_index().rename("공모전 수"))
    df["상금 구간"]=df["상금"].apply(lambda v:"정보 미제공" if pd.isna(v) else ("100만원 미만" if v<1_000_000 else "100만~500만원" if v<5_000_000 else "500만~1,000만원" if v<10_000_000 else "1,000만원 이상"))
    st.markdown("#### 총상금 구간별 공모전 수")
    st.bar_chart(df["상금 구간"].value_counts().rename("공모전 수"))
    st.caption("이 그래프는 현재 수집된 공모전의 분포이며, 공모전 시장 전체를 대표하지 않습니다.")
