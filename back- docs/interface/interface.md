# BookTree 화면·URL 설계

- 작성: @hohy9898-byte (Backend, DB)
- 작성일: 2026-12-04 / 수정: 2026-12-10 (CR-001 반영)
- 참고: `dev_docs/BookTree_SRS.md`, `back- docs/db/database.md`, `back- docs/cr/CR-001.md`

동료가 만든 화면(S01~S19)을 기준으로 URL, 뷰, 템플릿에 넘길 값을 정리했다.

## 1. 기본 방향

- DRF로 API를 따로 만들지 않고 Django 템플릿으로 서버에서 화면을 그린다. 화면 수가 많지 않고 앱/웹 클라이언트가 따로 있는 것도 아니라서 MTV 구조로 충분하다고 봤다.
- 조회는 GET, 뭔가 바뀌는 요청(작성, 수정, 삭제, 구매, 로그아웃, 꾸미기 저장)은 POST + CSRF 토큰으로만 받는다 (NFR-09).
- POST가 성공하면 무조건 redirect 한다(PRG). 새로 고침했을 때 같은 메시지가 두 번 달리면 안 되니까. 검증에 실패하면 같은 화면을 오류와 함께 다시 보여 준다.
- 로그인 체크는 뷰마다 데코레이터를 붙이지 않고 `LoginRequiredMiddleware`로 전체에 건 다음, S01~S03만 `@login_not_required`로 열어 준다 (FR-01). 하나 빼먹어서 뚫리는 것보다 하나 빼먹어서 막히는 게 낫다.
- 권한 검사는 뷰 맨 앞에서 한다. 실패하면 403이나 안내 화면 (NFR-03).
- 사용자가 쓴 글은 템플릿 자동 이스케이프로 출력하고 `|safe`는 안 쓴다.
- 예외는 AI 인용 추천(3.6) 하나다. 메시지를 쓰는 도중에 화면을 바꾸지 않고 결과만 받아야 해서 이것만 JSON으로 주고받는다. 그래도 DRF까지 넣을 정도는 아니라서 일반 뷰에서 `JsonResponse`로 돌려준다.
- URL name은 `앱이름:동작`으로 짓고 템플릿에서는 `{% url %}`만 쓴다. 주소를 바꿔도 템플릿은 안 고쳐도 되게.

## 2. 공통

### 2.1 URL 나누기

- `/` : 프로젝트 (home)
- `/accounts/` : accounts
- `/users/`, `/trees/`, `/messages/` : rollingpaper
- `/books/`, `/reviews/` : books
- `/attendance/` : attendance
- `/shop/`, `/decorate/` : shop

`app_name`은 앱 이름과 같게 했다.

### 2.2 템플릿 구조

```
templates/
  base.html              # 공통 레이아웃, 하단 탭, 알림 메시지 출력
  includes/
    tab_bar.html         # 내 트리 · 친구 찾기 · 책장 · 상점 · 마이
    tree.html            # 트리 + 오너먼트 + 장식 (S04, S06, S19 같이 씀)
    book_card.html       # 도서 카드 (S07, S13, S14 같이 씀)
    message_row.html     # 메시지 목록 한 줄 (S12)
    pagination.html
  accounts/  books/  rollingpaper/  attendance/  shop/
```

트리 그림은 내 트리, 친구 트리, 꾸미기 세 군데에 나와서 하나로 뺐다. 비로그인 화면(S01~S03)은 하단 탭이 없는 `base_guest.html`을 쓰고, 탭의 현재 위치는 `active_tab`으로 표시한다. 처음엔 뷰마다 넘기려고 했는데 빠뜨리기 쉬워서 context processor(`config/context_processors.py`)에서 URL 이름을 보고 한 번에 정하게 바꿨다. 값은 `tree` / `search` / `books` / `shop` / `my` 중 하나이고, 비로그인 화면은 `None`이다.

### 2.3 모든 화면에 넘기는 값

`context_processors.py`에서 넘긴다.

- `user`: 로그인 사용자 (Django 기본)
- `messages`: 한 번만 뜨는 알림 (Django messages)
- `active_tab`: 하단 탭 현재 위치 (2.2). 메시지 상세처럼 보는 사람마다 다른 화면은 뷰에서 덮어쓴다.
- `attendance_notice`: 오늘 처음 출석했을 때만 `{points, streak}`. S04 위쪽 출석 알림에 쓴다 (FR-08).

### 2.4 오류

- 로그인 안 하고 들어오면 로그인 화면으로 보낸다. `?next=`는 유지해서 로그인 후 원래 가려던 곳으로 간다.
- 권한이 없으면 403 (`403.html`)
- 없는 대상이면 404 (`404.html`, `get_object_or_404`)
- AI 추천 API는 화면이 아니라서 위처럼 redirect나 HTML 오류 화면을 보내지 않고 JSON으로 오류를 준다 (3.6).
- 남의 메시지를 열면 403 기본 화면 대신 "메시지는 트리 주인만 읽을 수 있어요" 안내를 보여 준다 (FR-06).

## 3. 화면별

따로 적지 않은 화면은 전부 로그인해야 들어갈 수 있다.

### 3.1 accounts

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S01 시작 / S04 내 트리 | `/` | `home` | GET | `home` |
| S02 로그인 (비로그인) | `/accounts/login/` | `accounts:login` | GET, POST | `LoginView` |
| S03 회원가입 (비로그인) | `/accounts/signup/` | `accounts:signup` | GET, POST | `signup` |
| 로그아웃 | `/accounts/logout/` | `accounts:logout` | POST | `LogoutView` |
| S12 마이페이지 | `/accounts/mypage/` | `accounts:mypage` | GET | `mypage` |

`home`
- S01과 S04를 같은 주소로 했다. 로그인 안 했으면 시작 화면(`accounts/start.html`), 했으면 내 트리(`rollingpaper/my_tree.html`).
- 넘기는 값: `tree_owner`, `ornaments`(받은 메시지 전체, 오래된 순), `received_count`, `topper`, `background`

`signup`
- 폼: `SignUpForm(username, nickname, password1, password2)`
- 가입하면 기본 토퍼를 달아 주고 바로 로그인시킨 뒤 `home`으로. 가입하고 또 로그인하라고 하면 귀찮으니까.

`LoginView`
- 성공하면 `next`가 있으면 거기로, 없으면 `home`. 실패하면 입력칸 아래에 오류.
- 이미 로그인한 사람이 S01~S03에 오면 `home`으로 보낸다.

`LogoutView`
- 로그아웃하면 시작 화면으로. GET으로 로그아웃되면 링크 하나로 남을 로그아웃시킬 수 있어서 POST만 받는다.

`mypage`
- `?tab=received|sent` (기본 received)
- 넘기는 값: `profile`(닉네임, 아이디, 포인트), `received_count`, `sent_count`, `streak`, `tab`, `message_list`(최신순)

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

트리 주소는 id 대신 아이디(username)로 했다. 친구한테 주소를 알려 줄 때 숫자보다 알아보기 쉬워서.

`user_search`
- `?q=` 닉네임이나 아이디 일부
- 넘기는 값: `q`, `results`(나는 빼고, 받은 오너먼트 수 포함)
- q가 비어 있으면 검색창만 보여 준다.
- `?book=<id>`가 있으면 그 책으로 보낼 친구를 고르는 화면이 되고, 친구를 누르면 뽑기 없이 작성 화면(S08)으로 간다. 도서 상세(S14)의 "이 책으로 메시지 보내기"가 이 주소를 쓴다. 넘기는 값에 `book`이 더해진다. 없는 책이면 평소의 친구 찾기로 보여 준다.

`tree_detail`
- 주소의 아이디가 나면 `home`으로 보낸다.
- `?page=` 8개씩
- 넘기는 값: `tree_owner`, `page_obj`, `received_count`, `my_count`(이 트리에 내가 쓴 메시지 수), `topper`, `background`
- 오너먼트마다 `is_mine`(내가 쓴 건지)을 붙여서 템플릿에서 링크를 걸지 말지 정하고, 내 것에는 "나" 표시를 단다.

`draw_book`
- 대상이 나면 403
- `Book.objects.order_by("?").first()`로 한 권. 책이 하나도 없으면 "아직 등록된 책이 없어요" (FR-03)
- 넘기는 값: `tree_owner`, `book`(평균 별점, 리뷰 수, 선물 수 포함)
- "다른 책 뽑기"는 같은 주소를 다시 열면 된다. "이 책으로 쓰기"는 작성 화면 링크.
- 답장(FR-14, P2)일 때는 `?reply_to=<message_id>`를 작성 화면까지 넘긴다.

`message_create`
- 대상이 나면 403.
- 책 id를 URL에 넣었다. 세션에 넣어 두면 탭을 두 개 열었을 때 꼬이고, 랜덤이라 새로 고침하면 책이 바뀌어 버린다. URL에 있으면 새로 고침해도 그대로다.
- 폼: `MessageForm(kind, quote, content, ornament)`
  - 오너먼트는 기본 + 내가 산 것만 고를 수 있다.
  - 책 추천이면 인용 문장은 비워서 저장한다.
- 성공하면 친구 트리로 돌아가고 "오너먼트를 걸었어요" 알림.

`message_detail`
- 같은 주소인데 보는 사람에 따라 화면이 다르다.
  - 쓴 사람: `message_detail_sender.html` (S09, 수정·삭제 버튼)
  - 받은 사람: `message_detail_owner.html` (S11, 책 정보 보기·답장 버튼)
  - 그 외: 안내 화면
- 넘기는 값: `message`(sender, receiver, book 포함)

`message_update`
- 쓴 사람만. 아니면 403.
- `MessageForm`을 그대로 쓴다. 책은 폼에 없어서 못 바꾼다.
- 성공하면 상세로.

`message_delete`
- 쓴 사람만. 아니면 403.
- GET은 확인 화면(S10), POST일 때만 지우고 받은 사람 트리로 보낸다.

### 3.3 books

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S13 책장 | `/books/` | `books:list` | GET | `book_list` |
| S14 도서 상세 | `/books/<id>/` | `books:detail` | GET | `book_detail` |
| S15 리뷰 쓰기 | `/books/<id>/reviews/new/` | `books:review_create` | GET, POST | `review_create` |
| 리뷰 수정 | `/reviews/<id>/edit/` | `books:review_update` | GET, POST | `review_update` |
| 리뷰 삭제 | `/reviews/<id>/delete/` | `books:review_delete` | POST | `review_delete` |

`book_list`
- `?sort=popular|rating|new` (기본 popular), `?q=` 제목이나 저자
- 넘기는 값: `top5`(많이 선물된 5권), `books`, `sort`, `q`

`book_detail`
- 넘기는 값: `book`(평균 별점, 리뷰 수, 선물 수), `my_review`, `reviews`(내 것 빼고 최신순)
- 내 리뷰가 있으면 "리뷰 쓰기" 버튼 대신 맨 위에 내 리뷰를 수정·삭제 버튼과 같이 보여 준다. 한 책에 리뷰는 하나라서.

`review_create`
- 이미 썼으면 수정 화면으로 보낸다.
- 폼: `ReviewForm(rating, content)`
- 성공하면 도서 상세로.

`review_update`, `review_delete`
- 쓴 사람만. 아니면 403.
- 성공하면 도서 상세로.
- 리뷰 삭제는 화면을 따로 안 만들고 JS `confirm()`으로 한 번 묻고 POST로 보낸다.

### 3.4 attendance

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S16 출석 체크 | `/attendance/` | `attendance:calendar` | GET | `attendance_calendar` |

`attendance_calendar`
- `?ym=YYYY-MM` (기본 이번 달)
- 넘기는 값: `year`, `month`, `weeks`(날짜마다 `attended`, `is_today`, `is_xmas`), `prev_ym`, `next_ym`, `streak`, `days_to_bonus`(`7 - streak % 7`), `rules`(지급 규칙)
- 이 화면은 보여 주기만 한다. 출석 기록은 미들웨어에서 한다 (database.md 4.1).

### 3.5 shop

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S17 상점 | `/shop/` | `shop:list` | GET | `item_list` |
| S18 구매 확인 | `/shop/<item_id>/buy/` | `shop:buy` | GET, POST | `item_buy` |
| S19 꾸미기 | `/decorate/` | `shop:decorate` | GET, POST | `decorate` |

`item_list`
- `?category=all|ornament|decoration` (기본 all)
- 넘기는 값: `items`(기본 아이템 제외), 아이템마다 `status`(판매 중 / 보유 / 적용 중), `category`, `points`

`item_buy`
- GET 넘기는 값: `item`, `points`, `after_points`, `shortage`(모자란 포인트, 0이면 살 수 있음), `owned`
- POST: 구매 트랜잭션 (database.md 4.2)
  - 성공하면 상점으로 + "구매했어요" 알림
  - 포인트가 모자라거나 이미 있으면 같은 화면에 오류

`decorate`
- GET 넘기는 값: `toppers`, `backgrounds`(기본 + 보유), `topper`, `background`(지금 적용된 것)
- 미리보기는 JS로 바로 바꾸고 서버에는 저장 안 한다. 저장 버튼을 눌러야 POST.
- POST 폼: `DecorateForm(topper, background)`. 안 가진 아이템이면 오류.
- 성공하면 내 트리로.

### 3.6 AI 인용 추천 (CR-001)

| 화면 | URL | name | 메서드 | 뷰 |
| --- | --- | --- | --- | --- |
| S08 안에서 호출 | `/books/<id>/quotes/` | `books:quotes` | POST | `quote_recommend` |

화면이 아니라 S08에서 JS로 부르는 API다. 추천은 아무것도 저장하지 않으니 GET이어도 될 것 같지만, 부를 때마다 횟수가 깎이고 돈이 드는 요청이라 POST + CSRF로 받는다. 링크나 이미지 태그로 남이 대신 부르게 만들 수 없게.

요청
- 헤더 `X-CSRFToken`에 CSRF 토큰을 넣는다. 본문은 없다.
- 책 id는 URL에 있다. S08 주소에 이미 book_id가 있어서 그걸 그대로 쓴다.

처리 순서
1. 로그인 확인. 안 했으면 401 JSON. `LoginRequiredMiddleware`는 로그인 화면으로 redirect 해서 JS가 HTML을 받게 되니까, 이 뷰만 `@login_not_required`를 붙이고 안에서 직접 확인한다.
2. 책이 없으면 404. `.env`에 LLM 설정이 없으면 502. 여기까지는 횟수를 안 깎는다.
3. 하루 횟수를 1 올린다. 이미 20회면 429 (database.md 4.4).
4. LLM 호출, 10초 timeout. 발췌문이 있으면 그 안에서 고르고, 없으면 책 제목, 저자, 소개(앞 300자)만 보고 새 문장을 쓴다. 새 문장은 저장하지 않는다.
5. 받은 문장을 검증한다. 발췌문에서 골랐으면 원문 대조까지 한다 (database.md 4.5). 새로 쓴 문장은 길이와 중복만 본다.
6. QuoteLog를 남기고 응답한다.

성공 (200)

```json
{
  "quotes": [
    {"text": "발췌문에 있는 문장", "reason": "추천 이유"}
  ],
  "source": "book",
  "remaining": 17
}
```

- `quotes`는 0~3개. 검증을 통과한 게 없으면 빈 목록이다.
- `source`는 `book`(발췌문에서 고른 원문) 또는 `ai`(발췌문이 없어 AI가 새로 쓴 문장).
- `remaining`은 오늘 남은 횟수.

실패

```json
{"error": {"code": "DAILY_LIMIT", "message": "오늘은 추천을 20번 다 썼어요"}, "remaining": 0}
```

| 상태 | code | 언제 |
| --- | --- | --- |
| 401 | `LOGIN_REQUIRED` | 로그인 안 함 |
| 403 | (Django 기본) | CSRF 토큰 없음 |
| 404 | `BOOK_NOT_FOUND` | 없는 책 |
| 405 | (Django 기본) | POST가 아님 |
| 429 | `DAILY_LIMIT` | 오늘 20회 다 씀 |
| 502 | `LLM_ERROR` | LLM 호출 실패, 응답 JSON이 깨짐 |
| 504 | `TIMEOUT` | 10초 넘음 |

- 403과 405는 Django가 먼저 막아서 JSON이 아니다. 프론트에서는 상태 코드만 보고 "잠시 후 다시 시도해 주세요"로 처리하면 된다.
- 어떤 오류든 S08의 메시지 폼은 그대로 쓸 수 있다. 추천은 거들기만 한다.
- `message`는 화면에 그대로 띄워도 되는 문구로 넣는다.

설정 (`.env`)
- `LLM_BASE_URL`, `LLM_API_KEY`: GMS 주소와 키. 주소는 `https://gms.ssafy.io/gmsapi/api.anthropic.com`. GMS는 키를 `x-api-key` 헤더로만 받는다
- `QUOTE_MODEL`: 기본 `claude-haiku-5-5` (llm_choice.md 6장)
- 키는 서버에서만 쓰고 템플릿이나 JS에 절대 넘기지 않는다.

## 4. 폼

- `SignUpForm` (accounts): username, nickname, password1, password2. 아이디 중복 불가, 닉네임 2~12자, 비밀번호는 Django 기본 검증.
- `MessageForm` (rollingpaper): kind, quote, content, ornament. 인용 150자 이하, 메시지 1~300자, 쓸 수 있는 오너먼트만.
- `ReviewForm` (books): rating, content. 별점 1~5, 내용 1~500자.
- `DecorateForm` (shop): topper, background. 기본이거나 가진 장식만, 분류(slot)가 맞아야 함.

## 5. JS 쓰는 곳

기본은 서버 렌더링이고 JS는 꼭 필요한 데만 쓴다.

- S08: 책 추천을 고르면 인용 입력칸 숨기기, 글자 수 표시
- S08: "문장 추천" 버튼으로 `books:quotes`를 `fetch`로 부르고, 후보를 누르면 인용 칸에 채우기. 기다리는 동안 버튼을 막아서 두 번 눌리지 않게 한다 (3.6)
- S10, 리뷰 삭제: 삭제 확인
- S15: 별점 고르는 UI
- S19: 장식 고르면 미리보기 바로 바꾸기

## 6. 화면 이동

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
