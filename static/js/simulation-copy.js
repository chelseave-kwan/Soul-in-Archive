(() => {
  document.querySelectorAll('[data-copy-target]').forEach((button) => {
    button.addEventListener('click', async () => {
      const target = document.getElementById(button.dataset.copyTarget);
      const status = button.nextElementSibling;
      if (!target) return;
      try {
        if (navigator.clipboard?.writeText) {
          await navigator.clipboard.writeText(target.textContent.trim());
        } else {
          const temporary = document.createElement('textarea');
          temporary.value = target.textContent.trim();
          temporary.setAttribute('readonly', '');
          temporary.style.position = 'fixed';
          temporary.style.opacity = '0';
          document.body.append(temporary);
          temporary.select();
          const copied = document.execCommand('copy');
          temporary.remove();
          if (!copied) throw new Error('Clipboard copy failed');
        }
        if (status) status.textContent = document.documentElement.lang === 'en' ? 'Copied' : '已複製';
      } catch (_error) {
        if (status) status.textContent = document.documentElement.lang === 'en'
          ? 'Copy was unavailable; please select and copy the code.'
          : '無法自動複製，請選取代碼手動複製。';
      }
    });
  });
})();
