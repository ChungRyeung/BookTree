const recommendButton = document.querySelector('[data-recommend]');

if (recommendButton) {
  const panel = document.getElementById('ai-quotes');
  const status = panel.querySelector('[data-status]');
  const list = panel.querySelector('ul');
  const itemTemplate = document.getElementById('ai-quote-item');
  const quoteInput = document.getElementById('id_quote');
  const csrfToken = document.querySelector('[name="csrfmiddlewaretoken"]').value;
  const FAILED = '지금은 추천을 받을 수 없어요. 직접 적어 주세요';

  const selectQuote = (button, text) => {
    quoteInput.value = text;
    quoteInput.dispatchEvent(new Event('input'));
    // 문장을 골랐으면 형식은 '문장 인용'이다
    document.querySelector('[name="kind"][value="QUOTE"]').checked = true;
    list.querySelector('.is-selected')?.classList.remove('is-selected');
    button.classList.add('is-selected');
  };

  const renderQuotes = (quotes) => {
    list.replaceChildren(...quotes.map(({ text, reason }) => {
      const item = itemTemplate.content.cloneNode(true);
      const button = item.querySelector('button');
      item.querySelector('q').textContent = text;
      item.querySelector('small').textContent = reason;
      button.addEventListener('click', () => selectQuote(button, text));
      return item;
    }));
  };

  recommendButton.addEventListener('click', async () => {
    recommendButton.disabled = true;
    panel.hidden = false;
    list.replaceChildren();
    status.textContent = 'AI가 책 속 문장을 고르고 있어요…';

    try {
      const response = await fetch(recommendButton.dataset.recommend, {
        method: 'POST',
        headers: { 'X-CSRFToken': csrfToken },
        // 서버 제한(10초)보다 조금 길게 대기
        signal: AbortSignal.timeout(12000),
      });
      // 403, 405는 JSON이 아닌 Django 기본 응답
      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        status.textContent = data.error?.message ?? FAILED;
        return;
      }
      renderQuotes(data.quotes);
      // source: 'book'은 발췌문에서 고른 원문, 'ai'는 책 정보로 AI가 새로 쓴 문장
      const found = data.source === 'ai'
        ? '책 내용을 바탕으로 AI가 쓴 문장이에요'
        : 'AI가 책 속 문장에서 골랐어요';
      status.textContent = data.quotes.length
        ? `${found} · 오늘 ${data.remaining}회 남음`
        : `어울리는 문장을 찾지 못했어요. 다시 추천해 보세요 · 오늘 ${data.remaining}회 남음`;
      recommendButton.querySelector('span').textContent = '다시 추천';
    } catch {
      status.textContent = FAILED;
    } finally {
      recommendButton.disabled = false;
    }
  });
}
