# BookTree DB 설계

- 작성: @hohy9898-byte (Backend, DB)
- 작성일: 2026-12-04 / 수정: 2026-12-10 (CR-001 반영)
- 참고: `dev_docs/BookTree_SRS.md` 4장 데이터 요구사항, `back- docs/cr/CR-001.md`
- DB: SQLite

## 1. 기본 방향

SRS 데이터 요구사항을 보면서 테이블을 잡았고, 정하면서 기준으로 삼은 건 이 정도다.

- 모델은 기능별 앱에 나눠 둔다. accounts, books, rollingpaper, attendance, shop (NFR-05)
- User는 처음부터 `AbstractUser`를 상속한 커스텀 모델로 만든다. 나중에 바꾸려면 마이그레이션이 꼬인다고 해서 시작할 때 정했다. `AUTH_USER_MODEL = "accounts.User"`
- Tree 테이블은 만들지 않았다. 회원 한 명당 트리가 딱 하나라서 User가 곧 트리다. 테이블을 따로 두면 가입할 때마다 같이 만들어 줘야 하고 조인만 늘어난다.
- 평균 별점, 리뷰 수, 선물된 횟수는 컬럼으로 저장하지 않고 조회할 때 `annotate`로 계산한다. 저장해 두면 리뷰나 메시지가 바뀔 때마다 같이 고쳐야 하는데 그걸 빠뜨릴까 봐.
- 무결성 규칙(NFR-04)은 폼에서 한 번 막고, DB 제약조건(`UniqueConstraint`, `CheckConstraint`)으로 한 번 더 막는다. 폼을 거치지 않는 경로(admin, shell, 코드 실수)도 있어서.
- 메시지나 리뷰에 쓰인 책은 `on_delete=PROTECT`로 지우지 못하게 했다.

## 2. ERD

```
                   ┌──────────────┐
                   │    Item      │◄──────────────┐
                   └──────────────┘               │ topper / background
                     ▲        ▲                   │
          ornament   │        │ item              │
                     │   ┌──────────┐       ┌──────────────┐
                     │   │ UserItem │──────►│     User     │◄─────┐
                     │   └──────────┘ user  └──────────────┘      │ user
                     │                  ▲ sender  ▲  ▲            │
┌──────────┐   ┌─────┴─────┐ receiver   │         │  │      ┌────────────┐
│   Book   │◄──│  Message  │────────────┘         │  │      │ Attendance │
└──────────┘   └───────────┘                      │  │      └────────────┘
     ▲          (reply_to → Message)              │  │      ┌────────────┐
     │ book    ┌───────────┐   user               │  └──────│  PointLog  │
     └─────────│  Review   │──────────────────────┘         └────────────┘
               └───────────┘
```

CR-001로 추가한 부분은 그림이 복잡해져서 따로 그렸다.

```
┌──────────┐ book  ┌───────────┐
│   Book   │◄──────│  Excerpt  │
└──────────┘       └───────────┘
     ▲ book
┌──────────┐ user  ┌──────────┐ user  ┌────────────┐
│ QuoteLog │──────►│   User   │◄──────│ QuoteUsage │
└──────────┘       └──────────┘       └────────────┘
```

## 3. 모델

### 3.1 accounts

User (`AbstractUser` 상속)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| username | CharField(150) | unique | 아이디 (기본 필드) |
| password | | | 기본 필드 |
| nickname | CharField(12) | 2~12자(폼), 중복 허용 | 트리 제목, 작성자 이름 |
| points | PositiveIntegerField | default 0 | 보유 포인트 |
| topper | FK → Item | PROTECT, null | 지금 달린 토퍼 |
| background | FK → Item | SET_NULL, null | 지금 깔린 배경 |
| date_joined | DateTimeField | | 가입일 (기본 필드) |

- 제약: `CheckConstraint(points >= 0)`
- SRS에는 보유 아이템마다 "적용 여부"를 두는 걸로 되어 있었다. 그런데 그렇게 하면 토퍼 두 개가 동시에 적용되는 걸 따로 막아야 한다. 그래서 User에 `topper`, `background` 칸을 하나씩 두는 걸로 바꿨다. 칸이 하나라서 같은 분류는 하나만 적용된다는 규칙(FR-11)이 저절로 지켜진다.
- 가입할 때 기본 토퍼(`is_default=True, slot=TOPPER`)를 `topper`에 넣어 준다.

### 3.2 books

Book

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| title | CharField(200) | | 제목 |
| author | CharField(100) | | 저자 |
| publisher | CharField(100) | | 출판사 |
| description | TextField | blank | 소개 |
| isbn | CharField(13) | blank, 숫자 13자리, 채워진 값만 unique (`unique_book_isbn`) | ISBN-13. 모르면 비워 둔다 |
| cover | ImageField | blank, null | 직접 올린 표지 (있으면 가장 먼저 보여 준다) |
| cover_url | URLField(500) | blank | 외부 API 표지 주소. 원본은 저장하지 않는다 |
| thumb | ImageField | blank, 화면에서 수정 불가 | 화면에 쓰는 작은 표지 (400x600 안쪽 JPEG) |
| created_at | DateTimeField | auto_now_add | 등록일 (최신순 정렬용) |

책 데이터는 fixture(`books/fixtures/books.json`)나 admin으로 넣는다.
표지는 `thumb` → `cover` → `cover_url` → 기본 표지 순서로 보여 준다 (`Book.cover_src`, `templates/includes/cover.html`).
`thumb`은 원본이 3MB까지 나가서 책장이 느려 추가했다. `fetch_covers`가 표지를 찾을 때 같이 만들고, admin에서 표지를 바꿨으면 `python manage.py make_thumbnails`를 돌린다. 파일 이름에 원본의 해시가 들어 있어서, 원본이 바뀌면 다시 만들 때까지 원본을 보여 준다.
`isbn`과 `cover_url`은 `python manage.py fetch_covers`로 채운다 (국립중앙도서관 ISBN 서지정보 API, 키는 `.env`의 `NL_API_KEY`).
ISBN이 없는 책은 제목으로 찾고, 제목·저자가 맞는 결과만 쓴다. 맞는 결과가 없으면 비워 둔다.

Review

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, `reviews` | 작성자 |
| book | FK → Book | PROTECT, `reviews` | 도서 |
| rating | PositiveSmallIntegerField | 1~5 | 별점 |
| content | TextField | 1~500자(폼) | 내용 |
| created_at | DateTimeField | auto_now_add | 작성일 |
| updated_at | DateTimeField | auto_now | 수정일 |

- 제약: `UniqueConstraint(user, book)`로 한 책에 리뷰 하나, `CheckConstraint`로 별점 1~5
- 정렬은 최신순

Excerpt (발췌문, CR-001)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| book | FK → Book | CASCADE, `excerpts` | 도서 |
| order | PositiveSmallIntegerField | | 책 안에서 순서 |
| content | CharField(600) | | 발췌문 |

- 제약: `UniqueConstraint(book, order)`. 같은 파일을 다시 불러와도 order 기준으로 덮어쓰게 하려고.
- 도서당 3~5개는 DB 제약으로 걸지 않고 불러오는 명령에서 경고만 띄운다. 준비하는 도중에는 개수가 모자랄 수 있어서.
- 발췌문은 메시지나 리뷰와 달리 다른 데서 참조하지 않아서 책이 지워지면 같이 지워져도 된다.

QuoteUsage (AI 추천 하루 사용 횟수, CR-001)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, `quote_usages` | 회원 |
| date | DateField | | 날짜 (한국 시간) |
| count | PositiveSmallIntegerField | default 0 | 그날 쓴 횟수 |

- 제약: `UniqueConstraint(user, date)`, `CheckConstraint(count <= 20)`
- QuoteLog 행 수를 세서 20회를 막으면, 동시에 두 요청이 왔을 때 둘 다 19를 읽고 둘 다 통과할 수 있다. SQLite는 `select_for_update`도 안 먹는다. 그래서 횟수만 들고 있는 테이블을 따로 두고 조건부 UPDATE로 올린다(4.4).

QuoteLog (AI 추천 기록, CR-001)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, `quote_logs` | 요청한 회원 |
| book | FK → Book | CASCADE, `quote_logs` | 도서 |
| status | CharField(12) | `OK` / `TIMEOUT` / `LLM_ERROR` / `BAD_RESPONSE` | 결과 |
| result_count | PositiveSmallIntegerField | default 0 | 검증을 통과한 문장 수 |
| model | CharField(50) | | 사용한 모델 이름 |
| elapsed_ms | PositiveIntegerField | null | 걸린 시간 |
| created_at | DateTimeField | auto_now_add | |

- 이슈의 "회원별 AI 추천 기록"을 이걸로 했다. 문제가 생겼을 때 어떤 모델이 얼마나 걸렸는지 보려고 model과 elapsed_ms를 넣었다.
- 추천 문장 내용은 저장하지 않는다. 발췌문 원문이 기록에 쌓이는 걸 피하려고.

### 3.3 rollingpaper

Message

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| sender | FK → User | CASCADE, `sent_messages` | 쓴 사람 |
| receiver | FK → User | CASCADE, `received_messages` | 받는 사람 (트리 주인) |
| book | FK → Book | PROTECT, `messages` | 뽑은 책 (수정 불가) |
| kind | CharField(10) | `QUOTE` / `RECOMMEND` | 문장 인용 / 책 추천 |
| quote | CharField(150) | blank | 인용 문장. 추천이면 빈 값 |
| content | TextField | 1~300자(폼) | 메시지 |
| ornament | FK → Item | PROTECT | 오너먼트 모양 |
| reply_to | FK → self | SET_NULL, null | 답장 대상 (FR-14, P2) |
| created_at | DateTimeField | auto_now_add | 작성일 |
| updated_at | DateTimeField | auto_now | 수정일 |

- 제약: `CheckConstraint(~Q(sender=F("receiver")))`. 자기 트리에 다는 건 DB에서도 막는다.
- 삭제는 그냥 지운다(hard delete). 선물된 횟수는 남아 있는 메시지만 센다.
- 트리에서는 오래된 순으로 8개씩, 마이페이지 목록은 최신순.
- 오너먼트는 기본 오너먼트이거나 쓴 사람이 산 것이어야 한다. 이건 폼에서 검사한다.

### 3.4 shop

Item

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| name | CharField(50) | | 이름 |
| kind | CharField(12) | `ORNAMENT` / `DECORATION` | 종류 |
| slot | CharField(12) | `TOPPER` / `BACKGROUND`, null | 장식 세부 분류 |
| price | PositiveIntegerField | | 가격 (P) |
| image | ImageField | | 미리보기 이미지 |
| is_default | BooleanField | default False | 기본 지급 여부 |

- 제약
  - 기본 아이템이 아니면 가격은 20~60P
  - 오너먼트면 slot이 비어 있고, 장식이면 slot이 꼭 있어야 한다
- 기본 오너먼트 5종(방울, 별, 책, 선물, 양말)과 기본 토퍼도 Item 행으로 넣었다(`is_default=True`, `shop/fixtures/items.json`). 기본 오너먼트만 코드 상수로 두면 Message.ornament가 "상수 또는 Item"이 돼서 복잡해진다. 전부 Item으로 넣으니까 FK 하나로 끝난다.
- 상점 목록에서는 기본 아이템을 뺀다.

UserItem (보유 아이템)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, `owned_items` | 회원 |
| item | FK → Item | PROTECT | 아이템 |
| created_at | DateTimeField | auto_now_add | 구매일 |

- 제약: `UniqueConstraint(user, item)`. 같은 걸 두 번 못 산다.
- 기본 아이템은 UserItem 행 없이 모두가 가진 걸로 본다. 회원마다 5~6줄씩 넣을 필요가 없어서.

### 3.5 attendance

Attendance

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, `attendances` | 회원 |
| date | DateField | | 출석일 (한국 시간) |
| streak | PositiveIntegerField | | 이 날 기준 연속 출석 일수 |
| created_at | DateTimeField | auto_now_add | |

- 제약: `UniqueConstraint(user, date)`. 하루에 한 번만.
- `streak`는 어제 기록이 있으면 어제 값 + 1, 없으면 1.
- 지금 연속 출석 일수는 오늘이나 어제 기록의 `streak`를 쓰고, 둘 다 없으면 0. 매번 날짜를 거슬러 세지 않으려고 streak를 저장해 뒀다.

PointLog (포인트 내역)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, `point_logs` | 회원 |
| amount | IntegerField | 0 아님 | 지급은 +, 사용은 − |
| reason | CharField(10) | `DAILY`(+3) / `STREAK7`(+10) / `XMAS`(+25) / `PURCHASE` | 사유 |
| date | DateField | | 발생일 (한국 시간) |
| item | FK → Item | SET_NULL, null | 구매한 아이템 |
| created_at | DateTimeField | auto_now_add | |

- 제약: 구매가 아닌 지급은 같은 사유로 하루에 한 번만. `UniqueConstraint(user, reason, date, condition=~Q(reason="PURCHASE"))`. 구매는 하루에 여러 번 할 수 있어서 조건부로 걸었다.

## 4. 무결성 처리

### 4.1 출석과 포인트

출석은 미들웨어에서 로그인한 요청마다 오늘 출석했는지 확인하는 방식으로 하려고 한다. 로그인할 때(`user_logged_in` 시그널)만 처리하면, 로그인 상태를 유지한 채 다음 날 들어오는 경우 로그인을 다시 안 하니까 출석이 안 찍힌다.

매 요청마다 DB를 보면 낭비라서 세션에 마지막으로 확인한 날짜를 넣어 두고 하루 한 번만 조회한다.

처리는 `transaction.atomic()` 안에서 한다.

1. Attendance를 만든다. `IntegrityError`가 나면 이미 출석한 거라 끝낸다.
2. PointLog에 DAILY +3을 넣고, `streak % 7 == 0`이면 STREAK7 +10, 12월 25일이면 XMAS +25도 넣는다.
3. User.points에 합계를 `F()`로 더한다.

처음 출석했을 때 받은 포인트와 연속 일수는 세션에 넣어 두고, 내 트리(S04)를 그릴 때 꺼내서 한 번만 보여 준다(`attendance_notice`).

### 4.2 아이템 구매

포인트 확인과 차감을 따로 하면 동시에 두 번 눌렀을 때 둘 다 통과할 수 있다. 그래서 "포인트가 가격 이상일 때만 깎기"를 UPDATE 한 번으로 처리했다.

```python
with transaction.atomic():
    updated = User.objects.filter(pk=user.pk, points__gte=item.price) \
                          .update(points=F("points") - item.price)
    if not updated:
        raise NotEnoughPoints
    UserItem.objects.create(user=user, item=item)   # 이미 있으면 IntegrityError → 롤백
    PointLog.objects.create(user=user, amount=-item.price, reason="PURCHASE",
                            date=today, item=item)
```

### 4.3 권한 (NFR-03)

- 메시지 내용 읽기: 쓴 사람, 받은 사람
- 메시지 수정, 삭제: 쓴 사람
- 리뷰 수정, 삭제: 쓴 사람
- 메시지 쓰기: 트리 주인이 아닌 사람
- AI 추천 요청: 로그인한 회원 누구나 (하루 20회)

### 4.4 AI 추천 횟수 (CR-001)

LLM을 부르기 직전에 횟수를 먼저 올린다. 구매 때처럼 "20 미만일 때만 1 올리기"를 UPDATE 한 번으로 해서 동시에 와도 20을 못 넘는다.

```python
today = timezone.localdate()
QuoteUsage.objects.get_or_create(user=user, date=today)
updated = QuoteUsage.objects.filter(user=user, date=today, count__lt=20) \
                            .update(count=F("count") + 1)
if not updated:
    return 한도 초과 응답
# 여기서 LLM 호출
```

- 날짜가 바뀌면 새 행이 생기니까 자정에 따로 초기화할 필요가 없다.
- 발췌문이 없는 책도 AI가 새 문장을 쓰므로 똑같이 1 올린다 (CR-001.md 가정 3).
- LLM이 실패해도 횟수는 돌려주지 않는다 (CR-001.md 가정 2).

### 4.5 추천 문장 검증 (CR-001)

LLM이 돌려준 문장은 그대로 믿지 않고 서버에서 거른다.

1. 공백과 줄바꿈을 하나로 맞추고 따옴표 모양(`" “ ”`, `' ‘ ’ \``)을 통일한 뒤, 그 책 발췌문 중 하나에 그대로 들어 있는지 본다. 원문에 없는 따옴표로 문장 전체를 감싼 경우는 바깥 따옴표를 벗겨 한 번 더 본다. 없으면 버린다.
   - 남긴 문장은 모델이 쓴 표기가 아니라 원문 표기대로 돌려준다 (12-22, llm_choice.md 7장).
2. 150자가 넘으면 버린다. 인용 문장 칸이 150자라서.
3. 같은 문장이 두 번 나오면 하나만 남긴다.
4. 최대 3개까지만 남긴다.

다 걸러져서 0개가 되면 상태는 `OK`, 문장은 빈 목록으로 보낸다.

## 5. 자주 쓰는 조회

```python
# 책장 / 도서 상세: 평균 별점, 리뷰 수, 선물된 횟수
Book.objects.annotate(
    avg_rating=Avg("reviews__rating"),
    review_count=Count("reviews", distinct=True),
    gift_count=Count("messages", distinct=True),
)

# 많이 고른 책 상위 5권 (같으면 제목순)
.order_by("-gift_count", "title")[:5]

# 별점 높은 순 (리뷰 없는 책은 맨 뒤)
.order_by(F("avg_rating").desc(nulls_last=True), "title")

# 친구 찾기: 받은 오너먼트 수
User.objects.exclude(pk=me.pk) \
    .filter(Q(nickname__icontains=q) | Q(username__icontains=q)) \
    .annotate(received_count=Count("received_messages"))

# 메시지 쓸 때 고를 수 있는 오너먼트
Item.objects.filter(kind="ORNAMENT") \
    .filter(Q(is_default=True) | Q(useritem__user=me)).distinct()
```

리뷰와 메시지를 한 번에 조인하면 개수가 곱해져서 `distinct=True`를 붙였다.

## 6. 초기 데이터 (NFR-06)

- `books/fixtures/books.json`: 도서 목록
- `shop/fixtures/items.json`: 기본 오너먼트 5종, 기본 토퍼, 판매 아이템

```
python manage.py loaddata items books
```

items를 먼저 넣어 둬야 가입할 때 기본 토퍼를 달아 줄 수 있다.

### 발췌문 (CR-001)

발췌문은 저작권 때문에 fixture로 저장소에 올리지 않는다. 각자 받은 파일을 `data/excerpts.json`에 두고 명령으로 불러온다. `data/excerpts.json`은 `.gitignore`에 넣는다.

```
python manage.py load_excerpts data/excerpts.json
```

파일 형식은 책 제목과 저자로 도서를 찾게 했다. pk로 하면 fixture pk를 외워야 해서 준비하는 사람이 불편하다.

```json
[
  {
    "title": "크리스마스 캐럴",
    "author": "찰스 디킨스",
    "excerpts": ["발췌문 1", "발췌문 2", "발췌문 3"]
  }
]
```

- 저장소에는 형식만 보여 주는 `data/excerpts.example.json`을 둔다. 내용은 직접 지어낸 짧은 문장으로 채운다.
- 없는 책과 600자 넘는 발췌문은 저장하지 않고 경고를 출력한다. 3개 미만이나 5개 초과는 저장은 하되 경고만 띄운다.
