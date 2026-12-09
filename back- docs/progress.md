# 백엔드 진행 현황

- 작성: @hohy9898-byte
- 기준일: 2026-12-09
- 기준 브랜치: `p0` (최신 커밋 `32af16b`)

## 요약

P0(필수 기능)는 다 끝났다. 가입부터 친구 트리에 메시지 달기, 받은 메시지 읽기, 내가 쓴 메시지 고치기/떼기까지 한 바퀴 돈다. 테스트는 56개 있고 전부 통과한다.

아직 main에는 아무것도 머지하지 않았다. 브랜치를 단계마다 앞 단계 위에 쌓아 와서, `p0`를 머지하면 BE-02부터 BE-07까지 한 번에 들어간다. 설계 문서(BE-01)만 `docs/BE-01-design` 브랜치에 따로 있다.

P1(리뷰, 출석/포인트, 상점, 꾸미기)은 아직 시작 전이다.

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
- 로그아웃은 `/accounts/logout/`에 POST

## 프론트 작업할 때 참고

템플릿은 기능 확인용으로 CSS 없이 최소한만 만들어 뒀다. 디자인 입힐 때는 템플릿 파일을 그대로 고치면 되고, 뷰가 넘기는 변수 이름만 지켜 주면 된다.

- 공통 레이아웃과 하단 탭: `templates/base.html`
- 트리 그림: `templates/includes/tree.html` 하나를 내 트리, 친구 트리가 같이 쓴다. 넘어가는 값은 `tree_owner`, `ornaments`, `topper`, `background`.
- 페이지 이동: `templates/includes/pagination.html`
- 오너먼트는 한 화면에 8개, 오래된 것부터.
- 알림 문구("오너먼트를 걸었어요" 등)는 Django messages로 나간다. `base.html`에서 출력한다.

화면별로 넘기는 변수는 interface.md 3장에 정리돼 있다. 바뀐 건 하나다. 내 트리도 친구 트리처럼 8개씩 페이지를 나눠서 `ornaments` 대신 `page_obj`를 넘긴다.

## 로컬에서 돌려 보기

```
.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py loaddata items books
python manage.py runserver
```

`.env`는 `.env.example`을 복사해서 만든다. 흐름을 보려면 계정이 두 개 필요하다(내 트리에는 메시지를 못 다니까).

테스트는 `python manage.py test`.

## 남은 일

P1
- BE-09 도서 리뷰 작성/수정/삭제
- BE-10 출석 체크(로그인하면 자동), 포인트 지급, 출석 캘린더
- BE-11 상점 구매
- BE-12 트리 꾸미기(토퍼, 배경)

P2
- BE-13 받은 메시지에 답장

머지는 BE-01 설계 브랜치 먼저, 그다음 `p0` 순서로 하려고 한다. 프론트 쪽에서 백엔드 코드가 필요하면 말해 주면 바로 PR 올리겠다.
