# BE-05 책장, 도서 상세

- 브랜치: `feature/BE-05-books`
- 날짜: 2026-12-09
- 작성: @hohy9898-byte
- 관련 요구사항: FR-02, FR-13 (FR-12는 리뷰 목록 보여 주는 부분만)
- 참고: interface.md 3.3, database.md 5

## 한 일

- 책장 (S13) `/books/`
- 도서 상세 (S14) `/books/<id>/`
- `Book.objects.with_stats()` : 평균 별점, 리뷰 수, 선물된 횟수 붙이는 쿼리셋 메서드
- 도서 카드 템플릿 `includes/book_card.html` (랜덤 도서 화면에서도 쓸 예정)
- 테스트 12개 (`books/tests.py`)

리뷰 쓰기, 수정, 삭제는 BE-09에서 한다. 이번에는 이미 있는 리뷰를 보여 주기만 한다.

## 평균 별점, 리뷰 수, 선물 횟수

이 세 값은 Book 테이블에 컬럼으로 저장하지 않기로 했었다 (database.md 1. 설계 원칙). 리뷰나 메시지가 생기고 지워질 때마다 숫자를 맞춰 주는 게 번거롭고 틀리기 쉬워서, 조회할 때 `annotate`로 계산한다.

책장이랑 도서 상세, 나중에 랜덤 도서 화면까지 똑같은 계산이 필요해서 `BookQuerySet`에 `with_stats()`로 묶어 두고 `objects = BookQuerySet.as_manager()`로 붙였다. 그래서 어디서든 `Book.objects.with_stats()` 한 줄이면 된다.

```python
avg_rating=Avg('reviews__rating'),
review_count=Count('reviews', distinct=True),
gift_count=Count('messages', distinct=True),
```

`distinct=True`를 넣은 이유는 리뷰와 메시지를 한 번에 JOIN하면 행이 곱해지기 때문이다. 리뷰 2개, 메시지 3개인 책이면 6줄이 돼서 그냥 Count하면 둘 다 6이 나온다. 평균은 모든 리뷰가 똑같이 3번씩 복제되니까 값이 안 변한다. 이게 맞는지 불안해서 테스트로 따로 확인했다 (리뷰 4점·5점 + 메시지 3개 → 4.5 / 2 / 3).

메시지를 지우면 실제로 삭제되니까 선물된 횟수에서도 자동으로 빠진다 (FR-13 "삭제된 메시지는 세지 않는다").

## 책장

### 정렬

`?sort=` 값에 따라 order_by를 고른다. if문을 세 번 쓰기 싫어서 딕셔너리로 만들었다.

| sort | 정렬 |
| --- | --- |
| popular (기본) | 선물 횟수 많은 순 → 제목순 |
| rating | 평균 별점 높은 순 → 제목순 |
| new | 최신 등록순 |

별점순에서 리뷰가 없는 책은 `avg_rating`이 NULL이라 DB에 따라 맨 앞에 올 수 있다. FR-02에 리뷰 없는 책은 맨 뒤라고 되어 있어서 `F('avg_rating').desc(nulls_last=True)`를 썼다.

이상한 sort 값이 들어오면 그냥 popular로 처리한다.

### 검색

`?q=`가 있으면 제목이나 저자에 포함된 책만 남긴다 (`Q(title__icontains) | Q(author__icontains)`).

### 많이 고른 책 Top 5

검색 중이어도 Top 5는 전체 책 기준으로 보여 주는 게 맞다고 생각해서, 검색 필터를 걸기 전에 먼저 뽑았다. 횟수가 같으면 제목 가나다순 (FR-13).

## 도서 상세

- 없는 책 번호로 오면 `get_object_or_404`로 404
- 내 리뷰가 있으면 `my_review`로 따로 넘기고, 나머지 목록 `reviews`에서는 뺐다. FR-12에 내 리뷰를 맨 위에 두라고 되어 있어서 템플릿에서 따로 그리기 편하게.
- 리뷰가 없으면 "첫 리뷰를 남겨 주세요" 표시
- 평균 별점은 템플릿에서 `floatformat:1`로 소수점 한 자리까지

## 테스트

`python manage.py test books` → 12개 통과 (accounts까지 같이 돌려서 22개 전부 통과)

- 기본 정렬이 많이 고른 순인지
- 별점순에서 리뷰 없는 책이 맨 뒤로 가는지
- 최신 등록순
- 이상한 sort 값이면 popular로
- 제목 / 저자 검색
- Top 5 동률일 때 제목순
- 메시지 지우면 선물 횟수 줄어드는지
- 리뷰 + 메시지 같이 있을 때 평균, 개수 안 부풀려지는지
- 내 리뷰가 목록에서 분리되는지
- 리뷰 없을 때 안내 문구
- 없는 책 404
- 비로그인이면 로그인 화면으로

## TODO

- 기본 표지 이미지가 아직 없어서 일단 제목만 들어간 div로 둠. 디자인 나오면 바꾸기
- 내 리뷰 수정·삭제 버튼, 리뷰 쓰기 버튼은 BE-09에서
