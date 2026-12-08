# BookTree 데이터베이스 설계

| 항목 | 내용 |
| --- | --- |
| 문서 | `back- docs/db/database.md` |
| 버전 | v0.1.0 |
| 작성일 | 2026-12-04 |
| 수정일 | 2026-12-07 |
| 작성자 | @hohy9898-byte (Backend · DB) |
| 기준 문서 | `dev_docs/BookTree_SRS.md` v0.1.0 (4. 데이터 요구사항) |
| DB | SQLite |

---

## 1. 설계 원칙

- 기능별 Django App에 모델을 나눈다: `accounts`, `books`, `rollingpaper`, `attendance`, `shop` (NFR-05).
- 사용자 모델은 프로젝트 시작 시점에 커스텀 User(`AbstractUser`)로 만든다. `AUTH_USER_MODEL = "accounts.User"`
- 회원 1명 = 트리 1개이므로 **Tree 테이블은 두지 않는다.** User가 트리 역할을 한다.
- 집계 값(평균 별점, 리뷰 수, 선물된 횟수)은 컬럼으로 저장하지 않고 `annotate(Avg, Count)`로 계산한다.
- 무결성 규칙(NFR-04)은 폼 검증과 함께 **DB 제약(`UniqueConstraint`, `CheckConstraint`)으로 한 번 더 막는다.**
- 메시지·리뷰에 쓰인 도서는 `on_delete=PROTECT`로 삭제를 막는다.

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

## 3. 모델 상세

### 3.1 accounts

#### User (`AbstractUser` 상속)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| username | CharField(150) | unique | 아이디 (AbstractUser 기본) |
| password | | | Django 기본 |
| nickname | CharField(12) | 2~12자 (폼 검증), 중복 허용 | 트리 제목·작성자 이름 |
| points | PositiveIntegerField | default 0 | 보유 포인트 |
| topper | FK → Item | PROTECT, null 허용 | 적용 중인 토퍼 |
| background | FK → Item | SET_NULL, null 허용 | 적용 중인 배경 |
| date_joined | DateTimeField | | 가입일 (AbstractUser 기본) |

- 제약: `CheckConstraint(points >= 0)`
- SRS의 "보유 아이템.적용 여부" 대신 **적용 중인 장식을 User의 `topper`, `background` 칸으로 들고 있는다.** 칸이 하나씩이므로 "같은 세부 분류는 하나만 적용"(FR-11)이 구조로 보장된다.
- 가입 시 처리: 기본 토퍼(`Item.is_default=True, slot=TOPPER`)를 `topper`에 넣는다.

### 3.2 books

#### Book

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| title | CharField(200) | | 제목 |
| author | CharField(100) | | 저자 |
| publisher | CharField(100) | | 출판사 |
| description | TextField | blank | 소개 |
| cover | ImageField | blank, null | 표지. 없으면 템플릿에서 기본 표지 |
| created_at | DateTimeField | auto_now_add | 등록일 (최신 등록순 정렬) |

- 데이터는 fixture(`books/fixtures/books.json`) 또는 admin으로 입력한다.

#### Review

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, related_name=`reviews` | 작성자 |
| book | FK → Book | PROTECT, related_name=`reviews` | 도서 |
| rating | PositiveSmallIntegerField | 1~5 | 별점 |
| content | TextField | 1~500자 (폼 검증) | 내용 |
| created_at | DateTimeField | auto_now_add | 작성일 |
| updated_at | DateTimeField | auto_now | 수정일 |

- 제약: `UniqueConstraint(user, book)`, `CheckConstraint(rating BETWEEN 1 AND 5)`
- 정렬: `-created_at`

### 3.3 rollingpaper

#### Message

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| sender | FK → User | CASCADE, related_name=`sent_messages` | 작성자 |
| receiver | FK → User | CASCADE, related_name=`received_messages` | 받는 사람 (트리 주인) |
| book | FK → Book | PROTECT, related_name=`messages` | 뽑은 도서 (수정 불가) |
| kind | CharField(10) | choices: `QUOTE`(문장 인용), `RECOMMEND`(책 추천) | 메시지 형식 |
| quote | CharField(150) | blank | 인용 문장. `RECOMMEND`면 빈 값으로 저장 |
| content | TextField | 1~300자 (폼 검증) | 메시지 |
| ornament | FK → Item | PROTECT | 오너먼트 모양 |
| reply_to | FK → self | SET_NULL, null 허용 | 답장 대상 (FR-14, P2) |
| created_at | DateTimeField | auto_now_add | 작성일 |
| updated_at | DateTimeField | auto_now | 수정일 |

- 제약: `CheckConstraint(~Q(sender=F("receiver")))` — 본인 트리에 달기 금지
- 삭제는 실제 삭제(hard delete). 선물된 횟수는 남아 있는 메시지만 센다.
- 트리 화면 정렬: `created_at` 오름차순, 8개씩 페이지. 마이페이지 목록: `-created_at`
- 오너먼트 검증(폼): `ornament.is_default` 이거나 작성자가 `UserItem`으로 가진 오너먼트여야 한다.

### 3.4 shop

#### Item

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| name | CharField(50) | | 이름 |
| kind | CharField(12) | choices: `ORNAMENT`, `DECORATION` | 종류 |
| slot | CharField(12) | choices: `TOPPER`, `BACKGROUND`, null 허용 | 트리 장식 세부 분류 |
| price | PositiveIntegerField | | 가격 (P) |
| image | ImageField | | 미리보기 이미지 |
| is_default | BooleanField | default False | 기본 지급 아이템 여부 |

- 제약
  - `CheckConstraint(Q(is_default=True) | Q(price__gte=20, price__lte=60))`
  - `CheckConstraint(Q(kind="ORNAMENT", slot__isnull=True) | Q(kind="DECORATION", slot__isnull=False))`
- **기본 오너먼트 5종(방울, 별, 책, 선물, 양말)과 기본 토퍼도 Item 행으로 넣는다** (`is_default=True`, fixture `shop/fixtures/items.json`). 그래서 `Message.ornament`는 항상 Item FK 하나로 통일된다.
- 기본 아이템은 상점 목록에서 제외한다.

#### UserItem (보유 아이템)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, related_name=`owned_items` | 회원 |
| item | FK → Item | PROTECT | 아이템 |
| created_at | DateTimeField | auto_now_add | 구매일 |

- 제약: `UniqueConstraint(user, item)` — 중복 구매 금지
- 기본 아이템은 UserItem 행 없이 모두가 가진 것으로 본다.

### 3.5 attendance

#### Attendance

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, related_name=`attendances` | 회원 |
| date | DateField | | 출석일 (Asia/Seoul 기준) |
| streak | PositiveIntegerField | | 이 날 기준 연속 출석 일수 |
| created_at | DateTimeField | auto_now_add | |

- 제약: `UniqueConstraint(user, date)` — 같은 날 중복 출석 금지
- `streak` = 어제 기록이 있으면 어제 `streak + 1`, 없으면 1
- 현재 연속 출석 일수: 오늘 또는 어제 기록의 `streak`, 둘 다 없으면 0

#### PointLog (포인트 내역)

| 필드 | 타입 | 제약 / 기본값 | 설명 |
| --- | --- | --- | --- |
| user | FK → User | CASCADE, related_name=`point_logs` | 회원 |
| amount | IntegerField | 0 아님 | 변동 포인트 (지급 +, 사용 −) |
| reason | CharField(10) | choices: `DAILY`(+3), `STREAK7`(+10), `XMAS`(+25), `PURCHASE` | 사유 |
| date | DateField | | 발생일 (Asia/Seoul) |
| item | FK → Item | SET_NULL, null 허용 | 구매한 아이템 (`PURCHASE`일 때) |
| created_at | DateTimeField | auto_now_add | 일시 |

- 제약: `UniqueConstraint(user, reason, date, condition=~Q(reason="PURCHASE"))` — 같은 조건 같은 날 중복 지급 금지

## 4. 무결성 처리

### 4.1 출석과 포인트 지급

- 미들웨어에서 로그인 요청마다 오늘(Asia/Seoul) 출석 여부를 확인한다. `user_logged_in` 시그널만 쓰면 세션이 유지된 채 다음 날 접속하는 경우를 놓친다.
- 세션에 마지막 확인 날짜를 저장해 하루 한 번만 DB를 조회한다.
- 처리는 `transaction.atomic()` 안에서 한다.
  1. `Attendance` 생성 (`IntegrityError`면 이미 출석 → 종료)
  2. `PointLog(DAILY, +3)`, `streak % 7 == 0`이면 `STREAK7 +10`, 12월 25일이면 `XMAS +25`
  3. `User.points`에 합계를 `F()`로 더한다.

### 4.2 아이템 구매

```python
with transaction.atomic():
    updated = User.objects.filter(pk=user.pk, points__gte=item.price) \
                          .update(points=F("points") - item.price)
    if not updated:
        raise NotEnoughPoints
    UserItem.objects.create(user=user, item=item)   # 이미 보유 → IntegrityError → 롤백
    PointLog.objects.create(user=user, amount=-item.price, reason="PURCHASE",
                            date=today, item=item)
```

### 4.3 권한 (NFR-03)

| 대상 | 허용 |
| --- | --- |
| 메시지 내용 열람 | `sender` 또는 `receiver` |
| 메시지 수정·삭제 | `sender` |
| 리뷰 수정·삭제 | `user` |
| 메시지 작성 | `request.user != receiver` |

## 5. 주요 조회

```python
# 책장 / 도서 상세: 평균 별점, 리뷰 수, 선물된 횟수
Book.objects.annotate(
    avg_rating=Avg("reviews__rating"),
    review_count=Count("reviews", distinct=True),
    gift_count=Count("messages", distinct=True),
)

# 많이 고른 책 상위 5권 (동률이면 제목 가나다순)
.order_by("-gift_count", "title")[:5]

# 별점 높은 순 (리뷰 없는 책은 맨 뒤)
.order_by(F("avg_rating").desc(nulls_last=True), "title")

# 친구 찾기: 받은 오너먼트 수
User.objects.exclude(pk=me.pk) \
    .filter(Q(nickname__icontains=q) | Q(username__icontains=q)) \
    .annotate(received_count=Count("received_messages"))

# 메시지 작성 시 오너먼트 선택 목록
Item.objects.filter(kind="ORNAMENT") \
    .filter(Q(is_default=True) | Q(useritem__user=me)).distinct()
```

## 6. 초기 데이터 (NFR-06)

| 파일 | 내용 |
| --- | --- |
| `books/fixtures/books.json` | 도서 목록 |
| `shop/fixtures/items.json` | 기본 오너먼트 5종, 기본 토퍼, 판매 아이템 |

```
python manage.py loaddata items books
```

`items`를 먼저 넣어야 회원가입 시 기본 토퍼를 지정할 수 있다.
