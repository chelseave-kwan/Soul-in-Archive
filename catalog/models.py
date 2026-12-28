from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.core.validators import RegexValidator
from django.db import models
from django.conf import settings
from django.db.models import Q
import uuid
import math


def validate_product_image_size(image):
    """Keep each uploaded product image at or below 8 MB."""
    if image.size > 8 * 1024 * 1024:
        raise ValidationError('Image files must be 8 MB or smaller. / 圖片檔案需小於或等於 8 MB。')


def allowed_store_image_extensions():
    return FileExtensionValidator(
        ['jpg', 'jpeg', 'png', 'webp'],
        message='Use a JPG, PNG, or WebP image. / 請使用 JPG、PNG 或 WebP 圖片。',
    )


def validate_homepage_video_size(video):
    if video.size > 50 * 1024 * 1024:
        raise ValidationError('Video files must be 50 MB or smaller. / 影片檔案需小於或等於 50 MB。')


def validate_homepage_cta_destination(value):
    parsed = urlparse(value)
    if (value.startswith('/') and not value.startswith('//')) or (parsed.scheme == 'https' and parsed.netloc):
        return
    raise ValidationError('Use a store-relative path or an HTTPS link. / 請使用商店站內路徑或 HTTPS 網址。')


class Category(models.Model):
    name_zh = models.CharField('名稱 Name (繁體中文)', max_length=100)
    name_en = models.CharField('名稱 Name (English)', max_length=100)
    slug = models.SlugField('網址代稱 Slug', unique=True, help_text='Use English letters and hyphens, for example: tops / 使用英文與連字號，例如 tops')
    description_zh = models.TextField('分類介紹 Description (繁體中文)', blank=True)
    description_en = models.TextField('分類介紹 Description (English)', blank=True)
    is_active = models.BooleanField('顯示分類 Show category', default=True)
    sort_order = models.PositiveIntegerField('顯示順序 Display order', default=0)
    created_at = models.DateTimeField('建立時間 Created', auto_now_add=True)

    class Meta:
        ordering = ['sort_order', 'name_en']
        verbose_name = '商品分類 Category'
        verbose_name_plural = '商品分類 Categories'

    def __str__(self):
        return f'{self.name_zh} / {self.name_en}'


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products', verbose_name='商品分類 Category')
    name_zh = models.CharField('商品名稱 Product name (繁體中文)', max_length=200)
    name_en = models.CharField('商品名稱 Product name (English)', max_length=200)
    slug = models.SlugField('網址代稱 Slug', unique=True)
    description_zh = models.TextField('商品介紹 Description (繁體中文)', blank=True)
    description_en = models.TextField('商品介紹 Description (English)', blank=True)
    material_zh = models.CharField('材質／布料 Material (ZH)', max_length=300, blank=True)
    material_en = models.CharField('材質／布料 Material (EN)', max_length=300, blank=True)
    photo_source_zh = models.CharField('照片來源 Photo source (ZH)', max_length=300, blank=True)
    photo_source_en = models.CharField('照片來源 Photo source (EN)', max_length=300, blank=True)
    fit_notes_zh = models.TextField('版型說明 Fit notes (ZH)', blank=True)
    fit_notes_en = models.TextField('版型說明 Fit notes (EN)', blank=True)
    sku = models.CharField('商品編號 SKU', max_length=50, unique=True)
    price = models.DecimalField('價格 Price', max_digits=10, decimal_places=2)
    sale_price = models.DecimalField('特價 Sale price', max_digits=10, decimal_places=2, null=True, blank=True)
    stock_quantity = models.PositiveIntegerField('庫存 Stock quantity', default=0)
    sizes = models.CharField('尺寸 Sizes (comma separated)', max_length=200, blank=True, help_text='例如 / Example: S, M, L')
    colors = models.CharField('顏色 Colors (comma separated)', max_length=200, blank=True, help_text='例如 / Example: 奶油白, 黑色')
    is_active = models.BooleanField('上架中 Active', default=True)
    is_featured = models.BooleanField('首頁精選 Featured', default=False)
    is_new_arrival = models.BooleanField('新品 New arrival', default=False)
    created_at = models.DateTimeField('建立時間 Created', auto_now_add=True)
    updated_at = models.DateTimeField('最後更新 Updated', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '商品 Product'
        verbose_name_plural = '商品 Products'

    def __str__(self):
        return f'{self.name_zh} / {self.name_en}'


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images', verbose_name='商品 Product')
    image = models.ImageField(
        '商品圖片 Product image',
        upload_to='products/%Y/%m/',
        validators=[allowed_store_image_extensions(), validate_product_image_size],
    )
    alt_text_zh = models.CharField('圖片說明 Image description (繁體中文)', max_length=200, blank=True)
    alt_text_en = models.CharField('圖片說明 Image description (English)', max_length=200, blank=True)
    sort_order = models.PositiveIntegerField('顯示順序 Display order', default=0)

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = '商品圖片 Product image'
        verbose_name_plural = '商品圖片 Product images'

    def __str__(self):
        return f'{self.product.name_en} image {self.sort_order + 1}'


class StoreSettings(models.Model):
    class HolidayTheme(models.TextChoices):
        NONE = 'none', '無 / None'
        CHRISTMAS = 'christmas', '聖誕節 / Christmas'

    holiday_theme = models.CharField(
        '節日主題 / Holiday theme', max_length=20, choices=HolidayTheme.choices, default=HolidayTheme.NONE,
    )
    background_image = models.ImageField(
        '背景圖片 / Background image', upload_to='store/backgrounds/', blank=True,
        validators=[allowed_store_image_extensions(), validate_product_image_size],
    )
    background_opacity = models.FloatField(
        '背景透明度 / Background opacity', default=0.08,
        help_text='Clamped to 0.0–0.25. / 數值限制在 0.0 至 0.25。',
    )
    promo_alert_enabled = models.BooleanField('啟用優惠通知 / Enable promotion alert', default=False)
    promo_alert_zh = models.CharField('優惠通知（繁中）/ Promotion (ZH)', max_length=200, blank=True)
    promo_alert_en = models.CharField('優惠通知（英文）/ Promotion (EN)', max_length=200, blank=True)
    store_name = models.CharField('商店名稱 Store name', max_length=120, default='Soul in Archive')
    logo = models.ImageField(
        '商店標誌 Store logo', upload_to='store/', blank=True,
        validators=[allowed_store_image_extensions(), validate_product_image_size],
        help_text='JPG, PNG, or WebP; up to 8 MB. / JPG、PNG 或 WebP，檔案上限 8 MB。',
    )
    use_uploaded_logo = models.BooleanField(
        'Use uploaded logo / 使用上傳的標誌', default=False,
        help_text='By default the storefront uses its built-in Soul in Archive wordmark and symbol. Turn this on to use the uploaded logo instead. / 預設使用網站內建標誌；開啟後改用上傳圖片。',
    )
    store_description_zh = models.TextField('商店介紹（繁體中文）Store description (Traditional Chinese)', blank=True)
    store_description_en = models.TextField('商店介紹（英文）Store description (English)', blank=True)
    contact_email = models.EmailField('聯絡電子郵件 Contact email', blank=True)
    contact_phone = models.CharField('聯絡電話 Contact phone', max_length=40, blank=True)
    contact_address_zh = models.TextField('聯絡地址（繁體中文）Contact address (Traditional Chinese)', blank=True)
    contact_address_en = models.TextField('聯絡地址（英文）Contact address (English)', blank=True)
    primary_color = models.CharField(
        '主要顏色 Primary color', max_length=7, default='#aa7778',
        validators=[RegexValidator(r'^#[0-9A-Fa-f]{6}$', 'Enter a hex color such as #aa7778. / 請輸入十六進位顏色，例如 #aa7778。')],
        help_text='Choose a color or enter a #RRGGBB value. / 選擇顏色或輸入 #RRGGBB 格式。',
    )
    accent_color = models.CharField(
        '輔助顏色 Accent color', max_length=7, default='#f1e3df',
        validators=[RegexValidator(r'^#[0-9A-Fa-f]{6}$', 'Enter a hex color such as #f1e3df. / 請輸入十六進位顏色，例如 #f1e3df。')],
        help_text='Choose a color or enter a #RRGGBB value. / 選擇顏色或輸入 #RRGGBB 格式。',
    )
    homepage_banner = models.ImageField(
        '首頁主視覺 Home banner', upload_to='store/', blank=True,
        validators=[allowed_store_image_extensions(), validate_product_image_size],
        help_text='JPG, PNG, or WebP; up to 8 MB. A wide landscape image works best. / JPG、PNG 或 WebP，檔案上限 8 MB；建議使用橫式圖片。',
    )
    homepage_video_enabled = models.BooleanField(
        'Enable homepage video / 啟用首頁影片', default=False,
        help_text='Only enable after uploading an MP4 or WebM video. The banner image above is its poster and fallback. / 上傳 MP4 或 WebM 後再啟用；上方圖片會作為影片封面與備用畫面。',
    )
    homepage_video = models.FileField(
        'Homepage video / 首頁影片', upload_to='store/video/', blank=True,
        validators=[FileExtensionValidator(['mp4', 'webm']), validate_homepage_video_size],
        help_text='MP4 (H.264) recommended, or WebM; maximum 50 MB. Use a short, wide fashion video. / 建議 MP4（H.264）或 WebM，最大 50 MB，請使用短版橫式影片。',
    )
    banner_title_zh = models.CharField('主視覺標題（繁體中文）Banner title (Traditional Chinese)', max_length=200, blank=True)
    banner_title_en = models.CharField('主視覺標題（英文）Banner title (English)', max_length=200, blank=True)
    banner_subtitle_zh = models.CharField('主視覺副標題（繁體中文）Banner subtitle (Traditional Chinese)', max_length=300, blank=True)
    banner_subtitle_en = models.CharField('主視覺副標題（英文）Banner subtitle (English)', max_length=300, blank=True)
    banner_cta_text_zh = models.CharField('按鈕文字（繁體中文）CTA text (Traditional Chinese)', max_length=60, blank=True)
    banner_cta_text_en = models.CharField('按鈕文字（英文）CTA text (English)', max_length=60, blank=True)
    banner_cta_url = models.CharField(
        '按鈕目的地 CTA destination', max_length=300, default='/products/',
        validators=[validate_homepage_cta_destination],
        help_text='Use a path such as /products/ or a secure HTTPS link. / 請使用例如 /products/ 的站內路徑或 HTTPS 網址。',
    )
    updated_at = models.DateTimeField('最後更新 Updated', auto_now=True)

    def clean(self):
        super().clean()
        if self.homepage_video_enabled and self.homepage_video and not self.homepage_banner:
            raise ValidationError({'homepage_banner': '影片需設定封面圖片。 / A poster image is required for video.'})

    class Meta:
        verbose_name = '商店設定 Store settings'
        verbose_name_plural = '商店設定 Store settings'

    def save(self, *args, **kwargs):
        self.pk = 1
        opacity = float(self.background_opacity)
        self.background_opacity = max(0.0, min(0.25, opacity)) if math.isfinite(opacity) else 0.08
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Store settings cannot be deleted. / 商店設定不可刪除。')

    def __str__(self):
        return self.store_name


class MascotSettings(models.Model):
    """One admin-managed mascot that can be shown throughout the storefront."""

    class Position(models.TextChoices):
        BOTTOM_LEFT = 'bottom_left', 'Bottom left / 左下'
        BOTTOM_RIGHT = 'bottom_right', 'Bottom right / 右下'

    image = models.ImageField(
        'Mascot image / 吉祥物圖片', upload_to='store/mascots/', blank=True,
        validators=[allowed_store_image_extensions(), validate_product_image_size],
        help_text='JPG, PNG, or WebP, up to 8 MB. Upload an image before enabling it. / JPG、PNG 或 WebP，最大 8 MB。啟用前請先上傳圖片。',
    )
    intro_enabled = models.BooleanField('顯示角色團體介紹 / Show group introduction', default=False)
    group_photo = models.ImageField(
        '角色團體照片 / Group photo', upload_to='store/mascots/group/', blank=True,
        validators=[allowed_store_image_extensions(), validate_product_image_size],
    )
    intro_zh = models.TextField('團體介紹（繁中）/ Group introduction (ZH)', blank=True)
    intro_en = models.TextField('團體介紹（英文）/ Group introduction (EN)', blank=True)
    message_zh = models.CharField('提示文字（繁體中文）Tooltip (Traditional Chinese)', max_length=140, blank=True)
    message_en = models.CharField('提示文字（英文）Tooltip (English)', max_length=140, blank=True)
    position = models.CharField('顯示位置 Position', max_length=20, choices=Position.choices, default=Position.BOTTOM_RIGHT)
    is_active = models.BooleanField('顯示吉祥物 Show mascot', default=False)
    updated_at = models.DateTimeField('最後更新 Updated', auto_now=True)

    class Meta:
        verbose_name = '吉祥物設定 Mascot settings'
        verbose_name_plural = '吉祥物設定 Mascot settings'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Mascot settings cannot be deleted. / 吉祥物設定不可刪除。')

    def __str__(self):
        return 'Store mascot / 商店吉祥物'


class MascotCharacter(models.Model):
    class Identity(models.TextChoices):
        RUE = 'rue', 'Rue · Rabbit / 兔'
        MIMI = 'mimi', 'Mimi · Cat / 貓'
        NOA = 'noa', 'Noa · Bear / 熊'

    class Position(models.TextChoices):
        INLINE = 'inline', 'Page illustrations only / 僅頁面插圖'
        BOTTOM_LEFT = 'bottom_left', 'Floating bottom left / 浮動左下'
        BOTTOM_RIGHT = 'bottom_right', 'Floating bottom right / 浮動右下'

    identity = models.CharField(max_length=10, choices=Identity.choices, unique=True)
    display_name = models.CharField('顯示名稱 Display name', max_length=60, blank=True)
    image = models.ImageField(
        '自訂圖片 Custom image', upload_to='store/mascots/characters/', blank=True,
        validators=[allowed_store_image_extensions(), validate_product_image_size],
    )
    message_zh = models.CharField('提示文字 Tooltip (繁體中文)', max_length=140, blank=True)
    message_en = models.CharField('提示文字 Tooltip (English)', max_length=140, blank=True)
    position = models.CharField(max_length=20, choices=Position.choices, default=Position.INLINE)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['identity']
        verbose_name = '品牌角色 Mascot character'
        verbose_name_plural = '品牌角色 Mascot characters'

    def __str__(self):
        return self.display_name or self.get_identity_display()

    @property
    def name(self):
        return self.display_name or self.identity.title()

    @property
    def default_image(self):
        return {
            'rue': 'images/mascots/cropped/noa_waiting.png',
            'mimi': 'images/mascots/cropped/mimi_looking_curious.png',
            'noa': 'images/mascots/cropped/rue_sitting.png',
        }[self.identity]


class FooterSettings(models.Model):
    """Editable shared footer copy and store contact details."""

    intro_zh = models.TextField('頁尾介紹（繁體中文）Footer introduction (Traditional Chinese)', blank=True)
    intro_en = models.TextField('頁尾介紹（英文）Footer introduction (English)', blank=True)
    contact_email = models.EmailField('聯絡電子郵件 Contact email', blank=True)
    contact_phone = models.CharField('聯絡電話 Contact phone', max_length=40, blank=True)
    contact_address_zh = models.TextField('聯絡地址（繁體中文）Contact address (Traditional Chinese)', blank=True)
    contact_address_en = models.TextField('聯絡地址（英文）Contact address (English)', blank=True)
    hours_zh = models.CharField('營業時間（繁體中文）Hours (Traditional Chinese)', max_length=200, blank=True)
    hours_en = models.CharField('營業時間（英文）Hours (English)', max_length=200, blank=True)
    copyright_zh = models.CharField('版權文字（繁體中文）Copyright (Traditional Chinese)', max_length=200, blank=True)
    copyright_en = models.CharField('版權文字（英文）Copyright (English)', max_length=200, blank=True)
    disclaimer_zh = models.TextField('付款／示範說明（繁體中文）Disclaimer (Traditional Chinese)', blank=True)
    disclaimer_en = models.TextField('付款／示範說明（英文）Disclaimer (English)', blank=True)
    updated_at = models.DateTimeField('最後更新 Updated', auto_now=True)

    class Meta:
        verbose_name = '頁尾設定 Footer settings'
        verbose_name_plural = '頁尾設定 Footer settings'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Footer settings cannot be deleted. / 頁尾設定不可刪除。')

    def __str__(self):
        return 'Store footer / 商店頁尾'


class FooterLinkGroup(models.Model):
    footer = models.ForeignKey(FooterSettings, on_delete=models.CASCADE, related_name='link_groups', verbose_name='頁尾設定 Footer settings')
    title_zh = models.CharField('連結群組標題（繁體中文）Group title (Traditional Chinese)', max_length=100)
    title_en = models.CharField('連結群組標題（英文）Group title (English)', max_length=100)
    sort_order = models.PositiveIntegerField('顯示順序 Display order', default=0)
    is_active = models.BooleanField('顯示群組 Show group', default=True)

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = '頁尾連結群組 Footer link group'
        verbose_name_plural = '頁尾連結群組 Footer link groups'

    def __str__(self):
        return f'{self.title_zh} / {self.title_en}'


class FooterLink(models.Model):
    group = models.ForeignKey(FooterLinkGroup, on_delete=models.CASCADE, related_name='links', verbose_name='連結群組 Link group')
    label_zh = models.CharField('連結文字（繁體中文）Link label (Traditional Chinese)', max_length=100)
    label_en = models.CharField('連結文字（英文）Link label (English)', max_length=100)
    destination = models.CharField(
        '連結目的地 Destination', max_length=300, validators=[validate_homepage_cta_destination],
        help_text='Use an internal path such as /products/ or an HTTPS address. / 使用站內路徑（如 /products/）或 HTTPS 網址。',
    )
    sort_order = models.PositiveIntegerField('顯示順序 Display order', default=0)
    is_active = models.BooleanField('顯示連結 Show link', default=True)

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = '頁尾連結 Footer link'
        verbose_name_plural = '頁尾連結 Footer links'

    def __str__(self):
        return f'{self.label_zh} / {self.label_en}'


class CustomerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='customer_profile')
    display_name = models.CharField('顯示名稱 Display name', max_length=150, blank=True)
    phone = models.CharField('電話 Phone', max_length=30, blank=True)
    profile_image = models.ImageField(
        '個人頭像 Profile picture', upload_to='customers/%Y/%m/', blank=True,
        validators=[allowed_store_image_extensions(), validate_product_image_size],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or self.user.get_username()


class CustomerAddress(models.Model):
    class LocationType(models.TextChoices):
        HOME = 'home', '住家 / Home'
        OFFICE = 'office', '辦公室／工作地點 / Office or work'
        BUILDING = 'building', '大樓／公寓 / Building or apartment'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='shipping_addresses')
    recipient_name = models.CharField('收件人 Recipient', max_length=150)
    phone = models.CharField('電話 Phone', max_length=30)
    postal_code = models.CharField('郵遞區號 Postal code', max_length=12, blank=True)
    city = models.CharField('縣市 City', max_length=100)
    district = models.CharField('區 District', max_length=100, blank=True)
    street_address = models.CharField('地址 Street address', max_length=300)
    location_type = models.CharField('地點類型 Location type', max_length=20, choices=LocationType.choices, default=LocationType.HOME)
    delivery_note = models.CharField('配送備註 Delivery note', max_length=240, blank=True)
    is_default = models.BooleanField('預設地址 Default address', default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Customer address'
        verbose_name_plural = 'Customer addresses'
        ordering = ['-is_default', '-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user'], condition=Q(is_default=True), name='one_default_shipping_address_per_user'
            ),
        ]

    @property
    def formatted_address(self):
        parts = [self.postal_code, self.city, self.district, self.street_address]
        return ' '.join(part for part in parts if part)

    def __str__(self):
        return f'{self.recipient_name} — {self.formatted_address}'


class Voucher(models.Model):
    class DiscountType(models.TextChoices):
        FIXED = 'fixed', '固定金額 / Fixed (NT$)'
        PERCENT = 'percent', '百分比 / Percent (%)'
    code = models.CharField('折扣碼 / Code', max_length=40, unique=True)
    discount_type = models.CharField(
        '折扣類型 / Discount type',
        max_length=10,
        choices=DiscountType.choices,
        default=DiscountType.FIXED,
    )
    amount = models.DecimalField('折抵金額 / Discount (NT$ or %)', max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    minimum_subtotal = models.DecimalField('最低商品小計 / Minimum subtotal', max_digits=10, decimal_places=2, default=Decimal('0'), validators=[MinValueValidator(0)])
    is_active = models.BooleanField('啟用 / Active', default=True)
    starts_at = models.DateTimeField('開始時間 / Starts at', null=True, blank=True)
    expires_at = models.DateTimeField('到期時間 / Expires at', null=True, blank=True)

    class Meta:
        verbose_name = '折價券 Voucher'
        verbose_name_plural = '折價券 Vouchers'

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        self.code = self.code.strip().upper()
        if self.starts_at and self.expires_at and self.expires_at <= self.starts_at:
            raise ValidationError({'expires_at': '到期時間需晚於開始時間。 / Expiry must be after start time.'})

    def discount_for(self, subtotal, now):
        not_started = self.starts_at and now < self.starts_at
        expired = self.expires_at and self.expires_at <= now
        if not self.is_active or not_started or expired or subtotal < self.minimum_subtotal or subtotal <= 0:
            return Decimal('0.00')
        value = max(self.amount, Decimal('0.00'))
        if self.discount_type == self.DiscountType.PERCENT:
            pct = min(value, Decimal('100.00'))
            discount = subtotal * pct / Decimal('100')
        else:
            discount = value
        return min(discount, subtotal).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def __str__(self):
        return self.code


class ProductReview(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='product_reviews')
    order = models.ForeignKey(
        'Order', on_delete=models.SET_NULL, null=True, blank=True, related_name='product_reviews',
        verbose_name='購買訂單 / Purchase order',
    )
    rating = models.PositiveSmallIntegerField('評分 / Rating', choices=[(n, str(n)) for n in range(1, 6)])
    comment = models.TextField('評論 / Review', max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['product', 'user', 'order'], name='one_review_per_product_user_order'),
        ]
        verbose_name = '商品評論 Product review'
        verbose_name_plural = '商品評論 Product reviews'


class Order(models.Model):
    FREE_SHIPPING_THRESHOLD = Decimal('2000.00')
    HOME_DELIVERY_FEE = Decimal('100.00')
    CONVENIENCE_STORE_FEE = Decimal('60.00')

    class Status(models.TextChoices):
        PENDING = 'pending', '待處理 / Pending'
        PROCESSING = 'processing', '準備中 / Processing'
        SHIPPED = 'shipped', '已寄出 / Shipped'
        COMPLETED = 'completed', '已完成 / Completed'
        CANCELLED = 'cancelled', '已取消 / Cancelled'

    class PaymentStatus(models.TextChoices):
        UNPAID = 'unpaid', '待付款 / Unpaid'
        FAILED = 'failed', '付款失敗 / Failed'
        PAID = 'paid', '已付款 / Paid'
        REFUNDED = 'refunded', '已退款 / Refunded'

    class ShippingMethod(models.TextChoices):
        HOME_DELIVERY = 'home_delivery', '宅配 / Home delivery'
        CONVENIENCE_STORE = 'convenience_store', '超商取貨 / Convenience store pickup'

    order_number = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, verbose_name='訂單編號')
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='store_orders', verbose_name='顧客帳戶 Customer account',
    )
    customer_name = models.CharField('顧客姓名 Customer name', max_length=150)
    email = models.EmailField('電子郵件 Email')
    phone = models.CharField('電話 Phone', max_length=30)
    shipping_address = models.TextField('收件地址 Shipping address')
    shipping_method = models.CharField(
        '配送方式 Shipping method', max_length=30, choices=ShippingMethod.choices, blank=True, default=''
    )
    shipping_postal_code = models.CharField('收件郵遞區號 Shipping postal code', max_length=12, blank=True)
    shipping_city = models.CharField('收件縣市 Shipping city/county', max_length=100, blank=True)
    shipping_district = models.CharField('收件區域 Shipping district', max_length=100, blank=True)
    shipping_street_address = models.CharField('收件街道地址 Shipping street address', max_length=300, blank=True)
    shipping_location_type = models.CharField('收件地點類型 Shipping location type', max_length=20, choices=CustomerAddress.LocationType.choices, blank=True)
    shipping_delivery_note = models.CharField('配送備註 Delivery note', max_length=240, blank=True)
    shipping_carrier = models.CharField('物流業者 Shipping carrier', max_length=100, blank=True)
    tracking_number = models.CharField('貨運追蹤號碼 Tracking number', max_length=200, blank=True)
    shipped_at = models.DateTimeField('寄出時間 Shipped at', null=True, blank=True)
    shipping_fee = models.DecimalField('運費 Shipping fee', max_digits=8, decimal_places=2, default=Decimal('0.00'))
    subtotal = models.DecimalField('商品小計 Subtotal', max_digits=10, decimal_places=2)
    voucher = models.ForeignKey(Voucher, null=True, blank=True, on_delete=models.SET_NULL, related_name='orders')
    voucher_code = models.CharField('折扣碼快照 Voucher code', max_length=40, blank=True)
    discount_amount = models.DecimalField('折抵金額 Discount', max_digits=10, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField('訂單狀態 Order status', max_length=20, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField('付款狀態 Payment status', max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    created_at = models.DateTimeField('下單時間 Created', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '訂單 Order'
        verbose_name_plural = '訂單 Orders'

    def __str__(self):
        return f'Order {str(self.order_number)[:8].upper()}'

    @classmethod
    def calculate_shipping_fee(cls, method, subtotal):
        """Return the prototype delivery fee; the server always calculates this value."""
        if subtotal >= cls.FREE_SHIPPING_THRESHOLD:
            return Decimal('0.00')
        return {
            cls.ShippingMethod.HOME_DELIVERY: cls.HOME_DELIVERY_FEE,
            cls.ShippingMethod.CONVENIENCE_STORE: cls.CONVENIENCE_STORE_FEE,
        }.get(method, Decimal('0.00'))

    @property
    def total_amount(self):
        return self.subtotal + self.shipping_fee - self.discount_amount


class Payment(models.Model):
    class Provider(models.TextChoices):
        SIMULATED = 'simulated', '模擬付款 / Simulated'

    class Method(models.TextChoices):
        CREDIT_CARD = 'credit_card', '信用卡 / Credit card'
        ATM_TRANSFER = 'atm_transfer', 'ATM 轉帳 / ATM transfer'
        CONVENIENCE_STORE = 'convenience_store', '超商代碼 / Convenience store code'

    class Status(models.TextChoices):
        PENDING = 'pending', '待付款 / Pending'
        PAID = 'paid', '已付款 / Paid'
        FAILED = 'failed', '付款失敗 / Failed'
        REFUNDED = 'refunded', '已退款 / Refunded'

    class SimulatedStore(models.TextChoices):
        SEVEN_ELEVEN = 'seven_eleven', '7-Eleven / 7-ELEVEN'
        FAMILY_MART = 'family_mart', 'FamilyMart / 全家'
        HI_LIFE = 'hi_life', 'Hi-Life / 萊爾富'
        OK_MART = 'ok_mart', 'OK mart / OK 超商'

    class SimulatedBank(models.TextChoices):
        TAIWAN_BANK = '004', '004 · Bank of Taiwan / 臺灣銀行'
        CATHAY_BANK = '013', '013 · Cathay United Bank / 國泰世華銀行'
        CTBC_BANK = '822', '822 · CTBC Bank / 中國信託銀行'

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name='payments', verbose_name='訂單 Order')
    provider = models.CharField('付款服務 Provider', max_length=30, choices=Provider.choices, default=Provider.SIMULATED)
    method = models.CharField('付款方式 Method', max_length=30, choices=Method.choices)
    transaction_id = models.UUIDField('交易識別碼 Transaction ID', default=uuid.uuid4, unique=True, editable=False)
    idempotency_key = models.UUIDField('防重複識別碼 Idempotency key', default=uuid.uuid4, unique=True, editable=False)
    amount = models.DecimalField('付款金額 Amount', max_digits=10, decimal_places=2)
    status = models.CharField('付款狀態 Payment status', max_length=20, choices=Status.choices, default=Status.PENDING)
    simulated_store = models.CharField('模擬超商 Simulated store', max_length=24, choices=SimulatedStore.choices, blank=True)
    simulated_bank_code = models.CharField('模擬銀行代碼 Simulated bank code', max_length=3, choices=SimulatedBank.choices, blank=True)
    simulation_reference = models.CharField('模擬繳費／虛擬帳號 Demo payment / virtual account number', max_length=20, blank=True)
    simulation_due_at = models.DateTimeField('模擬繳費期限 Demo payment due date', null=True, blank=True)
    created_at = models.DateTimeField('建立時間 Created', auto_now_add=True)
    updated_at = models.DateTimeField('更新時間 Updated', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['order'], condition=Q(status='pending'), name='one_pending_payment_per_order'
            ),
        ]
        verbose_name = '付款紀錄 Payment'
        verbose_name_plural = '付款紀錄 Payments'

    def __str__(self):
        return f'{self.get_provider_display()} · {str(self.transaction_id)[:8].upper()}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items', verbose_name='訂單 Order')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, related_name='order_items', verbose_name='商品 Product')
    product_name_zh = models.CharField('商品名稱 Product name (繁體中文快照)', max_length=200)
    product_name_en = models.CharField('商品名稱 Product name (English snapshot)', max_length=200)
    sku = models.CharField('商品編號 SKU snapshot', max_length=50)
    size = models.CharField('尺寸 Size', max_length=100, blank=True)
    color = models.CharField('顏色 Color', max_length=100, blank=True)
    unit_price = models.DecimalField('下單時單價 Unit price', max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField('數量 Quantity')

    class Meta:
        verbose_name = '訂單商品 Order item'
        verbose_name_plural = '訂單商品 Order items'

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f'{self.product_name_en} × {self.quantity}'
