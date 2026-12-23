// 저장이 끝나면 방문 기록의 폼을 다음 화면으로 바꿔 끼운다. 휴대폰의 뒤로 가기로 폼이 다시 나오지 않는다
document.querySelectorAll('form[data-save-form]').forEach((form) => {
  const buttons = [...form.elements].filter((el) => el.type === 'submit');
  const setSending = (sending) => {
    form.toggleAttribute('data-sending', sending);
    buttons.forEach((button) => { button.disabled = sending; });
  };

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (form.hasAttribute('data-sending')) return;
    setSending(true);
    try {
      const response = await fetch(window.location.href, {
        method: 'POST',
        body: new FormData(form),
        headers: { 'X-Requested-With': 'save-form' },
      });
      if (response.headers.get('Content-Type')?.includes('application/json')) {
        window.location.replace((await response.json()).url);
      } else {
        form.submit();  // 저장되지 않았다. 입력 오류나 로그인 화면은 평소 방식으로 보여 준다
      }
    } catch {
      setSending(false);
      alert('연결이 끊겼어요. 저장됐는지 확인한 뒤 다시 눌러 주세요.');
    }
  });
  window.addEventListener('pageshow', () => setSending(false));
});
