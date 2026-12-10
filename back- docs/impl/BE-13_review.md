# BE-13 도서 별점·리뷰

- 브랜치: `feature/review`
- 날짜: 2026-12-10
- 작성: @hohy9898-byte
- 관련: FR-12, NFR-03, NFR-04, 이슈 #37 (BE-13)
- 참고: database.md 3.2, interface.md 3.3

## 한 일

도서 상세(S14)에서 리뷰를 쓰고, 고치고, 지울 수 있게 했다. 목록과 평균 별점 표시는 BE-05에서 이미 해 둬서 이번엔 쓰기 쪽만 했다.

- `books/forms.py`: `ReviewForm`
- `books/views.py`: `review_create`, `review_update`, `review_delete`
- `books/urls.py`: `books:review_create`, `books:review_update`, `books:review_delete`
- `templates/books/review_form.html` 새로 만들고, `book_detail.html`에 쓰기/수정/삭제 연결
- 테스트 10개 추가, 전체 104개 통과

번호는 이슈 #37의 BE-13을 따랐다.

## 폼

필드는 rating, content 두 개. 별점은 `TypedChoiceField`에 1~5 라디오로 했다. 그냥 숫자 입력칸이면 0이나 6을 넣을 수 있어서 선택지 자체를 1~5로 묶었다. 그래도 모델의 CheckConstraint가 한 번 더 막는다.

내용은 모델에 `max_length=500`이 있어서 폼 검증이 따라온다. 공백만 넣으면 Django가 앞뒤 공백을 지우고 빈 값으로 보니까 따로 처리할 게 없었다.

## 한 책에 리뷰 하나

리뷰 쓰기 주소로 들어왔는데 이미 쓴 리뷰가 있으면 수정 화면으로 보낸다. 도서 상세에서도 내 리뷰가 있으면 "리뷰 쓰기" 링크를 아예 안 보여 준다.

버튼을 두 번 빠르게 누르면 둘 다 "아직 리뷰 없음"을 보고 저장하려 할 수 있다. 그때는 두 번째가 `UniqueConstraint(user, book)`에 걸려 `IntegrityError`가 나는데, 이걸 잡아서 먼저 저장된 리뷰의 수정 화면으로 보냈다.

## 수정, 삭제

메시지 때처럼 `get_own_review_or_403`을 맨 앞에서 부른다. 남의 리뷰는 수정 화면도 403이다.

삭제는 설계대로 화면을 따로 안 만들고 도서 상세에서 바로 POST로 보낸다. 확인은 폼의 `onsubmit`에 `confirm()`을 붙였다. GET으로 오면 `require_POST`가 405를 준다.

## 템플릿

템플릿은 프론트 담당이라 최소한만 만들었다. `review_form.html`은 메시지 쓰기 화면과 같은 모양이고, 도서 상세에는 링크와 삭제 폼만 붙였다. 프론트 전달 문서(frontend_handoff.md)에 S15를 추가했다.

## 테스트

작성, 상세에서 평균 별점·리뷰 수·내 리뷰 위치, 두 번째 작성은 수정으로, 별점 0·6·빈 내용·공백·501자 거부와 500자 허용, 수정, 삭제는 POST만, 남의 리뷰 수정·삭제 403, 없는 책·리뷰 404, 비로그인 redirect, 리뷰 있는 책은 삭제 불가.
