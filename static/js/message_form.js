// 쓰던 내용이 있는데 화면을 나가려 하면 브라우저 확인 창을 띄운다
const messageForm = document.getElementById('message-form');

if (messageForm) {
  const fields = [document.getElementById('id_quote'), document.getElementById('id_content')];
  const initial = fields.map((field) => field.defaultValue);
  let submitting = false;

  messageForm.addEventListener('submit', () => { submitting = true; });
  // 뒤로 가기로 이 화면이 되살아나면 다시 확인한다
  window.addEventListener('pageshow', () => { submitting = false; });
  window.addEventListener('beforeunload', (event) => {
    const changed = fields.some((field, i) => field.value !== initial[i]);
    if (changed && !submitting) event.preventDefault();
  });
}
