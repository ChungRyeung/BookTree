# BookTree

랜덤으로 뽑힌 책 한 권을 소재로 친구의 크리스마스 트리에 메시지를 거는 롤링페이퍼 서비스입니다.

## 주요 기능

- **트리와 오너먼트**: 회원마다 트리가 하나씩 있고, 친구가 남긴 메시지가 오너먼트로 걸립니다.
- **랜덤 도서**: 메시지를 쓸 때마다 책 한 권이 뽑히고, 그 책의 문장을 인용하거나 책을 추천하며 메시지를 씁니다.
- **책장과 리뷰**: 전체 도서와 사람들이 많이 고른 책을 보고, 별점과 리뷰를 남깁니다.
- **출석과 꾸미기**: 출석으로 포인트를 모아 오너먼트와 트리 장식을 사고 내 트리를 꾸밉니다.

## 기술 스택

| 구분 | 사용 기술 |
| --- | --- |
| Frontend | Django Template, HTML, CSS, JavaScript |
| Backend | Python, Django |
| Database | SQLite |
| Design | Figma |
| 협업 | Git, GitHub, GitHub Projects |

## 팀

| 역할 | 담당 |
| --- | --- |
| Frontend · 형상 관리 | [@ChungRyeung] |
| Backend · DB | [@hohy9898-byte] |

## 로컬 실행

Python 3.11 기준입니다.

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

`.env`의 `SECRET_KEY`를 아무 긴 문자열로 바꿉니다. AI 인용 추천을 쓰려면 `LLM_BASE_URL`, `LLM_API_KEY`도 채웁니다. 비워 두면 추천 기능만 동작하지 않습니다.

```powershell
python manage.py migrate
python manage.py loaddata items books
python manage.py runserver
```

http://127.0.0.1:8000/ 에서 확인합니다.

### 시연용 데이터

```powershell
python manage.py seed_demo
```

`demo_santa` 등 회원 5명과 메시지 16개가 만들어집니다. 비밀번호는 `rollingpaper/management/commands/seed_demo.py`의 `DEMO_PASSWORD`입니다. 다시 만들려면 `--reset`을 붙입니다.

### 발췌문

저작권이 끝난 작품 9권(윤동주, 김소월, 이효석, 김유정, 현진건, 한용운, 이육사, 방정환, 심훈)의 발췌문 38개는 저장소에 들어 있습니다. 출처는 위키문헌이고, 작품마다 파일의 `source`에 주소가 있습니다.

```powershell
python manage.py load_excerpts data/excerpts_public_domain.json
```

저작권이 남은 책의 발췌문은 저장소에 올리지 않습니다. 팀에서 받은 파일을 `data/excerpts.json`으로 저장한 뒤 같은 명령으로 불러옵니다. 형식은 `data/excerpts.example.json`을 참고합니다.

도서 fixture에 이 9권이 들어 있습니다(pk 25~33). 이미 DB가 있으면 `loaddata books`를 다시 돌리기보다 admin에서 넣거나 새 DB로 시작하는 편이 안전합니다. fixture를 다시 넣으면 `fetch_covers`로 채운 ISBN·표지 주소가 지워집니다.

### 표지

`.env`에 `NL_API_KEY`(국립중앙도서관)를 넣고 실행하면 ISBN과 표지를 찾고, 화면에 쓸 작은 표지를 `media/covers/thumbs/`에 만듭니다.

```powershell
python manage.py fetch_covers
```

이미 표지 주소가 있거나 admin에서 표지를 올렸다면 작은 표지만 만듭니다.

```powershell
python manage.py make_thumbnails
```

### 테스트

```powershell
python manage.py test
```

메시지 보내기, 읽기, 답장 흐름은 실제 브라우저로도 확인합니다(`rollingpaper/test_browser.py`). 아래 패키지와 Edge 또는 Chrome이 있으면 위 명령에서 함께 실행되고, 없으면 건너뜁니다(`skipped`). AI는 실제로 부르지 않습니다.

```powershell
pip install -r requirements-dev.txt
```

## 문서

- 요구사항: `dev_docs/BookTree_SRS.md`
- 백엔드 설계: `back- docs/db/database.md`, `back- docs/interface/interface.md`
- 진행 현황: `back- docs/progress.md`
- 단계별 구현 노트: `back- docs/impl/`
