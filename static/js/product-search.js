(() => {
  const input = document.querySelector('#catalog-search-input');
  const form = input?.closest('form');
  const list = document.querySelector('#product-search-suggestions');
  const clearButton = document.querySelector('.search-clear');
  if (!input || !form || !list || !clearButton) return;

  let debounceTimer;
  let requestController;
  let activeIndex = -1;

  const closeList = () => {
    list.hidden = true;
    list.replaceChildren();
    input.setAttribute('aria-expanded', 'false');
    activeIndex = -1;
  };

  const setActiveOption = (nextIndex) => {
    const options = [...list.querySelectorAll('[role="option"]')];
    if (!options.length) return;
    activeIndex = (nextIndex + options.length) % options.length;
    options.forEach((option, index) => {
      const selected = index === activeIndex;
      option.setAttribute('aria-selected', String(selected));
      if (selected) option.scrollIntoView({ block: 'nearest' });
    });
  };

  const showMessage = (message) => {
    const item = document.createElement('li');
    item.className = 'search-suggestion-empty';
    item.textContent = message;
    item.setAttribute('role', 'presentation');
    list.replaceChildren(item);
    list.hidden = false;
    input.setAttribute('aria-expanded', 'true');
  };

  const renderResults = (results) => {
    list.replaceChildren();
    if (!results.length) {
      showMessage(input.dataset.language === 'en' ? 'No matching products.' : '找不到符合的商品。');
      return;
    }

    results.forEach((product, index) => {
      const item = document.createElement('li');
      item.setAttribute('role', 'option');
      item.id = `product-suggestion-${index}`;
      const link = document.createElement('a');
      link.className = 'search-suggestion-link';
      link.href = product.url;
      link.setAttribute('aria-selected', 'false');

      const copy = document.createElement('span');
      copy.className = 'search-suggestion-copy';
      const name = document.createElement('span');
      name.className = 'search-suggestion-name';
      name.textContent = product.name;
      const category = document.createElement('span');
      category.className = 'search-suggestion-category';
      category.textContent = product.category;
      copy.append(name, category);

      const price = document.createElement('span');
      price.className = 'search-suggestion-price';
      price.textContent = product.price;
      link.append(copy, price);
      item.append(link);
      list.append(item);
    });
    list.hidden = false;
    input.setAttribute('aria-expanded', 'true');
  };

  const loadSuggestions = async () => {
    const query = input.value.trim();
    clearButton.hidden = query.length === 0;
    if (requestController) requestController.abort();
    if (query.length < 2) {
      closeList();
      return;
    }

    requestController = new AbortController();
    const url = new URL(input.dataset.suggestionsUrl, window.location.origin);
    url.searchParams.set('q', query);
    try {
      const response = await fetch(url, {
        headers: { Accept: 'application/json' },
        signal: requestController.signal,
      });
      if (!response.ok) throw new Error('Suggestion request failed');
      const data = await response.json();
      renderResults(Array.isArray(data.results) ? data.results : []);
    } catch (error) {
      if (error.name !== 'AbortError') closeList();
    }
  };

  input.addEventListener('input', () => {
    clearButton.hidden = input.value.trim().length === 0;
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(loadSuggestions, 180);
  });

  input.addEventListener('keydown', (event) => {
    const options = list.querySelectorAll('[role="option"] a');
    if (event.key === 'ArrowDown' && !list.hidden) {
      event.preventDefault();
      setActiveOption(activeIndex + 1);
    } else if (event.key === 'ArrowUp' && !list.hidden) {
      event.preventDefault();
      setActiveOption(activeIndex < 0 ? options.length - 1 : activeIndex - 1);
    } else if (event.key === 'Enter' && activeIndex >= 0 && options[activeIndex]) {
      event.preventDefault();
      window.location.assign(options[activeIndex].href);
    } else if (event.key === 'Escape') {
      closeList();
    }
  });

  clearButton.addEventListener('click', () => {
    input.value = '';
    clearButton.hidden = true;
    closeList();
    form.requestSubmit();
    input.focus();
  });

  document.addEventListener('click', (event) => {
    if (!form.contains(event.target)) closeList();
  });

  clearButton.hidden = input.value.trim().length === 0;
})();
