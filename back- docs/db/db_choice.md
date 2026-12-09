# DB 선택 정리 (SQLite)

- 날짜: 2026-12-09
- 작성: @hohy9898-byte
- 참고: SRS 1.2 개발 조건, database.md

DB는 SRS 개발 조건에서 SQLite로 정해져 있었다. 그냥 정해져 있어서 쓴 게 아니라 이 프로젝트에 왜 맞는지, 다른 DB랑 비교하면 어떤지 한 번 정리해 둔다. 나중에 배포하거나 DB를 바꿀 일이 생기면 이 문서부터 보면 된다.

## 1. SQLite를 쓴 이유

### 설정할 게 없다

Django 기본 설정이 SQLite라서 `startproject` 하자마자 바로 쓸 수 있다. DB 서버 설치, 계정 만들기, 접속 정보 관리가 전부 필요 없다. 개발 기간이 1주일이라 DB 환경 맞추는 데 시간 쓰기 싫었다.

### 팀원이랑 환경 맞추기 쉽다

DB가 `db.sqlite3` 파일 하나라서, 팀원은 아래 두 줄이면 나랑 똑같은 데이터로 시작한다 (NFR-06).

```
python manage.py migrate
python manage.py loaddata items books
```

PostgreSQL이나 MySQL이었으면 각자 PC에 서버 깔고 버전까지 맞춰야 했다.

### 데이터가 적다

책 수십 권, 회원이랑 메시지 많아야 수백 개 정도다. 이 정도면 SQLite로 충분하고, 그래서 평균 별점이나 선물 횟수도 컬럼에 저장 안 하고 조회할 때마다 계산하기로 했다 (BE-05).

### 필요한 제약은 다 된다

설계할 때 무결성은 DB 제약으로 막기로 했는데 (NFR-04), SQLite가 다 지원한다.

- `CheckConstraint` : 포인트 0 이상, 별점 1~5, 아이템 가격 20~60
- `UniqueConstraint` : 중복 리뷰, 중복 출석, 중복 구매
- 조건부 `UniqueConstraint` : PointLog 같은 날 같은 보상 중복 지급 금지
- `nulls_last` 정렬 : 별점순에서 리뷰 없는 책 맨 뒤로

BE-03에서 가격 10P짜리 아이템을 넣어 봤는데 CHECK 제약에 걸려서 실제로 막히는 것도 확인했다.

## 2. SQLite 한계랑 어떻게 대응했는지

**동시에 쓰기가 몰리면 느리다**

SQLite는 쓰기를 할 때 DB 전체를 잠근다. 사용자가 많으면 문제가 되는데 이 프로젝트 규모에서는 신경 쓸 정도가 아니다.

**`select_for_update()`가 안 된다**

보통 포인트 차감 같은 건 행을 잠그고 잔액 확인 → 차감을 하는데, SQLite에서는 이게 그냥 무시된다. 그래서 상점 구매는 확인이랑 차감을 쿼리 하나로 처리하도록 설계했다 (database.md 4.2).

```python
User.objects.filter(pk=user.pk, points__gte=price).update(points=F('points') - price)
```

잔액이 모자라면 조건에 안 걸려서 0줄이 바뀌고, 그걸로 실패를 판단한다. 혹시 뚫려도 `points >= 0` CHECK 제약이 한 번 더 막는다.

**배포용으로는 안 맞는다**

이번 프로젝트 범위 밖이라 넘어갔다.

## 3. 다른 DB랑 비교

### 기본

| | SQLite | PostgreSQL | MySQL / MariaDB |
| --- | --- | --- | --- |
| 형태 | 파일 하나 | DB 서버 | DB 서버 |
| 설치 | 없음 | 서버 설치, 계정 생성 | 서버 설치, 계정 생성 |
| Django 연결 | 기본 설정 | `psycopg` + 접속 정보 | `mysqlclient` + 접속 정보 |
| 동시 쓰기 | 한 번에 하나 | 여러 개 가능 | 여러 개 가능 |
| 주로 쓰는 곳 | 개발, 소규모 | 실서비스 | 실서비스, 웹 호스팅 |

### 우리 프로젝트에서 쓰는 기능 기준

| 쓰는 기능 | SQLite | PostgreSQL | MySQL |
| --- | --- | --- | --- |
| CHECK 제약 | O | O | 8.0.16부터 O (이전 버전은 무시) |
| UNIQUE 제약 | O | O | O |
| 조건부 UNIQUE (PointLog) | O | O | X |
| `nulls_last` | O | O | 문법은 없고 Django가 우회해서 처리 |
| `select_for_update()` | X (무시) | O | O |
| `order_by('?')` 랜덤 도서 | O | O | O |

여기서 제일 중요한 건 MySQL의 조건부 UNIQUE다. MySQL은 이걸 지원 안 해서 Django가 경고만 띄우고 제약을 안 만든다. 그러면 출석 포인트 중복 지급을 DB가 못 막으니까, MySQL로 가면 이 부분을 코드에서 따로 검사해야 한다.

PostgreSQL은 우리가 쓰는 걸 전부 지원해서 설정만 바꾸면 그대로 돌아간다.

### 장단점

- **SQLite** : 설정 0, 파일 하나라 백업은 복사, 초기화는 삭제. 대신 동시 쓰기 약하고 행 잠금 없음
- **PostgreSQL** : SQL 표준 제일 잘 따르고 기능 많음 (JSON, 전문 검색 등). Django 문서에서도 제일 추천. 대신 서버 관리가 필요하고 작은 프로젝트엔 과함
- **MySQL** : 웹에서 제일 많이 써서 자료 많고 호스팅 대부분 기본 제공. 대신 조건부 UNIQUE 없음, 버전 따라 CHECK 무시, 문자셋(`utf8mb4`) 잘못 잡으면 한글이나 이모지 깨짐

## 4. 정리

| 상황 | 고를 DB |
| --- | --- |
| 지금 (1주일, 2명, 로컬 개발) | SQLite |
| 실제로 배포한다면 | PostgreSQL. 설정만 바꾸면 됨 |
| MySQL 호스팅밖에 없다면 | MySQL. PointLog 중복 지급 검사를 코드로 옮겨야 함 |

모델이랑 쿼리를 전부 Django ORM으로만 짰고 SQLite 전용 SQL은 안 썼다. 그래서 DB를 바꿀 때는 `settings.py`의 `DATABASES`만 바꾸고 `migrate` 하면 된다.

한 줄로: 개발 단계에서는 설정 비용 없는 SQLite를 쓰고, 동시성 한계는 원자적 update랑 DB 제약으로 메웠다. 배포하게 되면 PostgreSQL로 옮긴다.
