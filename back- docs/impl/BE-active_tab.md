# 하단 탭 현재 위치(active_tab), 로그인 사용자 redirect 확인

- 브랜치: `p0-ai`
- 날짜: 2026-12-10
- 작성: @hohy9898-byte
- 관련: interface.md 2.2, 2.3, 3.1, FE-02와 경계 정리

## 한 일

템플릿 뼈대 중 백엔드가 맡기로 한 두 가지를 했다. 나머지 템플릿과 CSS는 팀원(FE-02) 몫이다.

- `config/context_processors.py`: `active_tab` 추가, settings에 등록
- `rollingpaper/views.py`: 메시지 상세에서만 `active_tab`을 직접 넘김
- `templates/base.html`: 현재 탭 링크에 `aria-current="page"`만 붙임
- interface.md 2.2, 2.3 수정
- 테스트 6개 추가, 전체 76개 통과

## active_tab

설계 문서에는 뷰마다 `active_tab`을 넘긴다고 적었었다. 막상 하려니 뷰가 열 개가 넘고 앞으로 상점, 출석 뷰도 생겨서 하나씩 빠뜨릴 것 같았다. 그래서 context processor에서 `request.resolver_match`로 URL 이름을 보고 정하게 바꿨다.

- 앱 단위로 먼저 정한다. rollingpaper는 친구 찾기, books는 책장, shop은 상점, attendance는 마이.
- 예외만 따로 적었다. home은 내 트리, mypage는 마이, 꾸미기는 내 트리.
- URL 이름이 안 잡히는 화면(404 등)과 비로그인 화면은 `None`.

메시지 상세는 같은 URL인데 쓴 사람은 친구 트리에서, 받은 사람은 내 트리에서 들어온다. 이건 URL만 봐서는 모르니까 뷰에서 `active_tab`을 직접 넘겼다. 뷰가 넘긴 값이 context processor 값을 덮어써서 따로 처리할 건 없었다.

`base.html`은 팀원이 FE-02에서 다시 만들 파일이라 최소한만 건드렸다. 현재 탭 링크에 `aria-current="page"`만 붙였고, 이걸로 스타일을 주든 클래스를 따로 쓰든 팀원이 정하면 된다.

## 로그인 사용자 redirect

해 보려고 보니 BE-04에서 이미 되어 있었다.

- 시작 화면(S01): `home`이 로그인 여부로 내 트리를 보여 준다.
- 로그인(S02): `LoginView(redirect_authenticated_user=True)`
- 회원가입(S03): `signup` 뷰 맨 앞에서 홈으로 보낸다.

회원가입만 테스트가 있어서 로그인과 시작 화면 테스트를 추가했다.

## 테스트

화면별 탭 값, 메시지 상세는 보는 사람에 따라 다름, HTML에 aria-current 표시, 비로그인은 None, 로그인 사용자가 로그인 화면에 오면 홈으로, 시작 화면 대신 내 트리.
