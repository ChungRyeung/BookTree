"""AI 인용 문장 추천 (CR-001, FR-15, database.md 4.4, 4.5)

뷰(books.views.quote_recommend)는 이 모듈만 부른다.
LLM은 SSAFY GMS를 거쳐 Anthropic Messages API로 부른다 (call_llm). 모델은 .env의 QUOTE_MODEL.
발췌문이 있으면 그 안에서 고르고, 없으면 책 정보만 보고 새 문장을 쓴다 (DB에 저장하지 않는다).
"""
import json
import re

import anthropic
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


# 발췌문이 없는 책: 책 속 문장을 옮기지 않고, 책의 주제와 분위기를 담은 새 문장을 쓴다.
# 원문과 대조할 수 없으니 기억에 의존해 인용하게 하지 않는다 (지어낸 인용, 저작권 문제).
GENERATE_PROMPT = """너는 크리스마스 롤링페이퍼 서비스에서 친구에게 보낼 메시지에 넣을 짧은 문장을 써 주는 역할이다.
주어진 책 제목, 저자, 소개를 보고 그 책의 주제나 분위기를 담은 문장을 새로 쓴다.
책 속 문장을 옮기거나 흉내 내지 않는다. 한 문장은 150자를 넘지 않는다.
추천 이유는 한국어로 한 문장, 친구에게 건네기 좋은 이유를 쓴다.
응답은 아래 JSON 하나만 쓴다. 다른 말은 붙이지 않는다.
{"quotes": [{"text": "새로 쓴 문장", "reason": "추천 이유"}]}
문장은 최대 3개다."""

MAX_DESCRIPTION = 300  # 입력 토큰을 줄이려고 소개는 앞부분만 넘긴다.


def build_generate_prompt(book):
    lines = [f'책: {book.title} / {book.author}']
    description = normalize(book.description)[:MAX_DESCRIPTION]
    if description:
        lines.append(f'소개: {description}')
    return '\n'.join(lines)


# ---------------------------------------------------------------- LLM 호출

# 응답 JSON 모양을 API에 넘겨서 이 형식으로만 받는다 (structured outputs).
QUOTE_SCHEMA = {
    'type': 'object',
    'properties': {
        'quotes': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {'text': {'type': 'string'}, 'reason': {'type': 'string'}},
                'required': ['text', 'reason'],
                'additionalProperties': False,
            },
        },
    },
    'required': ['quotes'],
    'additionalProperties': False,
}

# 모델마다 생각(thinking)을 끄는 방법이 다르다. 고르기만 하는 일이라 끄고 빨리 받는다.
# Sonnet 5.5는 disabled를 안 받아서 between_tools로 끈다. 목록에 없는 모델은 기본값.
THINKING_OFF = {
    'claude-sonnet-5-5': {'type': 'between_tools'},
    'claude-haiku-5-5': {'type': 'disabled'},
}
# 안전 분류기가 거절하면 서버에서 다른 모델로 한 번 더 돌려 준다. 지원하는 모델만.
FALLBACK_MODELS = {'claude-sonnet-5-5', 'claude-opus-5-5'}


def get_client(timeout):
    """GMS를 거쳐 Anthropic Messages API를 부르는 클라이언트.

    GMS는 키를 x-api-key 헤더로만 받는다. SDK는 키를 Authorization 헤더로도
    보내는데 그러면 GMS가 401을 줘서, Authorization은 빼고 x-api-key만 보낸다.
    재시도는 10초 안에 끝내야 해서 하지 않는다.
    """
    key = settings.LLM_API_KEY
    return anthropic.Anthropic(
        api_key=key,
        base_url=settings.LLM_BASE_URL,
        default_headers={'x-api-key': key, 'Authorization': anthropic.omit},
        timeout=timeout,
        max_retries=0,
    )


def call_llm(system, prompt, *, model, timeout):
    """LLM에 한 번 묻고 응답 텍스트(JSON 문자열)를 돌려준다.

    시간 초과는 LLMTimeout, 그 밖의 호출 실패와 거절은 LLMError로 바꿔서 낸다.
    """
    params = {
        'model': model,
        'max_tokens': 1024,  # 문장 3개 + 이유면 300~500 토큰이라 넉넉하다
        'system': system,
        'messages': [{'role': 'user', 'content': prompt}],
        'output_config': {'effort': 'low', 'format': {'type': 'json_schema', 'schema': QUOTE_SCHEMA}},
    }
    if model in THINKING_OFF:
        params['thinking'] = THINKING_OFF[model]

    client = get_client(timeout)
    try:
        if model in FALLBACK_MODELS:
            response = client.beta.messages.create(
                betas=['server-side-fallback-2026-07-01'], fallbacks='default', **params
            )
        else:
            response = client.messages.create(**params)
    except anthropic.APITimeoutError as e:
        raise LLMTimeout(str(e))
    except anthropic.APIError as e:  # 인증, 4xx/5xx, 연결 실패
        raise LLMError(str(e))

    if response.stop_reason == 'refusal':
        raise LLMError('모델이 응답을 거절했다')
    if response.stop_reason == 'max_tokens':
        raise BadResponse('응답이 중간에 잘렸다')
    text = next((b.text for b in response.content if b.type == 'text'), None)
    if text is None:
        raise BadResponse('텍스트 응답이 없다')
    return text


def is_configured():
    return bool(settings.LLM_BASE_URL and settings.LLM_API_KEY)


# ---------------------------------------------------------------- 응답 검증

def normalize(text):
    """공백, 줄바꿈 차이로 원문 비교가 틀어지지 않게 하나로 맞춘다."""
    return re.sub(r'\s+', ' ', text or '').strip()


# 모델은 원문의 곧은 따옴표(")를 둥근 따옴표(“ ”)로, 백틱(`)을 작은따옴표로 바꿔 쓰곤 한다.
# 비교할 때만 따옴표 모양을 하나로 맞춘다. 한 글자를 한 글자로 바꾸므로 위치가 원문과 그대로 맞는다.
QUOTE_MARKS = str.maketrans({
    '“': '"', '”': '"', '„': '"', '″': '"', '«': '"', '»': '"',
    '‘': "'", '’': "'", '‚': "'", '`': "'", '′': "'", '´': "'",
})


def match_key(text):
    """원문 대조용 키: 공백을 맞추고 따옴표 모양을 통일한다."""
    return normalize(text).translate(QUOTE_MARKS)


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


def clean_quotes(candidates, accept=lambda text: text):
    """정리하고 빈 문장, 150자 넘는 문장, 중복을 버린 뒤 최대 3개를 남긴다.

    accept는 남길 문장(원문 표기로 바꿀 수 있다)을, 버릴 때는 None을 돌려준다.
    """
    result, seen = [], set()
    for item in candidates:
        if not isinstance(item, dict):
            continue
        text = normalize(item.get('text'))
        reason = normalize(item.get('reason'))
        if not text or len(text) > MAX_QUOTE_LENGTH:
            continue
        text = accept(text)
        if not text or text in seen:
            continue
        seen.add(text)
        result.append({'text': text, 'reason': reason})
        if len(result) == MAX_QUOTES:
            break
    return result


def verify_quotes(candidates, excerpts):
    """발췌문에 그대로 있는 문장만 남긴다 (database.md 4.5).

    공백과 따옴표 모양만 다른 문장은 같은 문장으로 보고, 원문 표기대로 돌려준다.
    지어낸 문장, 낱말을 고쳐 쓴 문장은 버린다.
    """
    sources = [normalize(e.content) for e in excerpts]
    keys = [source.translate(QUOTE_MARKS) for source in sources]

    def find(key):
        for source, source_key in zip(sources, keys):
            i = source_key.find(key)
            if i >= 0:
                return source[i:i + len(key)]
        return None

    def in_source(text):
        key = match_key(text)
        # 원문에 없는 따옴표로 문장 전체를 감싸 오는 경우가 있어서, 바깥 따옴표를 벗겨 한 번 더 찾는다.
        return find(key) or (find(key.strip('"\' ')) if key.strip('"\' ') else None)

    return clean_quotes(candidates, in_source)


def recommend(book, excerpts):
    """LLM에 묻고 검증까지 끝낸 (추천 목록, 출처)를 돌려준다. 실패하면 위 예외 중 하나.

    출처는 발췌문에서 고르면 'book', 발췌문이 없어 AI가 새로 쓰면 'ai'다.
    """
    options = {'model': settings.QUOTE_MODEL, 'timeout': settings.QUOTE_TIMEOUT}
    if excerpts:
        raw = call_llm(SYSTEM_PROMPT, build_prompt(book, excerpts), **options)
        return verify_quotes(parse_response(raw), excerpts), 'book'
    raw = call_llm(GENERATE_PROMPT, build_generate_prompt(book), **options)
    return clean_quotes(parse_response(raw)), 'ai'
