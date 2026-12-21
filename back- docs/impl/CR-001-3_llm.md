# CR-001-3 GMS로 LLM 연동

- 브랜치: `cr001-llm`
- 날짜: 2026-12-11
- 작성: @hohy9898-byte
- 관련: FR-15, 이슈 #39 (BE-15)
- 참고: CR-001-2_quote_api.md, llm_choice.md 5장, interface.md 3.6

## 한 일

CR-001-2에서 비워 둔 `call_llm`을 채웠다. 이제 추천 API가 실제로 문장을 골라 준다.

- `books/quotes.py`: `get_client`, `call_llm`, 응답 JSON 스키마 `QUOTE_SCHEMA`
- `requirements.txt`: `anthropic==2.20.0`
- `.env.example`: GMS 주소 예시
- 테스트 6개 추가, 전체 158개 통과
- llm_choice.md 5장에 실제 비교 결과

## GMS 호출 방식

GMS 안내 페이지를 보니 하나의 OpenAI 호환 주소가 아니라, 회사별 원래 API 주소 앞에 `https://gms.ssafy.io/gmsapi/`를 붙여서 중계하는 방식이었다. Claude면 `.../gmsapi/api.anthropic.com/v1/messages`.

그래서 따로 HTTP 코드를 짜지 않고 Anthropic 공식 Python SDK를 쓰고 `base_url`만 GMS 주소로 바꿨다.

처음 붙였을 때 401 "GMS key not found"가 났다. 같은 키로 직접 요청해 보니 `x-api-key` 헤더로 보내면 되고 `Authorization: Bearer`로 보내면 안 됐다. 설치한 SDK(2.x)는 키를 `Authorization` 헤더로 보내고 있었다. 그래서 클라이언트를 만들 때 `x-api-key`를 직접 넣고 `Authorization`은 `anthropic.omit`으로 뺐다.

재시도는 껐다(`max_retries=0`). SDK 기본값은 2번 재시도인데, 그러면 10초 timeout이 최대 30초까지 늘어난다.

## 요청 설정

- `output_config.format`에 JSON 스키마를 넣었다. `{"quotes": [{"text", "reason"}]}` 모양으로만 오게 해서 파싱이 깨질 일을 줄였다. `parse_response`의 ```json 벗기기는 다른 모델로 바꿀 때를 생각해서 그대로 뒀다.
- `effort: low`. 발췌문에서 고르는 일이라 깊게 생각할 필요가 없다.
- thinking은 끈다. Sonnet 5.5는 `disabled`를 안 받아서 `between_tools`로, Haiku 5.5는 `disabled`로. 모델마다 달라서 표(`THINKING_OFF`)로 뺐고, 표에 없는 모델이면 아예 안 보낸다.
- `max_tokens` 1024. 문장 3개와 이유면 300~500 토큰이다.
- Sonnet 5.5는 안전 분류기가 거절하면 서버에서 다른 모델로 한 번 더 돌려 주는 `fallbacks: "default"`를 켰다. GMS를 거쳐도 되는지 직접 보내 봤고 됐다.

응답 처리
- `stop_reason`이 `refusal`이면 `LLMError`(502), `max_tokens`면 `BadResponse`(502)
- SDK의 timeout 예외는 `LLMTimeout`(504), 나머지 API 오류는 `LLMError`(502)

## 실제로 돌려 본 결과

llm_choice.md 5장에 자세히 적었다. Claude 2개, GPT 2개, Gemini 2개를 같은 조건으로 돌렸다. 모두 평균 1~4초 안에 왔고 지어낸 문장은 없었다. 추천 이유가 가장 자연스러운 쪽은 Claude여서 기본 모델은 Sonnet 5.5로 그대로 둔다. (12-21에 Haiku 5.5로 바꿨다. llm_choice.md 6장)

실제 책 발췌문은 아직 없어서 직접 쓴 문단으로 돌렸다. 발췌문을 받으면 시간을 다시 재야 한다.

## 테스트

네트워크는 안 쓰고 `get_client`를 mock으로 바꿔서 봤다.

- 키를 `x-api-key`로만 보내는지, 재시도 0
- Haiku 요청 값(thinking disabled, effort low, JSON 스키마)
- Sonnet은 `between_tools`와 `fallbacks` 사용, beta 쪽으로만 호출
- 표에 없는 모델은 thinking을 안 보냄
- 거절은 LLMError, 잘림은 BadResponse
- timeout은 LLMTimeout, 연결 실패는 LLMError
