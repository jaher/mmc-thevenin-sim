// Keep the readable HTML until both the stylesheet and the TeX renderer are ready.
// Render off the page so missing assets or a parse error never expose TeX source.
if (document.getElementById('katex-css').sheet && window.katex && window.renderMathInElement) {
  for (const target of document.querySelectorAll('[data-tex]')) {
    const fragment = document.createElement('span');
    const tex = target.dataset.tex;
    fragment.textContent = target.closest('.terms') ? '\\[' + tex + '\\]' : '\\(' + tex + '\\)';
    renderMathInElement(fragment);
    if (fragment.querySelector('.katex')) target.replaceChildren(...fragment.childNodes);
  }
}
