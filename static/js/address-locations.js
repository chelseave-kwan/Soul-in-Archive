(() => {
  const citySelects = [...document.querySelectorAll('select[name="city"][data-district-url]')];
  const addressDataNode = document.getElementById('saved-address-data');
  const savedAddresses = addressDataNode ? JSON.parse(addressDataNode.textContent || '[]') : [];
  const language = document.documentElement.lang === 'en' ? 'en' : 'zh-hant';
  const isEnglish = language === 'en';

  const findField = (form, name) => form.querySelector(`[name="${name}"]`);
  const fillPostalCode = (form) => {
    const district = findField(form, 'district');
    const postal = findField(form, 'postal_code');
    if (postal) postal.value = district?.selectedOptions[0]?.dataset.postalCode || '';
  };
  const clearSelection = (form) => {
    const savedAddress = findField(form, 'saved_address');
    if (savedAddress) savedAddress.value = '';
  };

  const updateDistricts = async (citySelect, selectedDistrict = '') => {
    const form = citySelect.closest('form');
    const requestedCity = citySelect.value;
    const districtSelect = findField(form, 'district');
    if (!districtSelect) return;
    const placeholder = isEnglish ? 'Choose a district / township' : '請選擇鄉鎮市區';
    districtSelect.replaceChildren(new Option(placeholder, ''));
    districtSelect.disabled = true;
    if (!citySelect.value) {
      districtSelect.disabled = true;
      return;
    }

    try {
      const endpoint = new URL(citySelect.dataset.districtUrl, window.location.origin);
      endpoint.searchParams.set('city', citySelect.value);
      const response = await fetch(endpoint, { headers: { Accept: 'application/json' } });
      if (!response.ok) throw new Error('Could not load city districts');
      const payload = await response.json();
      if (citySelect.value !== requestedCity) return;
      (payload.districts || []).forEach((district) => {
        const option = new Option(district.label, district.value);
        option.dataset.postalCode = district.postal_code || '';
        districtSelect.add(option);
      });
      // Retain an older address value if a previously saved address predates
      // the built-in list, so customers can still edit their existing record.
      if (selectedDistrict && ![...districtSelect.options].some((option) => option.value === selectedDistrict)) {
        districtSelect.add(new Option(selectedDistrict, selectedDistrict));
      }
      districtSelect.value = selectedDistrict;
      districtSelect.disabled = false;
      const postal = findField(form, 'postal_code');
      if (postal && !postal.value) fillPostalCode(form);
    } catch (_error) {
      if (citySelect.value !== requestedCity) return;
      districtSelect.disabled = false;
      if (selectedDistrict) districtSelect.add(new Option(selectedDistrict, selectedDistrict));
    }
  };

  citySelects.forEach((citySelect) => {
    const form = citySelect.closest('form');
    const districtSelect = findField(form, 'district');
    citySelect.addEventListener('change', () => {
      clearSelection(form);
      const postal = findField(form, 'postal_code');
      if (postal) postal.value = '';
      updateDistricts(citySelect);
    });
    if (districtSelect) {
      districtSelect.addEventListener('change', () => {
        clearSelection(form);
        fillPostalCode(form);
      });
      if (!citySelect.value) districtSelect.disabled = true;
    }

    const savedAddressSelect = findField(form, 'saved_address');
    if (savedAddressSelect && savedAddresses.length) {
      savedAddressSelect.addEventListener('change', async () => {
        const address = savedAddresses.find((saved) => String(saved.id) === savedAddressSelect.value);
        if (!address) {
          clearSelection(form);
          return;
        }
        ['customer_name', 'phone', 'postal_code', 'street_address', 'location_type', 'delivery_note'].forEach((name) => {
          const field = findField(form, name);
          if (field) field.value = address[name] || '';
        });
        citySelect.value = address.city;
        await updateDistricts(citySelect, address.district);
      });
    }

    // On edit pages, the server has already rendered the selected district.
    // Re-fetch only when there are no city-specific options in the HTML.
    if (citySelect.value && districtSelect) {
      updateDistricts(citySelect, districtSelect.value);
    }

    ['customer_name', 'phone', 'postal_code', 'street_address', 'location_type', 'delivery_note'].forEach((name) => {
      const field = findField(form, name);
      field?.addEventListener('input', () => clearSelection(form));
      field?.addEventListener('change', () => clearSelection(form));
    });
  });
})();
