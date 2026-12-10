# BE-09, BE-10 출석 체크와 포인트 지급

- 브랜치: `p1`
- 날짜: 2026-12-10
- 작성: @hohy9898-byte
- 관련: FR-08, FR-09, NFR-04, 이슈 #29 (BE-09), #30 (BE-10)
- 참고: database.md 3.5, 4.1 / interface.md 2.3, 3.4

## 한 일

로그인한 상태로 들어오면 하루에 한 번 출석이 찍히고 포인트가 들어온다. 출석 캘린더(S16)도 만들었다.

- `attendance/services.py`: `check_in` (출석 + 포인트), 지급 규칙 `RULES`
- `attendance/middleware.py`: `AttendanceMiddleware`, settings에 등록
- `config/context_processors.py`: `attendance_notice`
- `attendance/views.py`, `urls.py`: `attendance:calendar` (`/attendance/`)
- 템플릿: `attendance/calendar.html` 새로, `my_tree.html`에 출석 알림 한 줄, 마이페이지 연속 출석에 캘린더 링크
- 테스트 18개 추가, 전체 122개 통과

이슈 #29(출석), #30(포인트 지급)이 같은 흐름이라 한 번에 했다. #30의 "사용" 쪽은 상점 구매(#31) 때 한다.

## 출석은 미들웨어에서

로그인할 때만 출석을 찍으면, 로그인 상태로 다음 날 들어온 사람은 출석이 안 된다. 그래서 설계대로 미들웨어에서 로그인한 요청마다 본다.

매 요청마다 DB를 보면 낭비라서 세션에 `attendance_checked`(마지막으로 확인한 날짜)를 넣었다. 날짜가 오늘이면 바로 넘어가고, 다르면 `check_in`을 부른다. 그래서 DB는 하루에 한 번만 본다. 세션은 그대로인데 날짜만 바뀌는 경우(로그인 유지한 채 다음 날)도 테스트로 확인했다.

미들웨어 순서는 `AuthenticationMiddleware`, `LoginRequiredMiddleware` 다음에 뒀다. `request.user`가 있어야 해서.

## check_in

설계(database.md 4.1)대로 했다.

1. 어제 출석이 있으면 streak = 어제 + 1, 없으면 1
2. 매일 +3, streak가 7의 배수면 +10, 12월 25일이면 +25
3. Attendance, PointLog, User.points를 한 트랜잭션으로

같은 날 두 번 들어오면 `UniqueConstraint(user, date)`에 걸려서 `IntegrityError`가 나고, 그러면 None을 돌려준다. 미리 "오늘 출석했나?"를 조회하고 넣으면 두 요청이 동시에 왔을 때 둘 다 통과할 수 있는데, DB 제약에 맡기면 그럴 일이 없다. PointLog에도 같은 날 같은 사유 중복 금지 제약이 있어서 포인트가 두 번 들어갈 수도 없다.

포인트는 `F('points') + total`로 DB에서 바로 더했다. 읽어서 더한 다음 저장하면 다른 요청과 겹칠 때 하나가 날아갈 수 있어서.

7일 보너스는 7, 14, 21일째마다 준다. 크리스마스가 7일째랑 겹치면 3 + 10 + 25를 다 받는다.

## 출석 알림

처음 출석하면 미들웨어가 `{points, streak, rewards}`를 세션에 넣고, 내 트리를 그릴 때 context processor가 꺼내면서 지운다. 내 트리에서만 꺼내게 해서, 로그인하고 다른 화면에 먼저 가도 나중에 내 트리에 오면 알림이 뜬다. 한 번 보이면 다시 안 뜬다.

## 출석 캘린더

`?ym=2026-12`로 달을 고른다. 형식이 틀리면 이번 달. 달력은 `calendar.Calendar(firstweekday=SUNDAY).monthdatescalendar`로 만들어서 일요일부터 시작하고, 앞뒤 달 날짜도 채워진다(`in_month=False`). 날마다 출석했는지, 오늘인지, 크리스마스인지를 붙여 넘긴다.

보너스까지 남은 날은 `7 - streak % 7`. 지급 규칙은 `services.RULES`를 그대로 넘겨서 화면 문구와 실제 지급 금액이 따로 놀지 않게 했다.

## 기존 테스트 하나 수정

마이페이지 테스트에서 연속 출석이 0이어야 한다고 되어 있었는데, 이제는 마이페이지에 들어오는 순간 출석이 찍혀서 1이 된다. 바뀐 동작이 맞아서 테스트를 1로 고쳤다.

## 테스트

첫 출석, 같은 날 두 번, 7일 보너스, 14일 보너스, 하루 빠지면 초기화, 크리스마스, 크리스마스와 7일째 겹침, current_streak, 미들웨어 하루 한 번, 세션으로 DB 건너뛰기, 같은 세션 다음 날, 비로그인 출석 없음, 알림 한 번만, 캘린더 이번 달·다른 달·잘못된 ym·내 출석만·탭 위치.
