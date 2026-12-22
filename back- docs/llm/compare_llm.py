"""AI 인용 추천 LLM 6종 비교 (llm_choice.md 5장 방식 재현).

사용 (BookTree 폴더에서): python "back- docs/llm/compare_llm.py" . results.json [--real] [모델id,모델id]
.env의 LLM_API_KEY(GMS 키)를 쓴다.
--real: 직접 쓴 문단 대신 DB에 들어 있는 실제 발췌문(저작권 만료 5권)으로 책마다 2번씩 돌린다.
서비스와 같은 프롬프트(SYSTEM_PROMPT, build_prompt)와 검증(parse_response, verify_quotes)을 쓴다.
"""
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from types import SimpleNamespace

REAL = '--real' in sys.argv
ARGS = [a for a in sys.argv[1:] if a != '--real']
ROOT, OUT = ARGS[0], ARGS[1]
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from django.conf import settings  # noqa: E402

from books import quotes as Q  # noqa: E402

KEY = settings.LLM_API_KEY
GMS = 'https://gms.ssafy.io/gmsapi'
TIMEOUT = 20  # 측정용. 서비스 제한(10초) 초과 여부는 따로 센다.

# 직접 쓴 겨울 주제 문단 (실제 책 발췌문 아님)
SHORT = [
    "첫눈이 내리던 밤, 우리는 오래된 가로등 아래에 서서 아무 말도 하지 않았다. 말하지 않아도 알 수 있는 것들이 있었다. 눈은 소리 없이 쌓였고, 그 고요함이 오히려 따뜻했다. 나는 그때 처음으로 침묵도 대화가 될 수 있다는 걸 알았다.",
    "할머니는 겨울마다 귤을 한 상자씩 사 두셨다. 손끝이 노랗게 물들 때까지 귤을 까 먹으며 우리는 긴 저녁을 보냈다. 행복은 거창한 데 있지 않았다. 따뜻한 방과 누군가의 웃음소리면 충분했다.",
    "나무는 겨울에 자라지 않는 것처럼 보인다. 하지만 땅속에서 뿌리는 조용히 봄을 준비한다. 쉬는 것도 자라는 방법이다. 그러니 지금 멈춰 있는 것 같아도 너무 조급해하지 않아도 된다.",
    "편지를 쓰다가 몇 번이나 지웠다. 고맙다는 말은 왜 늘 이렇게 어려운 걸까. 우리는 서로에게 너무 늦게 고맙다고 말한다. 올해는 늦기 전에 꼭 전하고 싶었다. 네가 있어서 한 해를 무사히 건너왔다고.",
]
LONG = SHORT + [
    "기차는 눈 덮인 들판을 가로질러 달렸다. 창밖으로 지나가는 마을마다 작은 불빛이 켜져 있었다. 저 불빛 아래에도 누군가는 누군가를 기다리고 있을 것이다. 그렇게 생각하니 낯선 풍경이 조금도 외롭지 않았다. 나는 가방 속에서 친구가 건네준 책을 꺼냈다. 책갈피 대신 끼워 둔 쪽지에는 짧은 문장이 적혀 있었다. 어디에 있든 네가 돌아올 자리는 여기 있어. 나는 그 쪽지를 오래 들여다보았다. 기차가 터널로 들어가 창이 어두워지자 유리에 내 얼굴이 비쳤다. 웃고 있었다. 돌아갈 곳이 있다는 건 멀리 떠날 수 있는 용기가 된다. 터널을 빠져나오자 눈이 다시 하얗게 빛났다. 나는 쪽지를 접어 주머니에 넣고 창밖의 들판을 끝까지 바라보았다. 어떤 겨울은 춥기보다 환하게 기억된다.",
]
# LONG 구성: 짧은 4개 + 긴 문단 1개. 실제 최대치(600자×5)에 가깝게 긴 문단을 두 번 늘린다.
LONG[4] = LONG[4][:600]

BOOK = SimpleNamespace(title='겨울 편지', author='테스트 작가', description='')


def excerpts(texts):
    return [SimpleNamespace(order=i + 1, content=t) for i, t in enumerate(texts)]


def post(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', **headers})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read())


def call_claude(model, system, prompt):
    return Q.call_llm(system, prompt, model=model, timeout=TIMEOUT)


def call_gpt(model, system, prompt):
    data = post(f'{GMS}/api.openai.com/v1/chat/completions', {'Authorization': f'Bearer {KEY}'}, {
        'model': model,
        'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}],
        'reasoning_effort': 'low',
        'response_format': {'type': 'json_schema', 'json_schema': {'name': 'quotes', 'strict': True, 'schema': Q.QUOTE_SCHEMA}},
    })
    return data['choices'][0]['message']['content']


def gemini_schema(s):
    s = {k: v for k, v in s.items() if k != 'additionalProperties'}
    if 'properties' in s:
        s['properties'] = {k: gemini_schema(v) for k, v in s['properties'].items()}
    if 'items' in s:
        s['items'] = gemini_schema(s['items'])
    return s


def call_gemini(model, system, prompt):
    data = post(f'{GMS}/generativelanguage.googleapis.com/v1beta/models/{model}:generateContent', {'x-goog-api-key': KEY}, {
        'systemInstruction': {'parts': [{'text': system}]},
        'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
        'generationConfig': {
            'responseMimeType': 'application/json',
            'responseSchema': gemini_schema(Q.QUOTE_SCHEMA),
            'thinkingConfig': {'thinkingLevel': 'low'},
        },
    })
    return ''.join(p.get('text', '') for p in data['candidates'][0]['content']['parts'])


MODELS = [
    ('Claude Sonnet 5.5', call_claude, 'claude-sonnet-5-5'),
    ('Claude Haiku 5.5', call_claude, 'claude-haiku-5-5'),
    ('GPT-5.4 mini', call_gpt, 'gpt-5.4-mini'),
    ('GPT-5.4 nano', call_gpt, 'gpt-5.4-nano'),
    ('Gemini 3.5 Flash', call_gemini, 'gemini-3.5-flash'),
    ('Gemini 3.5 Flash-Lite', call_gemini, 'gemini-3.5-flash-lite'),
]
REAL_BOOKS = ['하늘과 바람과 별과 시', '진달래꽃', '메밀꽃 필 무렵', '동백꽃', '운수 좋은 날']
if REAL:
    from books.models import Book  # noqa: E402
    CASES = []
    only_books = os.environ.get('COMPARE_BOOKS')  # 일부 책만: COMPARE_BOOKS=동백꽃,진달래꽃
    for title in (only_books.split(',') if only_books else REAL_BOOKS):
        book = Book.objects.get(title=title)
        CASES.append((title, book, list(book.excerpts.all()), 2))
else:
    CASES = [('short', BOOK, excerpts(SHORT), 5), ('long', BOOK, excerpts(LONG), 3)]
only = set(ARGS[2].split(',')) if len(ARGS) > 2 else None

results = []
for name, fn, model in MODELS:
    if only and model not in only:
        continue
    for case, book, exs, n in CASES:
        prompt = Q.build_prompt(book, exs)
        for i in range(n):
            rec = {'model': name, 'case': case, 'run': i + 1}
            t0 = time.perf_counter()
            try:
                raw = fn(model, Q.SYSTEM_PROMPT, prompt)
                rec['sec'] = round(time.perf_counter() - t0, 2)
                try:
                    cands = Q.parse_response(raw)
                    kept = Q.verify_quotes(cands, exs)
                    # 검증을 하나씩 다시 돌려 떨어진 문장만 모은다 (통과한 문장은 원문 표기로 바뀌어 돌아온다)
                    rejected = [Q.normalize(c.get('text')) for c in cands
                                if isinstance(c, dict) and not Q.verify_quotes([c], exs)]
                    rec.update(returned=len(cands), kept=len(kept), fabricated=len(cands) - len(kept), json_error=False, quotes=kept, rejected=rejected)
                except Q.BadResponse as e:
                    rec.update(json_error=True, error=str(e)[:200])
            except Exception as e:  # noqa: BLE001
                rec['sec'] = round(time.perf_counter() - t0, 2)
                body = e.read().decode()[:300] if isinstance(e, urllib.error.HTTPError) else ''
                rec['error'] = f'{type(e).__name__}: {str(e)[:200]} {body}'
            results.append(rec)
            print(json.dumps({k: v for k, v in rec.items() if k != 'quotes'}, ensure_ascii=False), flush=True)  # rejected는 보여 준다
            if 'error' in rec and not rec.get('json_error'):
                break  # 호출 자체가 실패하면 같은 케이스 반복하지 않는다

with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=1)

if REAL:
    print('\n| 모델 | 평균 / 최대 | 10초 초과 | 지어낸 문장 | 3개 미만 | JSON 오류 | 호출 실패 |')
    print('|---|---|---|---|---|---|---|')
    for name, _, model in MODELS:
        rs = [r for r in results if r['model'] == name]
        ok = [r for r in rs if 'error' not in r]
        if not rs:
            continue
        t = [r['sec'] for r in ok]
        avg = f'{statistics.mean(t):.1f}초 / {max(t):.1f}초' if t else '-'
        print(f"| {name} | {avg} | {sum(x > 10 for x in t)} | {sum(r.get('fabricated', 0) for r in ok)} | "
              f"{sum(r.get('kept', 0) < 3 for r in ok)} | {sum(bool(r.get('json_error')) for r in rs)} | "
              f"{sum('error' in r and not r.get('json_error') for r in rs)} |")
    sys.exit()

print('\n| 모델 | 짧은 입력 평균/최대 | 긴 입력 평균/최대 | 10초 초과 | 지어낸 문장 | JSON 오류 | 호출 실패 |')
print('|---|---|---|---|---|---|---|')
for name, _, model in MODELS:
    rs = [r for r in results if r['model'] == name]
    if not rs:
        continue
    def stat(case):
        t = [r['sec'] for r in rs if r['case'] == case and 'error' not in r]
        return f'{statistics.mean(t):.1f}초 / {max(t):.1f}초' if t else '-'
    ok = [r for r in rs if 'error' not in r]
    print(f"| {name} | {stat('short')} | {stat('long')} | {sum(r['sec'] > 10 for r in ok)} | "
          f"{sum(r.get('fabricated', 0) for r in ok)} | {sum(bool(r.get('json_error')) for r in rs)} | "
          f"{sum('error' in r and not r.get('json_error') for r in rs)} |")
