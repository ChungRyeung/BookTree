// 쓰던 내용이 있는데 화면을 나가려 하면 브라우저 확인 창을 띄운다
const messageForm = document.getElementById('message-form');

if (messageForm) {
  const fields = [document.getElementById('id_quote'), document.getElementById('id_content')];
  const initial = fields.map((field) => field.defaultValue);

  // data-sending은 save_form.js가 보내는 동안 붙인다
  window.addEventListener('beforeunload', (event) => {
    const changed = fields.some((field, i) => field.value !== initial[i]);
    if (changed && !messageForm.hasAttribute('data-sending')) event.preventDefault();
  });
}
