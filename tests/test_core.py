from services.preprocessing import normalize_text,prize_number,enrich,prize_label
from services.deduplication import merge
from services.recommendation import score

def test_prize_parse():
    assert prize_number("총상금 1천만원")==10_000_000
    assert prize_number("상금 정보 미제공") is None

def test_dedup_requires_supporting_signal():
    a={"title":"AI 데이터 공모전","host":"A기관","deadline":"2026-12-20","source":["위비티"]}
    b={"title":"AI 데이터 공모전","host":"A기관","deadline":"2026-12-20","source":["콘테스트코리아"]}
    c={"title":"AI 데이터 공모전","host":"B기관","deadline":"2027-01-20","source":["다른 곳"]}
    assert len(merge([a,b,c]))==2

def test_recommendation_and_ineligible_exclusion():
    item=enrich({"title":"데이터 분석 공모전","eligibility_raw":"대학생 누구나","description":"온라인 제출","source":[]})
    points,reasons,eligible=score(item,{"major":"통계학 및 데이터사이언스","interests":["데이터 분석 및 통계"],"location":"부산","status":"대학생","participation":""})
    assert points==100 and eligible and reasons
    item["eligibility_raw"]="고등학생만 참가 가능"
    assert score(item,{"status":"대학생"})[2] is False

def test_normalization():
    assert normalize_text(" AI · 데이터! ")=="ai데이터"


def test_major_threshold_rejects_unrelated_literature():
    item=enrich({"title":"2027년 신춘문예 공모", "source":[]})
    points,_,eligible=score(item,{"major":"통계학 및 데이터사이언스"})
    assert eligible and points < 75
    assert item["keywords"]==["문학·글쓰기"]


def test_keywords_are_limited_and_source_menus_are_ignored():
    item=enrich({"title":"AI 영상 스타트업 사회문제 아이디어 공모", "source":["위비티"], "category_raw":"예체능/미술/음악, 봉사활동"})
    assert len(item["keywords"]) <= 3
    assert "미술·디자인" not in item["keywords"]


def test_noisy_prize_copy_is_hidden():
    assert prize_label({"total_prize_raw":"대회·공모전 " + "상세페이지 메뉴 "*50})=="정보 미제공"
    assert prize_label({"top_prize_raw":"500만원"})=="500만원"
