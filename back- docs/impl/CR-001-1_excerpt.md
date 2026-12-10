# CR-001-1 발췌문 모델과 불러오기 명령

- 브랜치: `p0-ai`
- 날짜: 2026-12-10
- 작성: @hohy9898-byte
- 관련: CR-001, 이슈 #24 (발췌문 부분), FR-15 준비
- 참고: database.md 3.2, 6장

## 한 일

AI 인용 추천의 재료가 되는 발췌문을 DB에 넣을 수 있게 했다. 추천 API는 다음 단계에서 한다.

- `books/models.py`: `Excerpt` 모델, 마이그레이션 `0002_excerpt`
- `books/admin.py`: admin에서 책별로 발췌문 보기
- `books/management/commands/load_excerpts.py`: JSON 파일에서 발췌문 불러오기
- `data/excerpts.example.json`: 형식 예시 (지어낸 문장 3개)
- `.gitignore`에 `data/excerpts.json` 추가
- 테스트 8개 추가, 전체 64개 통과

CR-001 작업은 이슈 번호와 우리 BE 번호가 섞여서 헷갈려서, 커밋과 노트는 `CR-001-n`으로 붙이기로 했다.

## 모델

필드는 book, order, content 세 개뿐이다. content는 `CharField(600)`이라 600자 제한이 DB 쪽에서도 걸린다(SQLite는 길이를 강제하진 않아서 실제로는 불러오는 명령에서 막는다).

`(book, order)`에 UniqueConstraint를 걸었다. 같은 책에 1번 발췌문이 두 개 생기면 안 되니까.

책이 지워지면 발췌문도 같이 지워지게 CASCADE로 했다. 메시지나 리뷰는 책을 PROTECT로 잡고 있어서, 그런 책은 어차피 안 지워진다.

## 불러오기 명령

```
python manage.py load_excerpts data/excerpts.json
```

파일에서는 책을 제목 + 저자로 찾는다. pk로 하면 발췌문 준비하는 사람이 fixture를 열어서 번호를 확인해야 해서 불편하다.

처리 규칙은 설계대로 했다.

- 등록 안 된 책: 건너뛰고 경고
- 600자 넘는 발췌문: 그것만 빼고 경고
- 3개 미만, 5개 초과: 저장은 하고 경고. 준비 중에는 개수가 모자랄 수 있어서 막지 않았다.

다시 불러올 때 order로 `update_or_create`만 하면 5개였다가 3개로 줄였을 때 4, 5번이 남는다. 그래서 그 책 발췌문을 다 지우고 새로 넣는 방식으로 했다. 전체를 `transaction.atomic()`으로 묶어서 중간에 오류가 나면 아무것도 안 바뀐다.

## 저장소에 안 올리는 것

실제 발췌문은 `data/excerpts.json`에 두고 `.gitignore`로 뺐다. 저장소에는 형식만 보여 주는 `excerpts.example.json`만 올린다. 예시 안의 문장은 책 내용이 아니라 내가 지어낸 안내 문장이다.

예시 파일이 실제 fixture 책과 맞는지도 테스트로 넣었다. 나중에 fixture 제목이 바뀌면 바로 알 수 있게.

## 테스트

순서대로 저장, 다시 불러오면 교체, 없는 책 건너뜀, 600자 초과 제외, 개수 경고, 파일 없음 오류, 예시 파일 불러오기, (book, order) 중복 금지.

## 다음

CR-001-2: `QuoteUsage`, `QuoteLog` 모델과 추천 API. GMS 호출 형식을 확인해야 LLM 연동 부분을 쓸 수 있다.
