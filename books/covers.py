"""국립중앙도서관 ISBN 서지정보 API에서 ISBN과 표지 주소를 찾는다 (fetch_covers 명령에서 쓴다).

- 요청 주소: https://www.nl.go.kr/seoji/SearchApi.do, 키는 NL_API_KEY
- 응답을 Candidate 모양으로 바꿔서 돌려준다.
- 표지 이미지는 내려받지 않고 주소(TITLE_URL)만 쓴다.
"""
import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass

TIMEOUT = 20  # 초. 국립중앙도서관 API는 가끔 10초 넘게 걸린다.
RETRIES = 1  # 시간 초과·연결 오류는 한 번 더 시도한다.
NL_URL = 'https://www.nl.go.kr/seoji/SearchApi.do'


class CoverApiError(Exception):
    """API 호출이 실패했다 (네트워크, 키 오류, 응답 형식)."""


@dataclass
class Candidate:
    title: str
    author: str
    publisher: str
    isbn: str  # ISBN-13. 없으면 ''
    cover_url: str  # 없으면 ''
    ebook: bool = False
    cover_from: str = ''  # 표지를 다른 판에서 빌려 왔으면 그 판의 출판사


def get_json(url, params):
    """GET 요청을 보내 JSON을 돌려준다. 테스트에서는 이 함수를 바꿔 끼운다."""
    req = urllib.request.Request(f'{url}?{urllib.parse.urlencode(params)}', headers={'User-Agent': 'BookTree/1.0'})
    for attempt in range(RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
                body = res.read().decode('utf-8')
            break
        except OSError as e:  # URLError, 시간 초과 모두 OSError
            if attempt == RETRIES:
                raise CoverApiError(f'요청 실패: {e}') from e
    try:
        return json.loads(body)
    except json.JSONDecodeError as e:
        raise CoverApiError(f'JSON이 아닌 응답: {body[:80]!r}') from e


def isbn13(value):
    """'978-89-...' 처럼 섞인 값에서 ISBN-13만 뽑는다. 없으면 ''."""
    for token in re.split(r'[\s,;]+', value or ''):
        digits = re.sub(r'\D', '', token)
        if len(digits) == 13:
            return digits
    return ''


# 국립중앙도서관은 표지가 없을 때도 TITLE_URL에 "이미지 없음" 그림(105x140, 2625바이트)을 줄 때가 있다.
# 진짜 표지는 이보다 훨씬 크므로, 이 크기 이하는 표지가 없는 것으로 본다.
PLACEHOLDER_MAX_BYTES = 4000
_cover_ok = {}


def cover_ok(url):
    """표지 주소가 실제 표지 이미지인지 내려받아 확인한다 (저장하지 않는다). 결과는 실행 동안 기억한다."""
    if url not in _cover_ok:
        req = urllib.request.Request(url, headers={'User-Agent': 'BookTree/1.0'})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
                ok = res.headers.get_content_maintype() == 'image' and len(res.read(PLACEHOLDER_MAX_BYTES + 1)) > PLACEHOLDER_MAX_BYTES
        except OSError:
            ok = False
        _cover_ok[url] = ok
    return _cover_ok[url]


def https(url):
    """표지 주소는 https로 저장한다 (http는 https로 넘겨 주기만 한다)."""
    url = (url or '').strip()
    return 'https://' + url[len('http://'):] if url.startswith('http://') else url


def nl_search(key, *, title='', publisher='', isbn=''):
    """국립중앙도서관. isbn을 주면 그 책만, 아니면 제목(+출판사)으로 찾는다."""
    params = {'cert_key': key, 'result_style': 'json', 'page_no': 1, 'page_size': 100}
    if isbn:
        params['isbn'] = isbn
    else:
        params['title'] = title
        if publisher:
            params['publisher'] = publisher
    data = get_json(NL_URL, params)
    if 'docs' not in data:
        # 키가 틀리면 docs 대신 오류 메시지가 온다.
        raise CoverApiError(f'국립중앙도서관 응답 오류: {str(data)[:120]}')
    return [
        Candidate(
            title=d.get('TITLE', ''), author=d.get('AUTHOR', ''), publisher=d.get('PUBLISHER', ''),
            isbn=isbn13(d.get('EA_ISBN', '')), cover_url=https(d.get('TITLE_URL')),
            ebook=d.get('EBOOK_YN') == 'Y',
        )
        for d in data['docs']
    ]


def normalize(text):
    """비교용: 공백·기호를 빼고 소문자로."""
    return re.sub(r'[\W_]+', '', text or '').lower()


def normalize_publisher(text):
    """'(주)문학동네', '(도서출판)비룡소', '노이지콘텐츠 주식회사' → 회사 이름만."""
    text = re.sub(r'\(.*?\)|주식회사|도서출판', '', text or '')
    return normalize(text)


def pick(book, candidates):
    """검색 결과 중 이 책과 같은 책을 고른다. 확실하지 않으면 None.

    - 제목: 결과 제목이 등록된 제목으로 시작해야 한다 (부제가 붙은 것은 허용).
    - 저자: 결과 저자 안에 등록된 저자 이름이 들어 있어야 한다 ('지은이: ...; 옮긴이: ...' 허용).
    - 둘 다 맞는 것 중 출판사가 같은 것, 표지가 있는 것, 종이책, 제목이 정확히 같은 것 순으로 고른다.
    """
    title, author, publisher = normalize(book.title), normalize(book.author), normalize_publisher(book.publisher)
    matches = [
        c for c in candidates
        if normalize(c.title).startswith(title) and author and author in normalize(c.author)
    ]
    if not matches:
        return None
    return max(matches, key=lambda c: (
        normalize_publisher(c.publisher) == publisher, bool(c.cover_url), not c.ebook,
        normalize(c.title) == title, bool(c.isbn),
    ))
