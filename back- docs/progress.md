# 백엔드 진행 현황

- 작성: @hohy9898-byte
- 기준일: 2026-12-11 오후 (처음 작성 12-09, 12-10·12-11 오전 갱신)
- 기준 브랜치: `main`

## 요약

SRS의 백엔드 기능을 CR-001까지 전부 만들었다. 마지막 남았던 AI 추천의 LLM 연동(CR-001-3)은 `cr001-llm` 브랜치에 올려 두었고 PR 머지를 기다리는 중이다. 나머지는 전부 main에 들어가 있다.

- P0: 가입부터 친구 트리에 메시지 달기, 읽기, 고치기/떼기까지 된다. AI 추천도 GMS를 거쳐 실제로 문장을 골라 준다. 응답은 3~4초쯤 걸린다. main에는 아직 LLM 호출이 빠진 버전이 있어서, `cr001-llm`이 머지되기 전까지 main에서는 502가 온다.
- P1: 리뷰, 출석과 포인트, 상점 구매, 트리 꾸미기. 끝.
- P2: 답장 오너먼트. 끝.
- 테스트 158개(`cr001-llm` 기준), 전부 통과.

12-09에는 P0가 다 끝났다고 적었는데 그 뒤에 CR-001로 AI 추천이 P0에 들어왔다. 12-11에 GMS 키를 받아서 LLM 호출까지 붙였다(CR-001-3).

프론트 작업에 필요한 건 `back- docs/frontend_handoff.md`에 따로 모았다. S01~S19 템플릿 초안과 넘기는 값이 다 들어 있다.

## 단계별 작업 내역

BE-01 설계 (`docs/BE-01-design`)
DB 모델, ERD, 화면별 URL/뷰/폼을 정리했다. `back- docs/db/database.md`, `back- docs/interface/interface.md`, PDF 두 개.

BE-02 프로젝트 기본 구조
Django 5.2, SQLite. 앱은 accounts, books, rollingpaper, attendance, shop 다섯 개. 모델은 이때 전부 만들어 뒀다. 포인트 음수 금지, 자기 트리에 메시지 금지, 리뷰는 책당 1개 같은 규칙은 DB 제약조건으로 걸었다.

BE-03 기본 데이터
기본 오너먼트 5종, 기본 토퍼, 상점 아이템, 도서 24권을 fixture로 넣었다. `python manage.py loaddata items books`.

BE-04 회원가입, 마이페이지
가입하면 바로 로그인되고 기본 토퍼가 달린다. 마이페이지는 받은/보낸 메시지 탭과 연속 출석일을 보여 준다.

BE-05 책장, 도서 상세
인기순/평점순/최신순 정렬, 제목·저자 검색, 인기 TOP5. 평균 평점, 리뷰 수, 선물 수는 저장하지 않고 조회할 때 계산한다.

DOCS DB 선택 이유
SQLite를 고른 이유와 PostgreSQL, MySQL 비교. `back- docs/db/db_choice.md`.

BE-06 친구 트리에 메시지 달기
친구 찾기 → 친구 트리 → 랜덤 책 뽑기 → 메시지 쓰기. 오너먼트는 기본 5종 + 내가 산 것만 고를 수 있다.

BE-07 (+BE-08) 내 트리, 메시지 상세/수정/삭제
내 트리 화면, 메시지 상세(쓴 사람/받은 사람 화면 분리), 수정, 삭제. 남의 메시지는 주소를 직접 쳐도 못 읽는다. BE-08은 P0 테스트 정리였는데 BE-07 하면서 같이 끝나서 묶었다.

아래 PR 번호는 GitHub 기준이다.

CR-001-1 발췌문 (#42)
AI 추천에 넘길 발췌문 모델과 `load_excerpts` 명령. 실제 발췌문은 저작권 때문에 저장소에 안 올리고 `data/excerpts.json`으로 로컬에서만 불러온다.

BE-12 시연용 더미 데이터 (#42)
`seed_demo` 명령으로 회원 5명, 메시지 16개를 만든다. 이슈 #32의 더미 데이터 부분.

NFR-06 환경 정리 (#42)
`.env.example`에 AI 추천 설정 추가, README에 실행 방법 정리.

하단 탭 표시 (#42)
`active_tab`을 context processor로 한 번에 넘긴다. 로그인한 사람이 로그인/가입 화면에 오면 홈으로 보내는 건 BE-04에서 이미 돼 있어서 테스트만 추가했다.

CR-001-2 AI 인용 추천 API (#43)
`POST /books/<id>/quotes/`. 하루 20회 제한은 카운터 테이블에 조건부 UPDATE 한 번으로 막았다. LLM이 준 문장이 발췌문에 그대로 있는지 다시 확인해서 지어낸 문장은 버린다. LLM 호출 함수(`call_llm`)만 GMS 형식을 몰라서 비워 뒀다.

BE-13 도서 리뷰 (#44)
도서 상세에서 별점 1~5와 리뷰 작성, 수정, 삭제. 책 하나에 리뷰 하나라 두 번째로 쓰려고 하면 수정 화면으로 보낸다.

BE-09, BE-10 출석과 포인트 (#44)
로그인한 상태로 들어오면 미들웨어가 하루 한 번 출석을 찍는다. 매일 +3, 연속 7일마다 +10, 크리스마스 +25. 출석, 포인트 내역, 합계를 한 트랜잭션으로 묶었다. 내 트리에 출석 알림이 한 번 뜨고, `/attendance/`에 출석 캘린더(S16)가 있다.

BE-11 상점과 꾸미기 (#44)
상점(S17), 구매 확인(S18), 꾸미기(S19). 구매는 "포인트가 가격 이상일 때만 깎기"를 UPDATE 한 번으로 해서 두 번 눌러도 잔액보다 많이 못 쓴다. 꾸미기는 기본 + 산 장식만 고를 수 있다.

BE-14 답장 오너먼트 (#45)
받은 메시지(S11)에서 보낸 사람 트리로 책 뽑기부터 다시 시작한다. `?reply_to=`를 끝까지 달고 가고, 내가 받은 메시지이고 그 사람 트리일 때만 답장으로 연결한다.

CR-001-3 GMS로 LLM 연동 (`cr001-llm`, PR 대기)
GMS는 회사별 원래 API를 그대로 중계하는 방식이라 Anthropic 공식 SDK에 주소만 GMS로 바꿔서 붙였다. GMS가 키를 `x-api-key` 헤더로만 받아서 SDK가 보내는 `Authorization` 헤더는 뺐다. 응답은 JSON 스키마를 지정해서 받고, thinking은 끄고 effort는 low로 했다. 기본 모델은 Claude Sonnet 5.5였다가 12-21에 Haiku 5.5로 바꿨다.

LLM 6종 비교 (`cr001-llm`)
Claude Sonnet 5.5·Haiku 5.5, GPT-5.4 mini·nano, Gemini 3.5 Flash·Flash-Lite를 같은 발췌문으로 돌렸다. 모두 1~4초 안에 왔고 지어낸 문장은 없었다. 추천 이유가 가장 자연스러운 쪽이 Claude여서 Sonnet 5.5로 정했다. 자세한 건 `back- docs/llm/llm_choice.md` 5장.

LLM 6종 재측정 (12-21)
같은 방식으로 48번 다시 불렀다. 전부 5.2초 안에 왔고 지어낸 문장, JSON 오류는 없었다. 순위는 12-11과 같지만, Sonnet보다 1.5초쯤 빠르고 비용이 1/20인 Haiku 5.5를 기본으로 바꿨다. 비교 스크립트는 `back- docs/llm/compare_llm.py`. 자세한 건 `llm_choice.md` 6장.

각 단계에서 왜 그렇게 했는지는 `back- docs/impl/` 아래 노트에 적어 뒀다.

## 지금 동작하는 화면

로그인 없이
- `/` 시작 화면 (로그인했으면 내 트리)
- `/accounts/login/`, `/accounts/signup/`

로그인 필요
- `/` 내 트리 (S04)
- `/accounts/mypage/` 마이페이지 (S12)
- `/users/search/?q=` 친구 찾기 (S05)
- `/trees/<아이디>/` 친구 트리 (S06)
- `/trees/<아이디>/draw/` 책 뽑기 (S07)
- `/trees/<아이디>/write/<책id>/` 메시지 쓰기 (S08)
- `/messages/<id>/` 메시지 상세 (S09, S11)
- `/messages/<id>/edit/` 수정, `/messages/<id>/delete/` 삭제 확인 (S10)
- `/books/` 책장, `/books/<id>/` 도서 상세 (S13, S14)
- `/books/<id>/reviews/new/` 리뷰 쓰기 (S15), `/reviews/<id>/edit/` 수정, `/reviews/<id>/delete/` 삭제(POST)
- `/attendance/?ym=2026-12` 출석 캘린더 (S16)
- `/shop/?category=` 상점 (S17), `/shop/<id>/buy/` 구매 확인 (S18)
- `/decorate/` 트리 꾸미기 (S19)
- 받은 메시지 상세에서 답장 오너먼트 달기 (`/trees/<아이디>/draw/?reply_to=<id>`)
- `/books/<id>/quotes/` AI 추천 API (S08에서 JS로 POST. `.env`에 GMS 키가 있어야 동작)
- 로그아웃은 `/accounts/logout/`에 POST

## 이슈 번호와 작업 번호

팀원이 만든 이슈의 BE 번호와 내가 커밋에 쓴 번호가 다르다. 맞춰 보면 이렇다.

- #21 BE-01 환경 설정, #22 BE-02 DB 모델링: 내 BE-01, BE-02. 끝
- #23 BE-03 회원가입: 내 BE-04. 끝
- #24 BE-04 도서·발췌문: 도서는 내 BE-05, 발췌문은 CR-001-1. 끝
- #25 BE-05 랜덤 도서, #26 BE-06 작성: 내 BE-06. 끝
- #27 BE-07 조회·수정·삭제: 내 BE-07. 끝
- #28 BE-08 마이페이지: 내 BE-04. 끝
- #38 BE-14 회원 검색·친구 트리·답장: 내 BE-06, BE-07, 답장은 BE-14. 끝
- #32 BE-12 더미 데이터·권한·테스트: 더미 데이터는 BE-12로 했고, 권한과 테스트는 단계마다 써 왔다. 마지막에 한 번 더 점검
- #39 BE-15, #40 BE-16 AI 추천: 끝. CR-001-3은 PR 머지 대기
- #29 BE-09 출석, #30 BE-10 포인트: 끝
- #31 BE-11 구매·적용: 끝
- #37 BE-13 리뷰: 끝

P1부터는 커밋을 이슈 번호에 맞췄다. 끝난 이슈는 GitHub에서 아직 열려 있어서 커밋을 달고 닫아야 한다.

## 로컬에서 돌려 보기

README의 "로컬 실행"에 정리했다. 화면 확인은 `python manage.py seed_demo`로 더미 회원을 넣고 하면 된다.

`cr001-llm`이 머지되면 `pip install -r requirements.txt`를 한 번 더 해야 한다(`anthropic` 패키지 추가). AI 추천을 쓰려면 `.env`에 `LLM_BASE_URL`과 각자 받은 GMS 키를 넣는다. `.env.example`에 예시가 있다.

표지를 채우려면 `python manage.py migrate` 후 `.env`에 `NL_API_KEY`(국립중앙도서관)를 넣고 `python manage.py fetch_covers --dry-run`으로 먼저 확인한 뒤 `fetch_covers`를 돌린다. Book에 `isbn`, `cover_url`이 추가됐다(database.md 3.2).

## 남은 일

- `cr001-llm` PR 머지
- 실제 책 발췌문 준비. 발췌문이 들어오면 `load_excerpts`로 넣고, 응답 시간과 추천 품질을 한 번 더 확인한다.
- CR-001.md 4장의 가정 7가지는 아직 팀원 확인을 못 받았다. 특히 실패한 요청도 하루 20회에 넣을지.
- 국립중앙도서관 인증키(발급 중)를 받으면 `fetch_covers --dry-run`으로 실제 응답 확인하기. 요청 파라미터와 응답 필드(EA_ISBN, TITLE_URL)는 안내 문서를 보고 짰고, 실제 키로는 아직 확인 못 했다. 알라딘 Open API는 신규 지원이 끊겨 쓰지 않는다.
- 끝난 이슈 닫기.
- 원격에 머지 끝난 브랜치가 남아 있어서 정리해야 한다.

브랜치는 PR 하나에 하나만 두고, 머지하면 지운다. 문서만 바꿀 때는 main에 바로 올린다.
