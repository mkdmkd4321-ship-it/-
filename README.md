# 나만의 공모전

**나에게 맞는 공모전을 찾는 가장 쉬운 방법**

공모전 정보를 한 화면에서 검색하고 전공·관심 분야·지역·참가 자격에 맞춰 좁혀 보는 Streamlit 프로젝트입니다. 수집 출처는 콘테스트코리아와 위비티이며, 신청 전에 주최 기관 원문을 확인하도록 공식 공고 링크를 우선 제공합니다.

## 주요 기능

- 두 사이트의 목록과 상세 페이지를 분리 수집하고 페이지 이동을 처리합니다.
- 관심 분야·전공 태그를 규칙 기반으로 추론하며 원문 참가 자격과 구분합니다.
- 제목, 주최, 마감일, 공식 주소 및 RapidFuzz 유사도를 조합해 보수적으로 중복 통합합니다.
- 키워드 검색, 복수 필터, 마감·등록·상금 정렬, 설명 가능한 적합도, 즐겨찾기, 차트를 제공합니다.
- GitHub Actions가 JSON 스냅샷을 갱신하고 Streamlit이 저장 데이터를 표시합니다.

## 프로젝트 구조

```text
app.py                         Streamlit UI
crawlers/common.py             robots 확인, 요청 간격, 재시도, 날짜 파싱
crawlers/contestkorea.py       콘테스트코리아 목록/상세 수집
crawlers/wevity.py             위비티 목록/상세 수집
services/preprocessing.py      표준화, 분야·전공 추론, 상금 파싱
services/deduplication.py      보수적 중복 병합
services/recommendation.py     설명 가능한 가중치 추천
services/storage.py            원자적 JSON 읽기/쓰기
services/collector.py           부분 실패 내성 갱신
components/                     카드 및 분석 화면
data/contests.json              배포 데이터 스냅샷
update_data.py                  로컬/예약 수집 실행
.github/workflows/update.yml    예약 작업
tests/test_core.py              핵심 로직 테스트
```

## 데이터 출처와 수집

- [콘테스트코리아](https://www.contestkorea.com/), [위비티](https://www.wevity.com/)
- 목록 페이지에서 실제 상세 링크를 발견한 경우에만 상세를 요청합니다. 매 요청 전 해당 사이트 `robots.txt`를 확인하고, 접근을 제한하는 403/429 응답은 중단합니다.
- robots 파일을 가져오지 못하면 해당 호스트를 차단하는 fail-closed 방식입니다. 수집 전 이용약관 및 현재 robots 정책 확인 책임은 배포 운영자에게 있습니다.
- 기본 요청 간격은 1.25초, 타임아웃 15초, 실패 재시도는 1회입니다. 페이지/상세 상한을 둡니다.
- 신규 데이터가 하나도 수집되지 않으면 기존 정상 JSON과 업데이트 시각을 유지합니다.
- 이미 저장한 상세 URL은 보통 증분 실행에서 다시 열지 않고 신규 상세만 가져옵니다. 기존 상세 전체 점검은 6시간마다 수행합니다. 목록 페이지는 매 실행 확인하며, 상세 내용 변경은 전체 점검 전까지 반영이 늦을 수 있습니다.
- 원문 데이터(`category_raw`, `eligibility_raw`, 상금 원문)와 추론 태그(`categories`, `major_tags`)를 구분합니다. 값이 없으면 빈 값으로 남기며 실제 화면에서 미제공으로 안내합니다.
- 홈페이지/신청 레이블이 붙은 외부 링크를 후보로 추출합니다. 주최 기관 공고가 아닌 단순 기관 홈일 수 있으므로 카드를 통해 최종 확인하게 하고, 후보를 못 찾으면 출처 페이지를 제공합니다.
- 이미지는 원본 URL을 직접 표시합니다. 이미지 접근 또는 권리 제한을 우회해 복제하지 않습니다.

### 사이트 구조 확인 범위

- 위비티 상세 예시에서 `?c=find&s=1&gbn=viewok&gp=...&ix=...` 주소와 `분야`, `응모대상`, `주최/주관`, `접수기간`, `총 상금`, `1등 상금`, `홈페이지` 레이블을 확인했습니다. 목록의 접수 중/접수 예정 페이지 주소도 사이트 내 링크에서 확인했습니다.
- 콘테스트코리아 검색 결과에서 목록 URL(`/index.php?...page=...`)과 상세 URL(`/sub/view.php?...&str_no=...`) 패턴을 확인했습니다. 이 개발 실행기에서 해당 호스트로 직접 HTTP 요청을 보낼 수 없어 최신 HTML 및 robots 응답을 실행 검증하지 못했습니다. 파서는 CSS 클래스명을 임의로 가정하지 않고 관찰 가능한 URL 경로와 텍스트 레이블을 기준으로 작성했으며, 실제 Actions 로그에서 1차 검증해야 합니다.

## 추천 점수

기본 가중치는 관심 분야 35, 전공 30, 참가 자격 20, 지역/온라인 10, 개인·팀 방식 5입니다. 입력한 조건의 가중치 합으로 나누어 0~100점으로 정규화합니다. 관심 분야 복수 선택은 일치한 선택 비율을 반영합니다. 자격상 명백히 참가 불가한 조건은 추천에서 제외하고, 자격을 모르면 결과에 안내를 붙입니다. 점수는 수상 확률이 아니라 사용 조건과 공모전 특성의 적합도입니다.

## 중복 제거

공식 주소가 같으면 통합합니다. 그렇지 않으면 제목 유사도가 높고 주최 또는 마감일도 일치해야 통합합니다. 제목만 비슷한 공모전은 합치지 않습니다. 정보가 풍부한 레코드를 우선하고 빈 값만 보완하며 원래 출처 URL을 보존합니다.

## 로컬 실행 (Windows)

Python 3.11 권장:

```powershell
cd GONGMO_FIT
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python update_data.py
streamlit run app.py
```

테스트는 `pytest -q`로 실행합니다. Python 환경에서 실행해야 합니다. 첫 수집을 하지 않아도 앱은 빈 데이터 안내와 함께 실행됩니다.

## GitHub 업로드와 자동 갱신

1. GitHub에 저장소를 만들고 이 폴더의 파일 전체를 저장소 루트에 올립니다.
2. **Settings → Actions → General → Workflow permissions**에서 workflow가 저장소 내용을 쓰도록 허용합니다.
3. Actions 탭에서 **Refresh contest data → Run workflow**로 첫 실행을 확인합니다.
4. 예약 cron은 UTC 기준 15분 간격입니다. GitHub Actions 스케줄은 혼잡 시 늦거나 누락될 수 있어 정확한 15분 SLA를 보장하지 않습니다.

변경된 데이터 또는 전체 점검 시각만 `data/contests.json`에 커밋됩니다. 별도 DB나 유료 서버 없이 무료 GitHub 저장소에서 시작할 수 있지만, GitHub Actions 사용량과 저장소 커밋량 정책은 해당 서비스의 현재 한도에 따릅니다. workflow concurrency로 중복 실행을 방지합니다.

## Streamlit Community Cloud 배포

1. Community Cloud에서 GitHub 저장소, 브랜치, `app.py`를 선택해 배포합니다.
2. Streamlit Community Cloud의 **Advanced settings → Secrets**에 공개 저장소라면 다음 값을 넣어 최신 스냅샷을 읽게 합니다:

   ```toml
   GITHUB_REPOSITORY = "계정명/저장소명"
   DATA_BRANCH = "main"
   ```

   앱은 5분마다 raw JSON의 변경을 확인하고, 화면 버튼으로도 새로 읽을 수 있습니다. Secrets를 설정하지 않으면 앱에 포함된 JSON을 사용합니다.
3. 비공개 저장소의 raw 파일은 인증이 필요합니다. 토큰을 코드에 넣지 마세요. 비공개 저장소를 쓸 경우 GitHub Actions artifact/별도 권한 저장 방식으로 바꿔야 합니다.
4. 첫 배포 전 Actions 로그와 공고·신청 링크를 직접 점검하세요.

Actions가 커밋한 내용과 Cloud 재실행 시점에 따라 화면 반영이 늦을 수 있으며, 정확히 15분 주기를 보장하지 않습니다.

## 사용 및 알려진 한계

- 전공·관심 분야는 규칙 기반 자동 분류이며 공식 참가 자격이 아닙니다. 공식 공고에서 자격과 제출 방법을 확인하세요.
- 즐겨찾기는 브라우저 세션에만 유지됩니다. JSON 다운로드·불러오기로 보관하고 복원할 수 있습니다.
- 분석 그래프는 저장된 공모전의 분포이며 전체 시장을 대표하지 않습니다.
- 지역은 원문 텍스트에 지역명이 있을 때만 후보를 표시하며 잘못 추론될 수 있습니다.
- 원본 사이트가 수집을 막거나 구조를 바꾸면 새 데이터가 오지 않을 수 있습니다. 접근 우회 대신 공식 API/피드/제휴 경로를 검토해야 합니다.
- 운영 확장 시 허가된 데이터 피드, 영속 즐겨찾기, 수집 품질 알림, 파서용 고정 샘플 검증을 고려할 수 있습니다.

### 문제 해결

- 데이터 0건: Actions 로그 및 robots 차단 메시지를 확인합니다. robots 확인이 실패한 사이트는 안전상 수집하지 않습니다.
- 크롤러 결과 0건: 목록 URL 또는 마크업 변경 여부를 확인하고 우회 없이 공식 API/제휴 방식으로 전환합니다.
- 이미지가 보이지 않음: 원본 사이트의 외부 이미지 표시 제한일 수 있으며 카드 정보는 계속 표시됩니다.
- 업데이트가 오래됨: 저장소 기본 브랜치, JSON 커밋, Actions 실행 로그를 확인합니다.
- push 거부: workflow `contents: write`와 저장소 Actions 권한을 확인합니다.

## Live validation (2026-12-06)

- Ran the real HTTP collectors against both target sites: 23 records stored (Contest Korea 11, Wevity 12). The app filters out the one expired listing and displays 22.
- Verified the local Streamlit page renders the collected titles, posters, deadlines, and available source or official links.
- GitHub Actions and Streamlit Community Cloud deployment have not been verified yet. GitHub Actions runs every 15 minutes on a best-effort schedule; GitHub may delay scheduled workflows.
- On the user's Python 3.15.2 Windows environment, the existing Streamlit/pandas installation runs the app. A clean `pip install -r requirements.txt` cannot build pandas 2.3.3 without Visual Studio because this Python version has no compatible wheel in the current package index. Use Python 3.12 for a clean local setup.

## 팀 프로젝트 보고서 요약

본 프로젝트는 분산된 공모전 정보를 표준화해 검색하고, 개인 조건과 일치하는 공모전을 설명 가능한 점수와 함께 제시하는 서비스다. 사이트별 HTML 수집, 원문/추론 값 분리, 보수적 중복 병합, 가중치 추천, Streamlit 시각화, GitHub Actions 자동 갱신으로 구성된다. 수집 범위가 전체 시장을 대표하지 않음을 알리고, 최종 자격과 신청은 주최기관 공식 공고를 확인하도록 설계했다.

**팀원별 기여와 수행 소감은 실제 활동을 확인한 뒤 작성합니다.**
