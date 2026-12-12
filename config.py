"""Shared configuration and controlled vocabularies."""
from zoneinfo import ZoneInfo
KST = ZoneInfo("Asia/Seoul")
DATA_PATH = "data/contests.json"
SOURCES = {"콘테스트코리아": "https://www.contestkorea.com/", "위비티": "https://www.wevity.com/"}
CATEGORIES = ["AI 및 인공지능", "데이터 분석 및 통계", "IT 및 소프트웨어", "과학 및 공학", "경제 및 금융", "경영 및 마케팅", "창업 및 아이디어", "디자인", "영상 및 콘텐츠", "문학 및 글쓰기", "사회 및 공공정책", "환경 및 ESG", "문화 및 예술", "교육 및 학술", "대외활동 및 기자단", "분류 확인 필요"]
MAJORS = ["통계학 및 데이터사이언스", "컴퓨터공학 및 AI", "수학", "경영학", "경제학", "기계공학", "전기전자공학", "산업공학", "인문학", "사회과학", "디자인 및 예체능", "기타", "전공 무관"]
REGIONS = ["전국", "서울", "경기", "인천", "부산", "울산", "경남", "대구", "경북", "대전", "세종", "충남", "충북", "광주", "전남", "전북", "강원", "제주", "온라인"]
