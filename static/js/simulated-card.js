(() => {
  const number = document.querySelector('[data-card-number]');
  const expiry = document.querySelector('[data-card-expiry]');
  const cvv = document.querySelector('[data-card-cvv]');

  number?.addEventListener('input', () => {
    const digits = number.value.replace(/\D/g, '').slice(0, 16);
    number.value = digits.replace(/(.{4})/g, '$1 ').trim();
  });

  expiry?.addEventListener('input', () => {
    const digits = expiry.value.replace(/\D/g, '').slice(0, 4);
    expiry.value = digits.length > 2 ? `${digits.slice(0, 2)}/${digits.slice(2)}` : digits;
  });

  cvv?.addEventListener('input', () => {
    cvv.value = cvv.value.replace(/\D/g, '').slice(0, 3);
  });
})();
