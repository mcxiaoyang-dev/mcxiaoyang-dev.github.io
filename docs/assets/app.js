(() => {
  const root = document.documentElement;
  const toggle = document.querySelector('.theme-toggle');

  const apply = (theme) => {
    root.dataset.theme = theme;
    if (toggle) toggle.setAttribute('aria-pressed', String(theme === 'dark'));
  };

  if (toggle) {
    toggle.addEventListener('click', () => {
      const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      apply(next);
      try {
        localStorage.setItem('theme', next);
      } catch (e) {
        /* private mode */
      }
    });
  }

  const bar = document.querySelector('.progress span');
  if (bar) {
    let ticking = false;
    const update = () => {
      const doc = document.documentElement;
      const max = doc.scrollHeight - doc.clientHeight;
      const progress = max > 0 ? Math.min(1, Math.max(0, doc.scrollTop / max)) : 0;
      bar.style.transform = `scaleX(${progress})`;
      ticking = false;
    };
    document.addEventListener('scroll', () => {
      if (!ticking) {
        ticking = true;
        requestAnimationFrame(update);
      }
    }, { passive: true });
    update();
  }
})();
