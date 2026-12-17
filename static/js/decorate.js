// 저장 전 미리보기만 변경
const stage = document.querySelector('.decorate-preview .tree-stage');

document.querySelectorAll('[data-preview]').forEach((label) => {
  label.querySelector('input').addEventListener('change', () => {
    const { preview, src } = label.dataset;
    if (preview === 'topper') {
      stage.querySelector('.topper').src = src;
    } else {
      stage.style.backgroundImage = src ? `url("${src}")` : '';
    }
  });
});
