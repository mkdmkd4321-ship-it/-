# 배포 안내

압축 해제 후 app.py와 .github 폴더가 저장소 최상위에 오도록 등록하세요. Python 3.12, main, app.py를 선택합니다. 로컬 실행은 Windows에서 start.cmd로 시작합니다.

## 분야 판정
services/categories.py의 REVIEWED는 기존 공고 23건의 개별 분류입니다. 이후 공고도 같은 classify 함수를 거칩니다. 등록된 제목이 아니면 제목 규칙을 적용하고 단서가 없을 때만 명확한 단일 원문 분야를 참고합니다. 애매한 경우에는 분류 확인 필요로 남깁니다. 자동 분류에는 오류가 있을 수 있습니다. 여러 분야가 있는 경우 첫 번째가 분석용 대표 분야입니다.

# 나만의 공모전

**나에게 맞는 공모전을 찾는 가장 쉬운 방법**

공모전 정보를 한 화면에서 검색하고 전공·관심 분야·지역·참가 자격에 맞춰 좁혀 보는 Streamlit 프로젝트입니다. 수집 출처는 콘테스트코리아와 위비티이며, 신청 전에 주최 기관 원문을 확인하도록 공식 공고 링크를 우선 제공합니다.

## 주요 기능

- 두 사이트의 목록과 상세 페이지를 분리 수집하고 페이지 이동을 처리합니다.
- 관심 분야·전공 태그를 규칙 기반으로 추론하며 원문 참가 자격과 구분합니다.
- 제목, 주최, 마감일, 공식 주소 및 RapidFuzz 유사도를 조합해 보수적으로 중복 통합합니다.
- 화면의 **새 공모전 확인** 버튼을 누르면 두 출처를 확인하고 현재 앱의 데이터를 갱신합니다. GitHub Actions 예약 수집도 별도로 유지됩니다.
- GitHub Actions가 JSON 스냅샷을 갱신하고 Streamlit이 저장 데이터를 표시합니다.

## 프로젝트 구조

```text
app.py                         Streamlit UI
crawlers/common.py             robots 확인, 요청 간격, 재시도, 날짜 파싱
crawlers/contestkorea.py       콘테스트코리아 목록/상세 수집
crawlers/wevity.py             위비티 목록/상세 수집
services/preprocessing.py      표준화, 분야·전공 추론, 상금 파싱
services/deduplication.py      보수적 중복 병합
services/recommendation.py     이전 버전 점수 계산 (앱 미사용)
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
- 기본 요청 간격은 1.25초, 타임아웃 15초, 실패 재시도는 1회입니다. 사이트의 robots 정책을 지키며, 목록의 마지막 페이지까지 순회합니다. 403/429 응답을 받으면 해당 사이트 요청을 중단합니다.
- 신규 데이터가 하나도 수집되지 않으면 기존 정상 JSON과 업데이트 시각을 유지합니다.
- 이미 저장한 상세 URL은 보통 증분 실행에서 다시 열지 않고 신규 상세만 가져옵니다. 기존 상세 전체 점검은 6시간마다 수행합니다. 목록 페이지는 매 실행 확인하며, 상세 내용 변경은 전체 점검 전까지 반영이 늦을 수 있습니다.
- 원문 데이터(`category_raw`, `eligibility_raw`, 상금 원문)와 추론 태그(`categories`, `major_tags`)를 구분합니다. 값이 없으면 빈 값으로 남기며 실제 화면에서 미제공으로 안내합니다.
- 홈페이지/신청 레이블이 붙은 외부 링크를 후보로 추출합니다. 주최 기관 공고가 아닌 단순 기관 홈일 수 있으므로 카드를 통해 최종 확인하게 하고, 후보를 못 찾으면 출처 페이지를 제공합니다.
- 이미지는 원본 URL을 직접 표시합니다. 이미지 접근 또는 권리 제한을 우회해 복제하지 않습니다.

### 사이트 구조 확인 범위

- 위비티 상세 예시에서 `?c=find&s=1&gbn=viewok&gp=...&ix=...` 주소와 `분야`, `응모대상`, `주최/주관`, `접수기간`, `총 상금`, `1등 상금`, `홈페이지` 레이블을 확인했습니다. 목록의 접수 중/접수 예정 페이지 주소도 사이트 내 링크에서 확인했습니다.
- 콘테스트코리아 검색 결과에서 목록 URL(`/index.php?...page=...`)과 상세 URL(`/sub/view.php?...&str_no=...`) 패턴을 확인했습니다. 이 개발 실행기에서 해당 호스트로 직접 HTTP 요청을 보낼 수 없어 최신 HTML 및 robots 응답을 실행 검증하지 못했습니다. 파서는 CSS 클래스명을 임의로 가정하지 않고 관찰 가능한 URL 경로와 텍스트 레이블을 기준으로 작성했으며, 실제 Actions 로그에서 1차 검증해야 합니다.

## 탐색 기준

조건이 없으면 마감 전과 마감일 미상 공고를 모두 표시합니다. 필터 내부는 OR, 항목 사이는 AND입니다. 제목에서 분야와 전공 관련 단서를 찾고, 확인할 수 없는 조건은 일치로 취급하지 않습니다.

## 새 공고 확인

services/live.py가 앱 프로세스 하나에서 수집 요청을 공유합니다. 진행 중인 작업에 합류하며 완료 후 60초 동안 재수집을 차단합니다. 서버의 단조 시계로 남은 초를 계산하여 버튼 옆에 표시합니다. 두 출처의 접수 중·접수 예정 목록에서 페이지네이션 링크를 따라 마지막 목록 페이지까지 조회하고, 저장되지 않은 공고의 상세 페이지를 읽습니다. 사이트 응답 속도와 공고 수에 따라 수집에 몇 분 이상 걸릴 수 있습니다. 화면에는 신규 공고가 있으면 건수를 보여주고, 양쪽 목록을 정상 확인했지만 새 공고가 없으면 “새로 업데이트된 공고가 없습니다”라고 표시합니다. 수집에 실패한 경우 오류 세부 문구를 이용자 화면에 표시하지 않습니다. 새 공고 탭은 각 세션의 첫 방문 또는 이전 확인 이후 추가된 공고입니다. 수동 수집은 메모리에 저장되며 영구 저장은 별도 예약 수집이 담당합니다. 여러 서버 인스턴스에서는 별도의 공용 DB와 작업 큐가 필요합니다.

## 중복 제거

공식 주소가 같아도 제목 유사도가 94 이상이어야 통합합니다. 그렇지 않으면 제목 유사도가 높고 주최 또는 마감일도 일치해야 통합합니다. 제목만 비슷한 공모전은 합치지 않습니다. 정보가 풍부한 레코드를 우선하고 빈 값만 보완하며 원래 출처 URL을 보존합니다.

## 로컬 실행 (Windows)

Python 3.12 권장. Python 3.15에서는 현재 의존성 범위의 pandas 사전 빌드 패키지가 없어 설치 중 C++ 빌드 도구 오류가 날 수 있습니다.

```powershell
cd .\GONGMO_FIT
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

가상환경을 켠 터미널에서 위 명령을 순서대로 실행합니다. 실행 후 터미널에 표시된 `Local URL`을 브라우저에서 엽니다. 종료는 `Ctrl+C`입니다. 테스트는 `python -m pytest -q`로 실행합니다. 첫 수집을 하지 않아도 앱은 저장된 JSON으로 시작합니다.

## GitHub 업로드와 자동 갱신

1. GitHub에 저장소를 만들고 이 폴더의 파일 전체를 저장소 루트에 올립니다.
2. **Settings → Actions → General → Workflow permissions**에서 workflow가 저장소 내용을 쓰도록 허용합니다.
3. Actions 탭에서 **Refresh contest data → Run workflow**로 첫 실행을 확인합니다.
4. main에 수집 코드나 워크플로를 푸시하면 최초 실행합니다. 매시 07, 22, 37, 52분에 실행을 예약합니다. 예약 cron은 UTC 기준 15분 간격입니다. GitHub Actions 스케줄은 혼잡 시 늦거나 누락될 수 있어 정확한 15분 SLA를 보장하지 않습니다.

변경된 데이터 또는 전체 점검 시각만 `data/contests.json`에 커밋됩니다. 별도 DB나 유료 서버 없이 무료 GitHub 저장소에서 시작할 수 있지만, GitHub Actions 사용량과 저장소 커밋량 정책은 해당 서비스의 현재 한도에 따릅니다. workflow concurrency로 중복 실행을 방지합니다.

## Streamlit Community Cloud 배포

1. Community Cloud에서 GitHub 저장소, 브랜치, `app.py`를 선택해 배포합니다.
2. Streamlit Community Cloud의 **Advanced settings → Secrets**에 공개 저장소라면 다음 값을 넣어 최신 스냅샷을 읽게 합니다:

   ```toml
   GITHUB_REPOSITORY = "계정명/저장소명"
   DATA_BRANCH = "main"
   ```

   앱은 5분마다 raw JSON의 변경을 확인하고, 새 공모전 확인 버튼은 두 출처에 직접 요청합니다. Secrets를 설정하지 않으면 앱에 포함된 JSON을 사용합니다.
3. 비공개 저장소의 raw 파일은 인증이 필요합니다. 토큰을 코드에 넣지 마세요. 비공개 저장소를 쓸 경우 GitHub Actions artifact/별도 권한 저장 방식으로 바꿔야 합니다.
4. 첫 배포 전 Actions 로그와 공고·신청 링크를 직접 점검하세요.

Actions가 커밋한 내용과 Cloud 재실행 시점에 따라 화면 반영이 늦을 수 있으며, 정확히 15분 주기를 보장하지 않습니다.

## 사용 및 알려진 한계

- 전공·관심 분야는 규칙 기반 자동 분류이며 공식 참가 자격이 아닙니다. 공식 공고에서 자격과 제출 방법을 확인하세요.
- 즐겨찾기는 브라우저 세션에만 유지됩니다. JSON 다운로드·불러오기로 보관하고 복원할 수 있습니다.
- 화면 버튼으로 수집한 데이터는 해당 앱 실행 환경의 로컬 스냅샷입니다. Cloud 재시작 뒤에도 보존되는 데이터는 GitHub Actions가 저장소에 커밋한 스냅샷입니다.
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

## 화면 개선 및 실행 검토 (2026-12-12)

- 포스터가 단색 덮개에 가려지던 CSS를 수정하고, 이미지가 없을 때 같은 크기의 명확한 대체 화면을 표시합니다.
- 카드에서 누락되거나 점(`.`)만 있는 주최 정보, 잘못된 링크 스킴을 보정하고 마감일·상금·분야·추천 근거를 읽기 쉽게 정리했습니다.
- 이용 안내를 사용 순서와 데이터 해석으로 나눠 처음 방문한 평가자가 기능을 따라갈 수 있도록 보완했습니다.
- 이 작업 사본에 15분 주기의 GitHub Actions workflow와 `.gitignore`를 포함했습니다. GitHub에 올린 뒤 저장소 Actions 쓰기 권한과 실행 로그를 별도로 확인해야 자동 갱신됩니다.
- 현재 포함된 데이터 스냅샷은 2026-12-06 시각 기준입니다. 앱에서 저장 기준 시각과 두 사이트 확인 시각을 구분합니다.

## Live validation (2026-12-06)

- Ran the real HTTP collectors against both target sites: 23 records stored (Contest Korea 11, Wevity 12). The app filters out the one expired listing and displays 22.
- Verified the local Streamlit page renders the collected titles, posters, deadlines, and available source or official links.
- GitHub Actions and Streamlit Community Cloud deployment have not been verified yet. GitHub Actions runs every 15 minutes on a best-effort schedule; GitHub may delay scheduled workflows.
- On the user's Python 3.15.2 Windows environment, the existing Streamlit/pandas installation runs the app. A clean `pip install -r requirements.txt` cannot build pandas 2.3.3 without Visual Studio because this Python version has no compatible wheel in the current package index. Use Python 3.12 for a clean local setup.

## 팀 프로젝트 보고서 요약

본 프로젝트는 분산된 공모전 정보를 표준화해 검색하고, 선택한 조건을 충족하는 공모전을 표시하는 서비스다. 사이트별 HTML 수집, 원문/추론 값 분리, 보수적 중복 병합, 조건 필터, Streamlit 시각화, GitHub Actions 자동 갱신으로 구성된다. 수집 범위가 전체 시장을 대표하지 않음을 알리고, 최종 자격과 신청은 주최기관 공식 공고를 확인하도록 설계했다.

**팀원별 기여와 수행 소감은 실제 활동을 확인한 뒤 작성합니다.**

## 포스터 관리
두 출처 모두 공고별 업로드 경로와 제목을 대조합니다. 공통 메뉴 및 배너는 제외합니다. 포스터가 없으면 다음 목록 수집에서 재시도하며, 기존 공고는 수집 범위 내에서 6시간 간격으로 상세를 재확인합니다. 확인되지 않는 이미지는 파스텔 배경으로 대체됩니다. 포스터를 클릭하면 원본 이미지를 크게 볼 수 있습니다.
