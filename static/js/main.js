function showToast(text) {
  const toast = document.createElement('p');
  toast.className = 'toast';
  toast.textContent = text;
  document.querySelector('.toasts').append(toast);
  setTimeout(() => toast.remove(), 3000);
}

document.addEventListener('click', (event) => {
  const opener = event.target.closest('[data-dialog]');
  if (opener) document.getElementById(opener.dataset.dialog).showModal();

  const toggler = event.target.closest('[data-toggle]');
  if (toggler) {
    const target = document.getElementById(toggler.dataset.toggle);
    target.hidden = !target.hidden;
    target.querySelector('input')?.focus();
  }

  const toaster = event.target.closest('[data-toast]');
  if (toaster) showToast(toaster.dataset.toast);
});

document.querySelectorAll('dialog').forEach((dialog) => {
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) dialog.close();
  });
});

document.querySelectorAll('textarea[maxlength]').forEach((textarea) => {
  const counter = document.createElement('span');
  counter.className = 'counter';
  const update = () => {
    counter.textContent = `${textarea.value.length} / ${textarea.maxLength}`;
  };
  textarea.after(counter);
  textarea.addEventListener('input', update);
  update();
});

const RATING_TEXT = ['', '별로예요', '아쉬워요', '보통이에요', '좋았어요', '최고예요'];

document.querySelectorAll('[data-rating-text]').forEach((output) => {
  const fieldset = output.closest('fieldset');
  const update = () => {
    const checked = fieldset.querySelector(':checked');
    if (checked) output.textContent = `${checked.value}점 · ${RATING_TEXT[checked.value]}`;
  };
  fieldset.addEventListener('change', update);
  update();
});

// 뒤로 가기로 되살아난 상세 화면은 고치기 전 내용일 수 있어서 새로 받는다
window.addEventListener('pageshow', (event) => {
  if (event.persisted && document.querySelector('[data-fresh]')) window.location.reload();
});
