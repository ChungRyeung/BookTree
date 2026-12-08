# BookTree 인터페이스 설계

| 항목 | 내용 |
| --- | --- |
| 문서 | `back- docs/interface/interface.md` |
| 버전 | v0.1.0 |
| 작성일 | 2026-12-04 |
| 수정일 | 2026-12-07 |
| 작성자 | @hohy9898-byte (Backend · DB) |
| 기준 문서 | `dev_docs/BookTree_SRS.md` v0.1.0, `back- docs/db/database.md` v0.1.0 |

---

## 1. 설계 원칙

- REST API(DRF)는 두지 않는다. **Django MTV 구조(URL → View → Template)** 로 화면을 서버에서 렌더링한다.
- 조회는 GET, 상태를 바꾸는 요청(작성, 수정, 삭제, 구매, 로그아웃, 꾸미기 저장)은 **POST + CSRF 토큰**으로만 받는다 (NFR-09).
- POST 성공 후에는 항상 redirect 한다 (PRG 패턴). 검증 실패 시 같은 템플릿을 폼 오류와 함께 다시 렌더링한다.
- 로그인 필수는 `LoginRequiredMiddleware`로 전체에 걸고, S01~S03만 `@login_not_required`로 연다 (FR-01).
- 권한 검사는 뷰 맨 앞에서 하고, 실패하면 `PermissionDenied`(403) 또는 안내 페이지를 보여 준다 (NFR-03).
- 사용자 입력은 템플릿 자동 이스케이프로 출력한다. `|safe`는 쓰지 않는다.
- URL name은 `앱이름:동작` 형식으로 짓고 템플릿에서는 `{% url %}`만 쓴다.

## 2. 공통 사항

### 2.1 URL 루트

| prefix | 앱 | `app_name` |
| --- | --- | --- |
| `/` | (프로젝트) | – |
| `/accounts/` | accounts | `accounts` |
| `/users/`, `/trees/`, `/messages/` | rollingpaper | `rollingpaper` |
| `/books/`, `/reviews/` | books | `books` |
| `/attendance/` | attendance | `attendance` |
| `/shop/`, `/decorate/` | shop | `shop` |

### 2.2 템플릿 구조

```
templates/
  base.html              # 공통 레이아웃, 하단 탭, messages 프레임워크 출력
  includes/
    tab_bar.html         # 내 트리 · 친구 찾기 · 책장 · 상점 · 마이
    tree.html            # 트리 + 오너먼트 + 장식 (S04, S06, S19 공용)
    book_card.html       # 도서 카드 (S07, S13, S14 공용)
    message_row.html     # 메시지 목록 행 (S12)
    pagination.html
  accounts/  books/  rollingpaper/  attendance/  shop/
```

- 비로그인 화면(S01~S03)은 하단 탭이 없는 `base_guest.html`을 쓴다.
- 하단 탭의 현재 위치는 각 뷰가 넘기는 `active_tab` 값으로 표시한다.

### 2.3 공통 컨텍스트

`context_processors.py`에서 모든 템플릿에 넘긴다.

| 이름 | 내용 |
| --- | --- |
| `user` | 로그인 사용자 (Django 기본) |
| `messages` | 일회성 알림 (Django messages 프레임워크) |
| `attendance_notice` | 오늘 처음 출석했을 때만 `{points, streak}` — S04 상단 알림용 (FR-08) |

### 2.4 오류 화면

| 상황 | 처리 |
| --- | --- |
| 비로그인 접근 | 로그인 화면으로 redirect (`?next=` 유지) |
| 권한 없음 | 403 → `403.html` |
| 없는 대상 | 404 → `404.html` (`get_object_or_404`) |
| 메시지 내용 열람 권한 없음 | 403 대신 안내 문구 "메시지는 트리 주인만 읽을 수 있어요" (FR-06) |

## 3. 화면별 인터페이스

표기: 🔒 로그인 필요, 🔓 비로그인 전용

### 3.1 accounts

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S01 시작 / S04 내 트리 | `/` | `home` | GET | `home` |
| S02 로그인 🔓 | `/accounts/login/` | `accounts:login` | GET, POST | `LoginView` |
| S03 회원가입 🔓 | `/accounts/signup/` | `accounts:signup` | GET, POST | `signup` |
| 로그아웃 🔒 | `/accounts/logout/` | `accounts:logout` | POST | `LogoutView` |
| S12 마이페이지 🔒 | `/accounts/mypage/` | `accounts:mypage` | GET | `mypage` |

**`home`**
- 비로그인: `accounts/start.html` (S01)
- 로그인: `rollingpaper/my_tree.html` (S04)
- context: `tree_owner`, `ornaments`(받은 메시지 전체, 오래된 순), `received_count`, `topper`, `background`

**`signup`**
- form: `SignUpForm(username, nickname, password1, password2)`
- 성공: User 생성 + 기본 토퍼 지정 → 자동 로그인 → `home`
- 실패: 폼 오류와 함께 다시 렌더링

**`LoginView`**
- 성공: `next` 또는 `home`. 실패: 입력 칸 아래 오류 메시지
- 이미 로그인한 사용자가 S01~S03에 오면 `home`으로 보낸다.

**`LogoutView`**
- 성공: S01(`home`)으로 redirect

**`mypage`**
- query: `tab=received|sent` (기본 `received`)
- context: `profile`(닉네임, 아이디, 포인트), `received_count`, `sent_count`, `streak`, `tab`, `message_list`(최신순)

### 3.2 rollingpaper

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S05 친구 찾기 | `/users/search/` | `rollingpaper:search` | GET | `user_search` |
| S06 친구 트리 | `/trees/<username>/` | `rollingpaper:tree` | GET | `tree_detail` |
| S07 랜덤 도서 | `/trees/<username>/draw/` | `rollingpaper:draw` | GET | `draw_book` |
| S08 메시지 작성 | `/trees/<username>/write/<book_id>/` | `rollingpaper:create` | GET, POST | `message_create` |
| S09 / S11 메시지 상세 | `/messages/<id>/` | `rollingpaper:detail` | GET | `message_detail` |
| S08 메시지 수정 | `/messages/<id>/edit/` | `rollingpaper:update` | GET, POST | `message_update` |
| S10 삭제 확인 | `/messages/<id>/delete/` | `rollingpaper:delete` | GET, POST | `message_delete` |

모든 화면 🔒

**`user_search`**
- query: `q` (닉네임 또는 아이디 일부)
- context: `q`, `results`(본인 제외, `received_count` 포함)
- `q`가 비어 있으면 결과 없이 검색창만 보여 준다.

**`tree_detail`**
- `<username>`이 본인이면 `home`으로 redirect
- query: `page` (8개씩)
- context: `tree_owner`, `page_obj`, `received_count`, `topper`, `background`
- 오너먼트마다 `is_mine`(내가 쓴 것인지)을 넘겨 템플릿에서 링크 여부를 정한다.

**`draw_book`**
- 대상이 본인이면 403
- `Book.objects.order_by("?").first()`로 한 권 뽑는다. 도서 0권이면 "아직 등록된 책이 없어요" 안내 (FR-03)
- context: `tree_owner`, `book`(avg_rating, review_count, gift_count 포함)
- "다른 책 뽑기" = 같은 URL을 다시 GET. "이 책으로 쓰기" = `rollingpaper:create` 링크
- query `reply_to=<message_id>`가 있으면 작성 화면까지 그대로 넘긴다 (FR-14, P2)

**`message_create`**
- 대상이 본인이면 403. `book_id`는 URL에 고정되어 새로 고침해도 바뀌지 않는다.
- form: `MessageForm(kind, quote, content, ornament)`
  - `ornament` 선택지: 기본 오너먼트 + 내가 산 오너먼트
  - `kind=RECOMMEND`면 `quote`를 비워서 저장
- 성공: `rollingpaper:tree`로 redirect + "오너먼트를 걸었어요" 알림

**`message_detail`**
- `request.user == sender` → `rollingpaper/message_detail_sender.html` (S09, 수정·삭제 버튼)
- `request.user == receiver` → `rollingpaper/message_detail_owner.html` (S11, 책 정보 보기·답장 버튼)
- 그 외 → 안내 문구 화면
- context: `message`(sender, receiver, book 포함)

**`message_update`**
- 작성자만 가능, 아니면 403
- form: `MessageForm` (도서는 바꿀 수 없음 → 폼에 없음)
- 성공: `rollingpaper:detail`로 redirect

**`message_delete`**
- 작성자만 가능, 아니면 403
- GET: 확인 화면(S10). POST: 삭제 후 `rollingpaper:tree`(받은 사람 트리)로 redirect

### 3.3 books

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S13 책장 | `/books/` | `books:list` | GET | `book_list` |
| S14 도서 상세 | `/books/<id>/` | `books:detail` | GET | `book_detail` |
| S15 리뷰 쓰기 | `/books/<id>/reviews/new/` | `books:review_create` | GET, POST | `review_create` |
| 리뷰 수정 | `/reviews/<id>/edit/` | `books:review_update` | GET, POST | `review_update` |
| 리뷰 삭제 | `/reviews/<id>/delete/` | `books:review_delete` | POST | `review_delete` |

모든 화면 🔒

**`book_list`**
- query: `sort=popular|rating|new` (기본 `popular`), `q`(제목 또는 저자)
- context: `top5`(선물된 횟수 상위 5권), `books`, `sort`, `q`

**`book_detail`**
- context: `book`(avg_rating, review_count, gift_count), `my_review`, `reviews`(내 리뷰 제외, 최신순)
- `my_review`가 있으면 "리뷰 쓰기" 버튼을 숨기고 맨 위에 수정·삭제 버튼과 함께 보여 준다.

**`review_create`**
- 이미 리뷰가 있으면 `review_update`로 redirect
- form: `ReviewForm(rating, content)`
- 성공: `books:detail`로 redirect

**`review_update` / `review_delete`**
- 작성자만 가능, 아니면 403
- 성공: `books:detail`로 redirect
- 삭제 확인은 JS `confirm()`으로 처리하고 POST로 보낸다.

### 3.4 attendance

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S16 출석 체크 | `/attendance/` | `attendance:calendar` | GET | `attendance_calendar` |

**`attendance_calendar`** 🔒
- query: `ym=YYYY-MM` (기본 이번 달)
- context: `year`, `month`, `weeks`(날짜별 `attended`, `is_today`, `is_xmas`), `prev_ym`, `next_ym`, `streak`, `days_to_bonus`(`7 - streak % 7`), `rules`(지급 규칙 표)
- 출석 기록 자체는 화면이 아니라 미들웨어에서 처리한다 (`back- docs/db/database.md` 4.1).

### 3.5 shop

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S17 상점 | `/shop/` | `shop:list` | GET | `item_list` |
| S18 구매 확인 | `/shop/<item_id>/buy/` | `shop:buy` | GET, POST | `item_buy` |
| S19 꾸미기 | `/decorate/` | `shop:decorate` | GET, POST | `decorate` |

모든 화면 🔒

**`item_list`**
- query: `category=all|ornament|decoration` (기본 `all`)
- context: `items`(기본 아이템 제외), 아이템마다 `status`(`ON_SALE` / `OWNED` / `APPLIED`), `category`, `points`

**`item_buy`**
- GET context: `item`, `points`, `after_points`, `shortage`(모자란 포인트, 0이면 구매 가능), `owned`
- POST: 구매 트랜잭션 (`back- docs/db/database.md` 4.2)
  - 성공: `shop:list`로 redirect + "구매했어요" 알림
  - 포인트 부족 / 이미 보유: 같은 화면에 오류 메시지

**`decorate`**
- GET context: `toppers`, `backgrounds`(기본 + 보유), `topper`, `background`(현재 적용)
- 미리보기는 JS로 즉시 바꾼다. 서버에 저장하지 않는다.
- POST form: `DecorateForm(topper, background)` — 보유하지 않은 아이템이면 오류
- 성공: `home`으로 redirect

## 4. 폼 목록

| 폼 | 앱 | 필드 | 검증 |
| --- | --- | --- | --- |
| `SignUpForm` | accounts | username, nickname, password1, password2 | 아이디 고유, 닉네임 2~12자, Django 비밀번호 검증 |
| `MessageForm` | rollingpaper | kind, quote, content, ornament | 인용 ≤150자, 메시지 1~300자, 사용 가능한 오너먼트만 |
| `ReviewForm` | books | rating, content | 별점 1~5, 내용 1~500자 |
| `DecorateForm` | shop | topper, background | 기본 또는 보유한 장식만, slot 일치 |

## 5. JavaScript 사용 범위

서버 렌더링을 기본으로 하고, JS는 아래에만 쓴다.

| 화면 | 동작 |
| --- | --- |
| S08 | 메시지 형식이 `책 추천`이면 인용 입력칸 숨김, 글자 수 표시 |
| S10, 리뷰 삭제 | 삭제 확인 |
| S15 | 별점 선택 UI |
| S19 | 장식 선택 시 미리보기 즉시 반영 |

## 6. 화면 이동 흐름

```
S01 ─┬─► S02 로그인 ─┐
     └─► S03 가입 ───┴─► S04 내 트리 ──► S11 받은 메시지 ──► S14 도서 상세
                                │                    └──► S07 (답장, P2)
S05 친구 찾기 ──► S06 친구 트리 ──► S07 랜덤 도서 ──► S08 작성 ──► S06
                        └──► S09 내 메시지 ──┬─► S08 수정 ──► S09
                                             └─► S10 삭제 ──► S06
S13 책장 ──► S14 도서 상세 ──► S15 리뷰 쓰기 ──► S14
S17 상점 ──► S18 구매 확인 ──► S17
S12 마이 ──┬─► S16 출석 체크
           ├─► S09 / S11
           └─► 로그아웃 ──► S01
S04 ──► S19 꾸미기 ──► S04
```
