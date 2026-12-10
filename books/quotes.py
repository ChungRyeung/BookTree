"""AI 인용 문장 추천 (CR-001, FR-15, database.md 4.4, 4.5)

뷰(books.views.quote_recommend)는 이 모듈만 부른다.
LLM을 실제로 부르는 건 call_llm 하나뿐이라, GMS 호출 형식이 정해지면 거기만 채우면 된다.
"""
import json
import re

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from .models import QuoteUsage

MAX_QUOTES = 3
MAX_QUOTE_LENGTH = 150  # Message.quote 길이. 넘으면 인용 칸에 못 넣는다.


class LLMNotConfigured(Exception):
    """.env에 LLM 설정이 없다."""


class LLMTimeout(Exception):
    """QUOTE_TIMEOUT 안에 응답이 없다."""


class LLMError(Exception):
    """호출 실패 (네트워크, 인증, 서버 오류 등)."""


class BadResponse(Exception):
    """응답이 약속한 JSON 형식이 아니다."""


# ---------------------------------------------------------------- 횟수 제한

def use_quota(user):
    """오늘 횟수를 1 올린다. 이미 한도면 None, 아니면 남은 횟수를 돌려준다.

    "한도 미만일 때만 +1"을 UPDATE 한 번으로 해서 동시에 와도 한도를 못 넘는다.
    """
    limit = settings.QUOTE_DAILY_LIMIT
    today = timezone.localdate()  # TIME_ZONE = Asia/Seoul
    QuoteUsage.objects.get_or_create(user=user, date=today)
    updated = QuoteUsage.objects.filter(user=user, date=today, count__lt=limit).update(count=F('count') + 1)
    if not updated:
        return None
    return limit - QuoteUsage.objects.get(user=user, date=today).count


def remaining_quota(user):
    usage = QuoteUsage.objects.filter(user=user, date=timezone.localdate()).first()
    return settings.QUOTE_DAILY_LIMIT - (usage.count if usage else 0)


# ---------------------------------------------------------------- 프롬프트

SYSTEM_PROMPT = """너는 크리스마스 롤링페이퍼 서비스에서 친구에게 보낼 메시지에 넣을 인용 문장을 골라 주는 역할이다.
주어진 발췌문 안에서만 문장을 고른다. 발췌문에 없는 문장을 만들거나 고쳐 쓰지 않는다.
고른 문장은 발췌문에 적힌 그대로 옮긴다. 한 문장은 150자를 넘지 않게 고른다.
추천 이유는 한국어로 한두 문장, 친구에게 건네기 좋은 이유를 쓴다.
응답은 아래 JSON 하나만 쓴다. 다른 말은 붙이지 않는다.
{"quotes": [{"text": "발췌문에서 그대로 옮긴 문장", "reason": "추천 이유"}]}
문장은 최대 3개다."""


def build_prompt(book, excerpts):
    lines = [f'책: {book.title} / {book.author}', '', '발췌문:']
    for e in excerpts:
        lines.append(f'[{e.order}] {e.content}')
    return '\n'.join(lines)


# ---------------------------------------------------------------- LLM 호출

def call_llm(system, prompt, *, model, timeout):
    """LLM에 한 번 묻고 응답 텍스트를 돌려준다.

    GMS 호출 형식(OpenAI 호환인지, 회사별 원래 형식인지)을 확인한 뒤 채운다.
    그 전까지는 설정이 없다고 보고 LLMNotConfigured를 낸다.
    시간 초과는 LLMTimeout, 그 밖의 호출 실패는 LLMError로 바꿔서 내야 한다.
    """
    raise LLMNotConfigured  # TODO(CR-001-3): GMS 형식 확인 후 구현


def is_configured():
    return bool(settings.LLM_BASE_URL and settings.LLM_API_KEY)


# ---------------------------------------------------------------- 응답 검증

def normalize(text):
    """공백, 줄바꿈 차이로 원문 비교가 틀어지지 않게 하나로 맞춘다."""
    return re.sub(r'\s+', ' ', text or '').strip()


def parse_response(raw):
    """LLM 응답 텍스트에서 quotes 목록을 꺼낸다. 형식이 틀리면 BadResponse."""
    text = raw.strip()
    # ```json ... ``` 으로 감싸서 오는 경우가 있어서 벗겨 낸다.
    fenced = re.match(r'^```(?:json)?\s*(.*?)\s*```$', text, re.S)
    if fenced:
        text = fenced.group(1)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise BadResponse(str(e))
    quotes = data.get('quotes') if isinstance(data, dict) else None
    if not isinstance(quotes, list):
        raise BadResponse('quotes 목록이 없다')
    return quotes


def verify_quotes(candidates, excerpts):
    """발췌문에 그대로 있는 문장만 남긴다 (database.md 4.5)."""
    sources = [normalize(e.content) for e in excerpts]
    result, seen = [], set()
    for item in candidates:
        if not isinstance(item, dict):
            continue
        text = normalize(item.get('text'))
        reason = normalize(item.get('reason'))
        if not text or len(text) > MAX_QUOTE_LENGTH:
            continue
        if text in seen:
            continue
        if not any(text in source for source in sources):
            continue  # 지어낸 문장, 고쳐 쓴 문장은 버린다
        seen.add(text)
        result.append({'text': text, 'reason': reason})
        if len(result) == MAX_QUOTES:
            break
    return result


def recommend(book, excerpts):
    """LLM에 묻고 검증까지 끝낸 추천 목록을 돌려준다. 실패하면 위 예외 중 하나."""
    raw = call_llm(SYSTEM_PROMPT, build_prompt(book, excerpts),
                   model=settings.QUOTE_MODEL, timeout=settings.QUOTE_TIMEOUT)
    return verify_quotes(parse_response(raw), excerpts)
