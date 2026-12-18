// SPDX-License-Identifier: GPL-3.0-only
// Guides and navigation remain readable without JavaScript.
for (const [selector, width] of [['.book', 820], ['.sections', 1179]]) {
  const panel = document.querySelector(selector);
  if (!panel) continue;
  const compact = matchMedia('(max-width: ' + width + 'px)');
  const adjust = () => { panel.open = !compact.matches; };
  adjust();
  compact.addEventListener('change', adjust);
  panel.addEventListener('click', event => {
    if (compact.matches && event.target.closest('a')) panel.open = false;
  });
}

const links = [...document.querySelectorAll('.sections a')];
if (links.length) {
  const headings = links.map(link => document.getElementById(link.hash.slice(1)));
  let current;
  function highlight() {
    const index = headings.findLastIndex(heading => heading.getBoundingClientRect().top <= 90);
    if (index === current) return;
    links[current]?.removeAttribute('aria-current');
    links[index]?.setAttribute('aria-current', 'location');
    current = index;
  }
  window.addEventListener('scroll', highlight, {passive: true});
  window.addEventListener('resize', highlight);
  highlight();
}

for (const code of document.querySelectorAll('.prose pre > code')) {
  const bar = document.createElement('div');
  bar.className = 'code-bar';
  const label = document.createElement('span');
  label.className = 'caption';
  label.textContent = code.className.replace('language-', '') || 'Code';
  bar.append(label);
  if (navigator.clipboard?.writeText) {
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.textContent = 'Copy';
    copy.setAttribute('aria-live', 'polite');
    let timer;
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(code.textContent.replace(/\n$/, ''));
        copy.textContent = 'Copied';
      } catch {
        copy.textContent = 'Copy failed';
      }
      clearTimeout(timer);
      timer = setTimeout(() => { copy.textContent = 'Copy'; }, 1800);
    };
    bar.append(copy);
  }
  code.parentElement.before(bar);
}
