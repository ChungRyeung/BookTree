# 프론트 연동 전달 사항

- 작성: @hohy9898-byte
- 작성일: 2026-12-10
- 기준: `p0-ai` 브랜치 (main 머지 예정)
- 같이 볼 문서: `back- docs/interface/interface.md`, `back- docs/progress.md`

화면 작업 들어가기 전에 알아야 할 걸 한곳에 모았다. 자세한 설계는 interface.md에 있고, 여기는 바로 작업할 때 필요한 것만 적었다.

## 1. 역할 나누기

백엔드(나)
- 뷰, URL, 폼, 템플릿에 넘기는 변수
- 권한 검사, DB, 테스트
- AI 추천 API (`POST /books/<id>/quotes/`)

프론트
- `templates/`, `static/` 아래 모든 파일
- 화면 디자인, CSS, JS (AI 추천 버튼 UI 포함)

지금 있는 템플릿은 기능이 도는지 보려고 내가 만든 초안이다. CSS 없이 최소한의 HTML만 있으니까 마음대로 고치거나 새로 짜도 된다. `static/css/base.css`는 빈 파일이다.

충돌 안 나게 이렇게 하려고 한다.
- 내가 템플릿을 고쳐야 할 일이 생기면 먼저 말하고, 필요한 변수나 폼 필드만 알려 준다.
- 변수 이름이나 URL을 바꿔야 하면 나한테 말해 주면 뷰 쪽을 맞춘다.
- 템플릿에서 URL은 `{% url 'name' %}`으로 쓴다. 주소를 직접 적으면 나중에 바뀔 때 깨진다.

## 2. 화면별 템플릿과 넘기는 값

모든 화면에서 쓸 수 있는 값
- `user`: 로그인한 회원 (`user.nickname`, `user.points`)
- `messages`: 한 번 뜨는 알림. "오너먼트를 걸었어요" 같은 문구가 여기로 온다. 지금은 `base.html`에서 출력한다.
- `attendance_notice`: 오늘 처음 출석했을 때만 내 트리(S04)에서 `{points, streak, rewards}`. 한 번 보여 주면 사라진다. 지금 `my_tree.html` 맨 위에 한 줄로 띄운다.
- `active_tab`: 하단 탭 현재 위치. `tree` / `search` / `books` / `shop` / `my` 중 하나, 비로그인 화면은 없음. 지금 `base.html`은 현재 탭 링크에 `aria-current="page"`를 붙여 두었다.

| 화면 | 템플릿 | 넘기는 값 |
| --- | --- | --- |
| S01 시작 | `accounts/start.html` | 없음 |
| S02 로그인 | `registration/login.html` | `form` (username, password) |
| S03 회원가입 | `accounts/signup.html` | `form` (username, nickname, password1, password2) |
| S04 내 트리 | `rollingpaper/my_tree.html` | `tree_owner`, `page_obj`, `received_count`, `topper`, `background` |
| S05 친구 찾기 | `rollingpaper/user_search.html` | `q`, `results` (회원마다 `received_count`), `book` (`?book=`으로 책을 정해서 들어왔을 때만) |
| S06 친구 트리 | `rollingpaper/tree_detail.html` | S04와 같음 + `my_count` (내가 쓴 메시지 수) |
| S07 책 뽑기 | `rollingpaper/draw_book.html` | `tree_owner`, `book` (`avg_rating`, `review_count`, `gift_count`). 책이 없으면 `book`이 None |
| S08 메시지 쓰기·수정 | `rollingpaper/message_form.html` | `form` (kind, quote, content, ornament), `tree_owner`, `book`, 수정일 때 `is_edit` |
| S09 내가 쓴 메시지 | `rollingpaper/message_detail_sender.html` | `message` |
| S10 삭제 확인 | `rollingpaper/message_delete.html` | `message` |
| S11 받은 메시지 | `rollingpaper/message_detail_owner.html` | `message` |
| 남의 메시지 | `rollingpaper/message_forbidden.html` | 없음 (403) |
| S12 마이페이지 | `accounts/mypage.html` | `profile`, `received_count`, `sent_count`, `streak`, `tab` (received/sent), `message_list` |
| S13 책장 | `books/book_list.html` | `top5`, `books`, `sort` (popular/rating/new), `q` |
| S14 도서 상세 | `books/book_detail.html` | `book`, `my_review`, `reviews`. 내 리뷰가 없으면 "리뷰 쓰기" 링크, 있으면 수정 링크와 삭제 POST 폼(`confirm()`) |
| S15 리뷰 쓰기·수정 | `books/review_form.html` | `form` (rating 라디오 1~5, content), `book`, 수정일 때 `is_edit` |
| S16 출석 체크 | `attendance/calendar.html` | `year`, `month`, `weeks` (주마다 7일, 날마다 `date`, `in_month`, `attended`, `is_today`, `is_xmas`), `prev_ym`, `next_ym`, `streak`, `days_to_bonus`, `rules` (`label`, `points`). 달력은 일요일부터 |
| S17 상점 | `shop/item_list.html` | `items` (기본 아이템 빼고, 아이템마다 `status` = `ON_SALE`/`OWNED`/`APPLIED`), `category` (all/ornament/decoration), `points` |
| S18 구매 확인 | `shop/item_buy.html` | `item`, `points`, `after_points`, `shortage` (0이면 살 수 있음), `owned`, 실패하면 `error` |
| S19 꾸미기 | `shop/decorate.html` | `form` (topper 라디오, background 라디오와 "배경 없음"), `toppers`, `backgrounds` (기본 + 산 것), `topper`, `background`, `tree_owner`. 미리보기는 JS로, 저장만 POST |
| 오류 | `403.html`, `404.html` | 없음 (DEBUG=False일 때만 보임) |

공용 조각
- `includes/tree.html`: 트리 그림. S04, S06에서 같이 쓴다. `tree_owner`, `ornaments`, `topper`, `background`를 받는다.
- `includes/pagination.html`: 이전/다음. `page_obj`를 받는다.
- `includes/book_card.html`: 도서 카드.

트리 화면에서 알아 둘 것
- 오너먼트는 한 화면에 8개, 오래된 것부터다. `page_obj`를 돌리면 메시지가 나오고, `메시지.ornament.name`이 오너먼트 이름이다.
- 오너먼트를 눌러 상세로 갈 수 있는 건 트리 주인이면 전부, 친구 트리에서는 내가 단 것만이다. 친구 트리에서는 메시지마다 `is_mine`이 붙어 있다. 링크를 숨겨도 주소로 들어오는 건 서버에서 막고 있다.

폼 출력
- 지금은 `{{ form.as_p }}`로 한 번에 찍고 있다. 디자인할 때는 `{{ form.nickname }}`, `{{ form.nickname.errors }}`처럼 필드별로 꺼내 쓰면 된다.
- S08의 `ornament`, `kind`는 라디오 버튼이다. 고를 수 있는 오너먼트는 서버에서 이미 걸러서 준다(기본 5종 + 산 것).

## 3. 꼭 지켜야 하는 것

- 상태를 바꾸는 요청은 POST + `{% csrf_token %}`이다. 메시지 작성·수정·삭제, 로그아웃, 앞으로 생길 구매, 꾸미기, AI 추천 전부. 로그아웃은 링크가 아니라 POST 폼 버튼으로 해야 한다.
- 사용자가 쓴 글(메시지, 닉네임 등)에 `|safe`를 붙이지 않는다.
- 줄바꿈을 살리려면 `{{ message.content|linebreaksbr }}`처럼 쓴다. 지금 상세 화면이 그렇게 되어 있다.

## 4. AI 인용 추천 (FE-14)

GMS 연동까지 끝나서 실제 추천이 온다. 응답은 보통 3~5초 걸린다. 로컬에서 쓰려면 `.env`에 GMS 키를 넣어야 하고(README 참고), 키가 없으면 502 `LLM_ERROR`가 온다. 형식은 interface.md 3.6이다.

- S08에서 `fetch`로 `POST /books/<book_id>/quotes/`를 부른다. URL은 `{% url 'books:quotes' book.pk %}`.
- 헤더 `X-CSRFToken`에 CSRF 토큰을 넣는다. 본문은 없다.
- 성공: `{"quotes": [{"text": "...", "reason": "..."}], "source": "book", "remaining": 17}`. quotes는 0~3개. `source`가 `ai`면 책 속 원문이 아니라 AI가 새로 쓴 문장이니 화면에 그렇게 알려 준다.
- 실패: `{"error": {"code": "...", "message": "..."}}`. `message`는 화면에 그대로 띄워도 되는 문구다.
- 코드: `DAILY_LIMIT`(429), `LLM_ERROR`(502), `TIMEOUT`(504), `LOGIN_REQUIRED`(401). 403, 405는 JSON이 아니라 Django 기본 응답이니 상태 코드만 보면 된다.
- 응답이 최대 10초 걸릴 수 있다. 기다리는 동안 버튼을 막아서 두 번 눌리지 않게 해 줘.
- 어떤 오류가 나도 메시지 폼은 그대로 쓸 수 있어야 한다.

## 5. 로컬에서 확인하는 방법

README의 "로컬 실행" 순서대로 하면 된다. 화면 확인용 데이터는 이걸로 넣는다.

```
python manage.py seed_demo
```

- `demo_santa`, `demo_rudolph`, `demo_snowman`, `demo_elf`, `demo_ginger` 다섯 명이 생긴다. 비밀번호는 `rollingpaper/management/commands/seed_demo.py`의 `DEMO_PASSWORD`.
- demo_santa로 로그인하면 받은 오너먼트가 10개라 트리 2페이지까지 볼 수 있다.
- demo_rudolph는 상점 오너먼트(눈사람)를 산 상태라 S08에서 오너먼트가 6개 나온다.
- demo_elf는 1개만 받아서 거의 빈 트리를 볼 수 있다.

## 6. 답장 오너먼트 (P2)

받은 메시지(S11)의 "답장 오너먼트 달기"는 `/trees/<보낸 사람>/draw/?reply_to=<메시지 id>`로 간다. 거기서부터는 책 뽑기, 메시지 쓰기 흐름 그대로인데 `?reply_to=`를 계속 달고 다닌다.

- S07, S08에 `reply_to`(답장하는 메시지, 아니면 None)가 넘어간다. "답장하는 중" 표시에 쓰면 된다.
- S08 폼 안에 `reply_to` hidden 칸이 있다. 템플릿을 새로 짜도 이 칸은 남겨 줘.
- S11에는 `my_replies`가 넘어간다. 이미 답장했으면 버튼 문구를 바꾸는 데 쓴다.
- 트리에서 답장 오너먼트는 `<li>`에 `ornament--reply` 클래스가 붙는다. 모양을 다르게 하고 싶으면 이걸 쓰면 된다.

AI 추천 API도 GMS 연동이 끝나서 실제 추천이 온다. 로컬에서 쓰려면 `.env`에 GMS 키를 넣어야 하고, 없으면 502가 온다.
