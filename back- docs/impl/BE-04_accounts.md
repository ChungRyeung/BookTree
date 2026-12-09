# BE-04 회원가입, 마이페이지

- 브랜치: `feature/BE-04-accounts`
- 날짜: 2026-12-09
- 작성: @hohy9898-byte
- 관련 요구사항: FR-01, FR-06(마이페이지 부분)
- 참고: interface.md 3.1, database.md 3.1

## 한 일

- 회원가입 (S03) `/accounts/signup/`
- 마이페이지 (S12) `/accounts/mypage/`
- 연속 출석 일수 구하는 함수 `current_streak` (마이페이지에서 필요해서 먼저 만듦)
- 테스트 10개 (`accounts/tests.py`)

로그인, 로그아웃은 BE-02에서 Django 기본 뷰로 이미 연결해 둬서 이번엔 링크만 이어 줬다.

## 회원가입

### 폼

`UserCreationForm`을 상속해서 `SignUpForm`을 만들었다. 이 폼이 아이디 중복, 비밀번호 확인 일치, Django 기본 비밀번호 검증을 이미 해 주기 때문에 직접 추가한 건 닉네임 하나뿐이다.

- 닉네임: `max_length=12` + `MinLengthValidator(2)` 로 2~12자
- 닉네임 중복은 허용이라 모델에 unique를 안 걸었다

폼을 띄워 보니 아이디 칸 이름이 Django 기본값인 "사용자 이름"으로 나와서 `labels`로 "아이디"로 바꿨다.

### 기본 토퍼 넣기

FR-11에 모든 회원이 기본 토퍼가 적용된 상태로 시작한다고 되어 있다. 그래서 폼의 `save()`에서 `is_default=True`인 토퍼를 찾아 `user.topper`에 넣어 준다. 이 토퍼는 BE-03 fixture로 들어가 있는 거라 테스트에서도 `fixtures = ['items']`를 넣어 줘야 한다.

`save()`에는 `@transaction.atomic`을 붙였다. 중간에 에러가 나면 회원이 어중간하게 저장되는 일이 없게 하려고.

### 뷰 흐름

```
GET  → 빈 폼
POST → 통과하면 저장 → login()으로 자동 로그인 → 홈(내 트리)
     → 실패하면 같은 화면에 오류 표시
이미 로그인했으면 → 홈으로 보냄
```

BE-02에서 `LoginRequiredMiddleware`로 전체 페이지를 로그인 필수로 막아 놨기 때문에, 비로그인 사용자가 들어와야 하는 signup에는 `@login_not_required`를 따로 붙였다. (LoginView는 Django에서 이미 붙어 있어서 안 해도 됨)

로그아웃은 Django 5부터 `LogoutView`가 POST만 받는다. NFR-09에 상태 바꾸는 요청은 POST로만 받으라고 되어 있는데 따로 신경 쓸 필요가 없었다.

## 마이페이지

interface.md 3.1에 정해 둔 context 이름 그대로 넘긴다. 프론트에서 이 이름으로 템플릿을 짜기로 했기 때문에 바꾸면 안 된다.

- `profile` : 로그인한 유저 (닉네임, 아이디, 포인트)
- `received_count`, `sent_count` : `received_messages`, `sent_messages` (모델의 related_name)로 개수 셈
- `tab` : `?tab=received` / `?tab=sent`. 다른 값이 들어오면 received로 처리
- `message_list` : 고른 탭의 메시지 최신순
- `streak` : 연속 출석 일수

목록에 상대방 닉네임, 책 제목, 오너먼트 이름이 같이 나와서 `select_related`로 한 번에 가져오게 했다. 안 그러면 메시지 하나마다 쿼리가 따로 나간다.

### 연속 출석 일수

출석 기능은 BE-10에서 할 건데 마이페이지에 연속 출석 일수가 나와야 해서 값 구하는 함수만 먼저 만들었다. database.md 3.5에 정한 대로 오늘이나 어제 출석 기록이 있으면 그 `streak`, 없으면 0이다. 출석 체크 화면에서도 쓸 거라 `attendance/services.py`에 뒀다.

## 테스트

`python manage.py test accounts` → 10개 통과

확인한 것들
- 가입하면 자동 로그인되고 홈으로 감
- 가입한 회원 토퍼가 기본 토퍼로 들어감
- 같은 아이디로 또 가입하면 오류
- 닉네임 1자, 13자는 오류 / 같은 닉네임은 가입 가능
- 로그인한 상태로 가입 페이지 가면 홈으로 감
- 비로그인으로 마이페이지 가면 로그인 화면으로 감
- 로그아웃 GET은 405, POST는 됨

## TODO

- 템플릿은 동작 확인용으로만 대충 만듦. 디자인은 프론트에서 입힐 예정
- 마이페이지 목록 → 메시지 상세 링크는 BE-07에서
- 연속 출석 → 출석 체크 화면 링크는 BE-10에서
