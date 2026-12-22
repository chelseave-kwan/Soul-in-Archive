document.addEventListener('DOMContentLoaded', () => {
  const mainImage = document.querySelector('#main-product-image');
  const thumbnails = document.querySelectorAll('.thumbnail-button');

  if (!mainImage || thumbnails.length === 0) return;

  thumbnails.forEach((thumbnail) => {
    thumbnail.addEventListener('click', () => {
      mainImage.src = thumbnail.dataset.fullImage;
      mainImage.alt = document.documentElement.lang === 'en'
        ? thumbnail.dataset.altEn
        : thumbnail.dataset.altZh;

      thumbnails.forEach((item) => item.classList.remove('is-selected'));
      thumbnail.classList.add('is-selected');
    });
  });
});
