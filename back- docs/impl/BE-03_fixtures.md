# BE-03 초기 데이터 (fixture)

| 항목 | 내용 |
| --- | --- |
| 브랜치 | `feature/BE-03-fixtures` |
| 작성일 | 2026-12-09 |
| 작성자 | @hohy9898-byte |
| 설계 근거 | `back- docs/db/database.md` 3.4 Item, 6. 초기 데이터 / SRS NFR-06 |

## 1. 무엇을 만들었나

| 파일 | 내용 |
| --- | --- |
| `shop/fixtures/items.json` | 기본 오너먼트 5종, 기본 토퍼 1개, 판매 아이템 8개 (총 14개) |
| `books/fixtures/books.json` | 도서 24권 |

```
python manage.py loaddata items books
```

## 2. 왜 이렇게 만들었나

### 2.1 기본 아이템도 Item 행으로 넣는다 (database.md 3.4)

- 메시지에는 오너먼트 모양이 꼭 필요하다. 기본 5종을 따로 문자열로 두면, 산 오너먼트(Item FK)와 저장 방식이 두 가지로 갈린다.
- 그래서 기본 5종도 Item으로 넣고 `is_default=True`로 표시했다. `Message.ornament`는 항상 Item FK 하나로 통일된다.
- 기본 아이템은 `price=0`이다. 가격 제약 `CheckConstraint(is_default=True OR 20<=price<=60)`에서 `is_default=True`면 가격 검사를 하지 않으므로 0이 허용된다.

### 2.2 pk를 고정했다

| pk 범위 | 용도 |
| --- | --- |
| 1~5 | 기본 오너먼트 (방울, 별, 책, 선물, 양말) |
| 6 | 기본 토퍼 |
| 11~ | 판매 오너먼트 |
| 21~ | 판매 토퍼 |
| 31~ | 판매 배경 |

- fixture는 pk가 같으면 덮어쓴다. 그래서 `loaddata`를 여러 번 실행해도 데이터가 중복되지 않는다.
- 범위를 나눠 두어서 나중에 아이템을 추가해도 번호가 겹치지 않는다.

### 2.3 items를 books보다 먼저 넣는다 (database.md 6)

- 회원가입(BE-04)에서 새 회원의 `topper`에 기본 토퍼를 넣는다. 그 아이템이 DB에 먼저 있어야 한다.
- 기본 토퍼는 pk 대신 조건으로 찾는다: `Item.objects.get(is_default=True, slot='TOPPER')`

### 2.4 도서

- 크리스마스 테마에 맞는 책(크리스마스 캐럴, 어린 왕자 등)과 많이 읽힌 소설·교양서를 골랐다.
- 표지(`cover`)는 비워 두었다. 표지가 없으면 템플릿에서 기본 표지를 보여 준다 (FR-02).
- `created_at`은 "최신 등록순" 정렬(FR-02)을 확인할 수 있도록 1분 간격으로 넣었다.

## 3. 확인한 것

- `loaddata items books` → 38개 행 입력 (아이템 14 + 도서 24)
- 두 번 실행해도 개수가 그대로다.
- DB 제약 확인
  - 가격 10P 판매 아이템 생성 → `item_price_20_60` 위반으로 거부
  - 세부 분류 없는 트리 장식 생성 → `item_slot_matches_kind` 위반으로 거부

## 4. 남은 일

- 아이템 이미지(`image`)는 비어 있다. 디자인에서 이미지가 나오면 `media/items/`에 넣고 fixture의 `image` 값을 채운다.
