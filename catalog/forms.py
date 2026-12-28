from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils import timezone
import re

from .models import CustomerAddress, CustomerProfile, Order, Payment, ProductReview
from .taiwan_locations import CITY_CHOICES_EN, CITY_CHOICES_ZH, district_choices, postal_code_for


class CheckoutForm(forms.Form):
    customer_name = forms.CharField(max_length=150, strip=True)
    email = forms.EmailField(max_length=254)
    phone = forms.RegexField(regex=r'^[0-9+().\-\s]{7,30}$', max_length=30)
    shipping_method = forms.ChoiceField(choices=Order.ShippingMethod.choices)
    # Accept older integrations/posts which sent one combined address string.
    # The customer-facing form uses the structured address fields below.
    shipping_address = forms.CharField(max_length=1000, required=False, widget=forms.HiddenInput())
    saved_address = forms.ModelChoiceField(queryset=CustomerAddress.objects.none(), required=False)
    save_address = forms.BooleanField(required=False)
    postal_code = forms.RegexField(regex=r'^\d{3,6}$', max_length=6, required=False,
                                   widget=forms.TextInput(attrs={'readonly': True}))
    city = forms.ChoiceField(choices=(), required=False)
    district = forms.ChoiceField(choices=(), required=False)
    street_address = forms.CharField(max_length=300, required=False)
    location_type = forms.ChoiceField(choices=CustomerAddress.LocationType.choices, required=False)
    delivery_note = forms.CharField(max_length=240, required=False)

    def __init__(self, *args, language='zh-hant', subtotal=0, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.language = language
        self.user = user
        self.fields['saved_address'].queryset = (
            user.shipping_addresses.all() if user and user.is_authenticated else CustomerAddress.objects.none()
        )
        city_value = self.data.get('city') or self.initial.get('city', '')
        city_choices = CITY_CHOICES_EN if language == 'en' else CITY_CHOICES_ZH
        self.fields['city'].choices = [('', 'Choose a city or county' if language == 'en' else '請選擇縣市'), *city_choices]
        saved_id = self.data.get('saved_address') or self.initial.get('saved_address')
        saved_address = (
            self.fields['saved_address'].queryset.filter(pk=saved_id).first()
            if str(saved_id).isdigit() else None
        )
        if saved_address and saved_address.city not in dict(self.fields['city'].choices):
            self.fields['city'].choices.append((saved_address.city, saved_address.city))
        self.fields['district'].choices = [
            ('', 'Choose a district' if language == 'en' else '請選擇鄉鎮市區'),
            *district_choices(city_value, language),
        ]
        if saved_address and saved_address.district and saved_address.district not in dict(self.fields['district'].choices):
            self.fields['district'].choices.append((saved_address.district, saved_address.district))
        if not (self.data or {}).get('location_type') and not self.initial.get('location_type'):
            self.fields['location_type'].initial = CustomerAddress.LocationType.HOME
        self.fields['location_type'].required = False
        self.fields['city'].widget.attrs.update({'data-district-url': '/locations/districts/'})
        if not (user and user.is_authenticated):
            self.fields['saved_address'].widget = forms.HiddenInput()
            self.fields['save_address'].widget = forms.HiddenInput()
        free_shipping = subtotal >= Order.FREE_SHIPPING_THRESHOLD
        if language == 'en':
            labels = {
                'customer_name': 'Recipient name', 'email': 'Email address', 'phone': 'Phone number',
                'shipping_method': 'Shipping method', 'saved_address': 'Use a saved address',
                'save_address': 'Save this address to my profile', 'postal_code': 'Postal code',
                'city': 'City or county', 'district': 'District / township',
                'street_address': 'Street and detailed address', 'location_type': 'Location type',
                'delivery_note': 'Delivery note (optional)',
            }
            self.fields['saved_address'].empty_label = 'Enter a new address'
            self.fields['location_type'].choices = [
                (CustomerAddress.LocationType.HOME, 'Home'),
                (CustomerAddress.LocationType.OFFICE, 'Office / work'),
                (CustomerAddress.LocationType.BUILDING, 'Building / apartment'),
            ]
            self.fields['postal_code'].error_messages['invalid'] = 'Enter a postal code using 3 to 6 digits.'
            self.fields['phone'].error_messages['invalid'] = 'Enter a phone number using digits and common phone symbols.'
            self.fields['shipping_method'].label = 'Shipping method'
            home_fee = 'Free' if free_shipping else f'NT${Order.HOME_DELIVERY_FEE:.0f}'
            store_fee = 'Free' if free_shipping else f'NT${Order.CONVENIENCE_STORE_FEE:.0f}'
            self.fields['shipping_method'].choices = [
                (Order.ShippingMethod.HOME_DELIVERY, f'Home delivery · {home_fee}'),
                (Order.ShippingMethod.CONVENIENCE_STORE, f'Convenience store pickup · {store_fee}'),
            ]
        else:
            labels = {
                'customer_name': '收件人姓名', 'email': '電子郵件', 'phone': '電話號碼',
                'shipping_method': '配送方式', 'saved_address': '使用已儲存地址',
                'save_address': '將此地址儲存至會員資料', 'postal_code': '郵遞區號',
                'city': '縣市', 'district': '鄉鎮市區', 'street_address': '街道及詳細地址',
                'location_type': '地點類型', 'delivery_note': '配送備註（選填）',
            }
            self.fields['saved_address'].empty_label = '輸入新地址'
            self.fields['location_type'].choices = [
                (CustomerAddress.LocationType.HOME, '住家'),
                (CustomerAddress.LocationType.OFFICE, '辦公室／工作地點'),
                (CustomerAddress.LocationType.BUILDING, '大樓／公寓'),
            ]
            self.fields['postal_code'].error_messages['invalid'] = '請輸入 3 至 6 位數字郵遞區號。'
            self.fields['phone'].error_messages['invalid'] = '請輸入有效的電話號碼。'
            home_fee = '免運' if free_shipping else f'NT${Order.HOME_DELIVERY_FEE:.0f}'
            store_fee = '免運' if free_shipping else f'NT${Order.CONVENIENCE_STORE_FEE:.0f}'
            self.fields['shipping_method'].choices = [
                (Order.ShippingMethod.HOME_DELIVERY, f'宅配 · {home_fee}'),
                (Order.ShippingMethod.CONVENIENCE_STORE, f'超商取貨 · {store_fee}'),
            ]
        for name, label in labels.items():
            self.fields[name].label = label
        self.order_fields([
            'customer_name', 'email', 'phone', 'saved_address', 'city', 'district', 'postal_code',
            'street_address', 'location_type', 'delivery_note', 'save_address', 'shipping_method',
            'shipping_address',
        ])
        self.fields['delivery_note'].help_text = (
            'For example: call on arrival or leave with the front desk.'
            if language == 'en' else '例如：抵達時請先電話聯絡，或交由管理室代收。'
        )
        self.fields['shipping_method'].help_text = (
            'For convenience store pickup, put the store name and address in the detailed address.'
            if language == 'en' else '選擇超商取貨時，請在詳細地址填寫超商名稱與門市地址。'
        )

    def clean(self):
        cleaned = super().clean()
        saved = cleaned.get('saved_address')
        if saved is not None:
            # ModelChoiceField is restricted to the signed-in user's addresses.
            cleaned.update({
                'customer_name': saved.recipient_name,
                'phone': saved.phone,
                'postal_code': saved.postal_code,
                'city': saved.city,
                'district': saved.district,
                'street_address': saved.street_address,
                'location_type': saved.location_type,
                'delivery_note': saved.delivery_note,
                'save_address': False,
            })
        elif cleaned.get('shipping_address') and not cleaned.get('city'):
            # Backwards-compatible fallback for previously generated checkout
            # forms and integrations using the former single address field.
            cleaned.update({
                'postal_code': '', 'city': '', 'district': '',
                'street_address': cleaned['shipping_address'],
                'location_type': CustomerAddress.LocationType.HOME,
            })
        else:
            for field_name in ('city', 'district', 'street_address'):
                if not cleaned.get(field_name):
                    self.add_error(field_name, 'This field is required.' if self.language == 'en' else '此欄位為必填。')
            if not cleaned.get('location_type'):
                cleaned['location_type'] = CustomerAddress.LocationType.HOME
        code = postal_code_for(cleaned.get('city'), cleaned.get('district'))
        if code and not (cleaned.get('postal_code') or '').startswith(code):
            cleaned['postal_code'] = code
        return cleaned


class OrderLookupForm(forms.Form):
    order_number = forms.UUIDField()
    email = forms.EmailField(max_length=254)

    def __init__(self, *args, language='zh-hant', **kwargs):
        super().__init__(*args, **kwargs)
        if language == 'en':
            self.fields['order_number'].label = 'Order number'
            self.fields['email'].label = 'Email used at checkout'
            self.fields['order_number'].error_messages['invalid'] = 'Enter the full order number shown on your confirmation.'
        else:
            self.fields['order_number'].label = '訂單編號'
            self.fields['email'].label = '結帳時使用的電子郵件'
            self.fields['order_number'].error_messages['invalid'] = '請輸入訂單確認頁上顯示的完整訂單編號。'


class SimulatedPaymentForm(forms.Form):
    method = forms.ChoiceField(choices=Payment.Method.choices)

    def __init__(self, *args, language='zh-hant', **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['method'].label = 'Payment method' if language == 'en' else '付款方式'
        if language == 'en':
            self.fields['method'].choices = [
                (Payment.Method.CREDIT_CARD, 'Credit card (simulation)'),
                (Payment.Method.ATM_TRANSFER, 'ATM transfer (simulation)'),
                (Payment.Method.CONVENIENCE_STORE, 'Convenience store code (simulation)'),
            ]
        else:
            self.fields['method'].choices = [
                (Payment.Method.CREDIT_CARD, '信用卡（模擬）'),
                (Payment.Method.ATM_TRANSFER, 'ATM 轉帳（模擬）'),
                (Payment.Method.CONVENIENCE_STORE, '超商代碼（模擬）'),
            ]


class SimulatedPaymentDetailsForm(forms.Form):
    store = forms.ChoiceField(choices=Payment.SimulatedStore.choices, required=False)
    bank_code = forms.ChoiceField(choices=Payment.SimulatedBank.choices, required=False)
    card_number = forms.CharField(
        max_length=19, required=False,
        widget=forms.TextInput(attrs={
            'inputmode': 'numeric', 'autocomplete': 'off', 'maxlength': '19',
            'data-card-number': 'true', 'placeholder': '0000 0000 0000 0000',
        }),
    )
    expiry = forms.CharField(
        max_length=5, required=False,
        widget=forms.TextInput(attrs={
            'inputmode': 'numeric', 'autocomplete': 'off', 'maxlength': '5',
            'data-card-expiry': 'true', 'placeholder': 'MM/YY',
        }),
    )
    cvv = forms.CharField(
        max_length=3, required=False,
        widget=forms.PasswordInput(attrs={
            'inputmode': 'numeric', 'autocomplete': 'off', 'maxlength': '3',
            'data-card-cvv': 'true', 'placeholder': '•••',
        }),
    )
    cardholder = forms.CharField(max_length=100, strip=True, required=False)

    def __init__(self, *args, method, language='zh-hant', **kwargs):
        super().__init__(*args, **kwargs)
        self.method = method
        self.language = language
        if language == 'en':
            labels = {
                'store': 'Convenience store', 'bank_code': 'Demo bank',
                'card_number': 'Card number', 'expiry': 'Expiry date (MM/YY)',
                'cvv': 'Security code (CVV)', 'cardholder': 'Cardholder name',
            }
            self.fields['store'].choices = [('', 'Choose a store'), *Payment.SimulatedStore.choices]
            self.fields['bank_code'].choices = [('', 'Choose a bank'), *Payment.SimulatedBank.choices]
            self.fields['cardholder'].widget.attrs.update({'autocomplete': 'off', 'placeholder': 'NAME ON CARD'})
        else:
            labels = {
                'store': '超商', 'bank_code': '模擬銀行',
                'card_number': '信用卡卡號', 'expiry': '有效期限（月／年）',
                'cvv': '安全碼（CVV）', 'cardholder': '持卡人姓名',
            }
            self.fields['store'].choices = [('', '請選擇超商'), *Payment.SimulatedStore.choices]
            self.fields['bank_code'].choices = [('', '請選擇銀行'), *Payment.SimulatedBank.choices]
            self.fields['cardholder'].widget.attrs.update({'autocomplete': 'off', 'placeholder': '卡片上的姓名'})
        for name, label in labels.items():
            self.fields[name].label = label
        self.fields['card_number'].error_messages['invalid'] = 'Enter 16 digits for the simulated card.' if language == 'en' else '請輸入 16 位模擬卡號。'
        self.fields['expiry'].error_messages['invalid'] = 'Use MM/YY and a date that has not passed.' if language == 'en' else '請使用 MM/YY 格式，且有效期限不可已過。'
        self.fields['cvv'].error_messages['invalid'] = 'Enter a 3-digit demo security code.' if language == 'en' else '請輸入 3 位模擬安全碼。'

    def clean(self):
        cleaned = super().clean()
        if self.method == Payment.Method.CONVENIENCE_STORE:
            if not cleaned.get('store'):
                self.add_error('store', 'Choose a store.' if self.language == 'en' else '請選擇超商。')
        elif self.method == Payment.Method.ATM_TRANSFER:
            if not cleaned.get('bank_code'):
                self.add_error('bank_code', 'Choose a bank.' if self.language == 'en' else '請選擇銀行。')
        elif self.method == Payment.Method.CREDIT_CARD:
            digits = re.sub(r'\s+', '', cleaned.get('card_number', ''))
            if not re.fullmatch(r'\d{16}', digits):
                self.add_error('card_number', self.fields['card_number'].error_messages['invalid'])
            expiry = cleaned.get('expiry', '')
            if not re.fullmatch(r'(0[1-9]|1[0-2])/[0-9]{2}', expiry):
                self.add_error('expiry', self.fields['expiry'].error_messages['invalid'])
            else:
                month, year = map(int, expiry.split('/'))
                today = timezone.localdate()
                current_year = today.year % 100
                if year < current_year or (year == current_year and month < today.month):
                    self.add_error('expiry', self.fields['expiry'].error_messages['invalid'])
            if not re.fullmatch(r'\d{3}', cleaned.get('cvv', '')):
                self.add_error('cvv', self.fields['cvv'].error_messages['invalid'])
            if not cleaned.get('cardholder'):
                self.add_error('cardholder', 'Enter the cardholder name.' if self.language == 'en' else '請輸入持卡人姓名。')
            cleaned['card_number'] = digits
        else:
            raise forms.ValidationError('Choose a supported simulated payment method.')
        return cleaned


class CustomerRegistrationForm(UserCreationForm):
    email = forms.EmailField(max_length=254)

    class Meta:
        model = get_user_model()
        fields = ('username', 'email')

    def __init__(self, *args, language='zh-hant', **kwargs):
        super().__init__(*args, **kwargs)
        self.language = language
        labels = {
            'username': ('Username', '帳號名稱'),
            'email': ('Email address', '電子郵件'),
            'password1': ('Password', '密碼'),
            'password2': ('Confirm password', '確認密碼'),
        }
        for name, (english, chinese) in labels.items():
            self.fields[name].label = english if language == 'en' else chinese
        self.fields['username'].help_text = (
            'Choose a name you will use to sign in.' if language == 'en' else '請設定一個之後登入時使用的帳號名稱。'
        )
        self.fields['password1'].help_text = (
            'Use at least 8 characters and avoid common passwords.'
            if language == 'en' else '請使用至少 8 個字元，並避免使用常見密碼。'
        )
        self.fields['password2'].help_text = ''

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            message = 'An account already uses this email.' if self.language == 'en' else '此電子郵件已註冊。'
            raise forms.ValidationError(message)
        return email


class CustomerAuthenticationForm(AuthenticationForm):
    def __init__(self, request=None, *args, language='zh-hant', **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields['username'].label = 'Username' if language == 'en' else '帳號名稱'
        self.fields['password'].label = 'Password' if language == 'en' else '密碼'


class CustomerProfileForm(forms.ModelForm):
    phone = forms.RegexField(regex=r'^[0-9+().\-\s]{7,30}$', max_length=30, required=False)

    class Meta:
        model = CustomerProfile
        fields = ('display_name', 'phone', 'profile_image')

    def __init__(self, *args, language='zh-hant', **kwargs):
        super().__init__(*args, **kwargs)
        if language == 'en':
            self.fields['display_name'].label = 'Display name'
            self.fields['phone'].label = 'Phone number'
            self.fields['phone'].error_messages['invalid'] = 'Enter a phone number using digits and common phone symbols.'
        else:
            self.fields['display_name'].label = '顯示名稱'
            self.fields['phone'].label = '電話號碼'
            self.fields['phone'].error_messages['invalid'] = '請輸入有效的電話號碼。'
        self.fields['profile_image'].widget.attrs.update({'accept': 'image/jpeg,image/png,image/webp'})
        self.fields['profile_image'].required = False
        self.fields['profile_image'].label = 'Profile picture' if language == 'en' else '個人頭像'


class CustomerAddressForm(forms.ModelForm):
    phone = forms.RegexField(regex=r'^[0-9+().\-\s]{7,30}$', max_length=30)
    postal_code = forms.RegexField(regex=r'^\d{3,6}$', max_length=6, required=False,
                                   widget=forms.TextInput(attrs={'readonly': True}))
    city = forms.ChoiceField()
    district = forms.ChoiceField()

    class Meta:
        model = CustomerAddress
        fields = (
            'recipient_name', 'phone', 'city', 'district', 'postal_code', 'street_address',
            'location_type', 'delivery_note', 'is_default',
        )
        widgets = {
            'street_address': forms.TextInput(attrs={'autocomplete': 'street-address'}),
            'delivery_note': forms.TextInput(attrs={'maxlength': 240}),
        }

    def __init__(self, *args, language='zh-hant', **kwargs):
        super().__init__(*args, **kwargs)
        self.language = language
        city_value = self.data.get('city') or self.initial.get('city') or getattr(self.instance, 'city', '')
        city_choices = CITY_CHOICES_EN if language == 'en' else CITY_CHOICES_ZH
        self.fields['city'].choices = [('', 'Choose a city or county' if language == 'en' else '請選擇縣市'), *city_choices]
        current_city = getattr(self.instance, 'city', '') if self.instance and self.instance.pk else ''
        if current_city and current_city not in dict(self.fields['city'].choices):
            self.fields['city'].choices.append((current_city, current_city))
        self.fields['district'].choices = [
            ('', 'Choose a district' if language == 'en' else '請選擇鄉鎮市區'),
            *district_choices(city_value, language),
        ]
        current_district = getattr(self.instance, 'district', '') if self.instance and self.instance.pk else ''
        if current_district and current_district not in dict(self.fields['district'].choices):
            self.fields['district'].choices.append((current_district, current_district))
        self.fields['city'].widget.attrs.update({'data-district-url': '/locations/districts/'})
        english = {
            'recipient_name': 'Recipient name', 'phone': 'Phone number', 'postal_code': 'Postal code',
            'city': 'City or county', 'district': 'District', 'street_address': 'Street address',
            'location_type': 'Location type', 'delivery_note': 'Delivery note (optional)',
            'is_default': 'Make this my default shipping address',
        }
        chinese = {
            'recipient_name': '收件人姓名', 'phone': '電話號碼', 'postal_code': '郵遞區號',
            'city': '縣市', 'district': '區', 'street_address': '街道地址',
            'location_type': '地點類型', 'delivery_note': '配送備註（選填）',
            'is_default': '設為預設收件地址',
        }
        for name in self.fields:
            self.fields[name].label = (english if language == 'en' else chinese)[name]
        self.fields['phone'].error_messages['invalid'] = (
            'Enter a valid phone number.' if language == 'en' else '請輸入有效的電話號碼。'
        )
        self.fields['postal_code'].error_messages['invalid'] = (
            'Enter a postal code using 3 to 6 digits.' if language == 'en' else '請輸入 3 至 6 位數字郵遞區號。'
        )
        self.fields['delivery_note'].help_text = (
            'For example: call on arrival or leave with the front desk.'
            if language == 'en' else '例如：抵達時請先電話聯絡，或交由管理室代收。'
        )
        self.fields['location_type'].required = False
        if language == 'en':
            self.fields['location_type'].choices = [
                (CustomerAddress.LocationType.HOME, 'Home'),
                (CustomerAddress.LocationType.OFFICE, 'Office / work'),
                (CustomerAddress.LocationType.BUILDING, 'Building / apartment'),
            ]

    def clean_location_type(self):
        return self.cleaned_data.get('location_type') or (
            self.instance.location_type if self.instance and self.instance.location_type
            else CustomerAddress.LocationType.HOME
        )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('city') and not cleaned.get('district'):
            self.add_error('district', 'Choose a district or township.' if self.language == 'en' else '請選擇鄉鎮市區。')
        code = postal_code_for(cleaned.get('city'), cleaned.get('district'))
        if code and not (cleaned.get('postal_code') or '').startswith(code):
            cleaned['postal_code'] = code
        return cleaned


class ProductReviewForm(forms.Form):
    order = forms.ModelChoiceField(queryset=Order.objects.none())
    rating = forms.TypedChoiceField(choices=[(n, str(n)) for n in range(1, 6)], coerce=int)
    comment = forms.CharField(max_length=1000, required=False, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, language='zh-hant', user=None, product=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user and user.is_authenticated and product:
            reviewed_orders = ProductReview.objects.filter(
                user=user, product=product, order__isnull=False,
            ).values('order_id')
            self.fields['order'].queryset = Order.objects.filter(
                customer=user, status=Order.Status.COMPLETED, items__product=product,
            ).exclude(pk__in=reviewed_orders).distinct()
        self.fields['order'].label = 'Completed order' if language == 'en' else '已完成訂單'
        self.fields['order'].empty_label = 'Choose an order' if language == 'en' else '請選擇訂單'
        self.fields['order'].label_from_instance = lambda order: (
            f'{order.order_number} · {order.created_at:%Y-%m-%d}'
        )
        self.fields['rating'].label = 'Rating (1–5)' if language == 'en' else '評分（1–5）'
        self.fields['comment'].label = 'Review (optional)' if language == 'en' else '評論（選填）'
