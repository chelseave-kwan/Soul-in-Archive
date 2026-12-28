import csv

from django.contrib import admin
from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Sum
from django.http import HttpResponse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import (
    Category, CustomerAddress, CustomerProfile, FooterLink, FooterLinkGroup, FooterSettings,
    MascotCharacter, MascotSettings, Order, OrderItem, Payment, Product, ProductImage, ProductReview, StoreSettings, Voucher,
)

admin.site.site_header = 'Soul in Archive | Admin / 管理後台'
admin.site.site_title = 'Soul in Archive Admin / 管理後台'
admin.site.index_title = 'Store overview / 商店總覽'
admin.site.index_template = 'admin/dashboard.html'
admin.site.index_template = 'admin/dashboard.html'

CustomerAddress._meta.verbose_name_plural = 'Customer addresses'

@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'user', 'phone', 'created_at')
    fields = ('user', 'display_name', 'phone', 'profile_image', 'created_at', 'updated_at')
    search_fields = ('display_name', 'user__username', 'user__email', 'phone')
    readonly_fields = ('created_at', 'updated_at')
    list_select_related = ('user',)


@admin.register(CustomerAddress)
class CustomerAddressAdmin(admin.ModelAdmin):
    list_display = ('recipient_name', 'user', 'city', 'district', 'location_type', 'is_default', 'created_at')
    list_filter = ('city', 'is_default')
    search_fields = ('recipient_name', 'user__username', 'user__email', 'phone', 'street_address')
    readonly_fields = ('created_at',)
    list_select_related = ('user',)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name_zh', 'name_en', 'slug', 'is_active', 'sort_order')
    list_editable = ('is_active', 'sort_order')
    list_filter = ('is_active',)
    search_fields = ('name_zh', 'name_en', 'slug')
    prepopulated_fields = {'slug': ('name_en',)}


@admin.register(StoreSettings)
class StoreSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        (_('Store identity / 商店資訊'), {
            'fields': ('store_name', 'logo', 'use_uploaded_logo', 'store_description_zh', 'store_description_en'),
        }),
        (_('Contact information / 聯絡資訊'), {
            'fields': ('contact_email', 'contact_phone', 'contact_address_zh', 'contact_address_en'),
        }),
        (_('Homepage banner / 首頁主視覺'), {
            'fields': (
                'homepage_banner', 'homepage_video_enabled', 'homepage_video',
                'banner_title_zh', 'banner_title_en', 'banner_subtitle_zh', 'banner_subtitle_en',
                'banner_cta_text_zh', 'banner_cta_text_en', 'banner_cta_url',
            ),
        }),
        (_('Website colors / 網站顏色'), {
            'fields': ('primary_color', 'accent_color', 'holiday_theme', 'background_image', 'background_opacity'),
        }),
        (_('Promotion notification / 優惠通知'), {
            'fields': ('promo_alert_enabled', 'promo_alert_zh', 'promo_alert_en'),
        }),
        (_('Updated / 最後更新'), {'fields': ('updated_at',)}),
    )
    readonly_fields = ('updated_at',)
    list_display = ('store_name', 'updated_at')

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name in {'primary_color', 'accent_color'}:
            kwargs['widget'] = forms.TextInput(attrs={'type': 'color'})
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    def has_add_permission(self, request):
        return not StoreSettings.objects.filter(pk=1).exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).filter(pk=1)


@admin.register(MascotCharacter)
class MascotCharacterAdmin(admin.ModelAdmin):
    list_display = ('identity', 'display_name', 'is_active', 'position')
    list_editable = ('is_active', 'position')
    fields = ('identity', 'display_name', 'image', 'message_zh', 'message_en', 'position', 'is_active')

    def get_readonly_fields(self, request, obj=None):
        return ('identity',) if obj else ()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MascotSettings)
class MascotSettingsAdmin(admin.ModelAdmin):
    fields = (
        'intro_enabled', 'group_photo', 'intro_zh', 'intro_en',
        'image', 'message_zh', 'message_en', 'position', 'is_active', 'updated_at',
    )
    readonly_fields = ('updated_at',)
    list_display = ('is_active', 'position', 'updated_at')

    def has_add_permission(self, request):
        return not MascotSettings.objects.filter(pk=1).exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).filter(pk=1)


class FooterLinkInline(admin.TabularInline):
    model = FooterLink
    extra = 1
    fields = ('label_zh', 'label_en', 'destination', 'sort_order', 'is_active')


@admin.register(FooterLinkGroup)
class FooterLinkGroupAdmin(admin.ModelAdmin):
    list_display = ('title_zh', 'title_en', 'sort_order', 'is_active')
    list_editable = ('sort_order', 'is_active')
    ordering = ('sort_order', 'id')
    inlines = (FooterLinkInline,)


@admin.register(FooterSettings)
class FooterSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        (_('Footer introduction / 頁尾介紹'), {'fields': ('intro_zh', 'intro_en')}),
        (_('Contact information / 聯絡資訊'), {
            'fields': ('contact_email', 'contact_phone', 'contact_address_zh', 'contact_address_en', 'hours_zh', 'hours_en'),
        }),
        (_('Copyright and disclaimer / 版權與說明'), {
            'fields': ('copyright_zh', 'copyright_en', 'disclaimer_zh', 'disclaimer_en'),
        }),
        (_('Updated / 最後更新'), {'fields': ('updated_at',)}),
    )
    readonly_fields = ('updated_at',)
    list_display = ('__str__', 'updated_at')

    def has_add_permission(self, request):
        return not FooterSettings.objects.filter(pk=1).exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).filter(pk=1)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    fieldsets = (
        (_('Product details / 商品資訊'), {
            'fields': ('category', 'name_zh', 'name_en', 'slug', 'sku', 'description_zh', 'description_en'),
        }),
        (_('Product specifications / 商品規格'), {
            'fields': ('material_zh', 'material_en', 'photo_source_zh', 'photo_source_en', 'fit_notes_zh', 'fit_notes_en'),
        }),
        (_('Price and inventory / 價格與庫存'), {
            'fields': ('price', 'sale_price', 'stock_quantity', 'sizes', 'colors'),
        }),
        (_('Storefront / 商店頁面設定'), {
            'fields': ('is_active', 'is_featured', 'is_new_arrival'),
        }),
        (_('Timestamps / 時間'), {
            'fields': ('created_at', 'updated_at'),
        }),
    )
    list_display = ('name_zh', 'name_en', 'category', 'price', 'sale_price', 'stock_quantity', 'is_active', 'is_featured', 'is_new_arrival')
    list_editable = ('price', 'stock_quantity', 'is_active', 'is_featured')
    list_filter = ('category', 'is_active', 'is_featured', 'is_new_arrival', 'created_at')
    search_fields = ('name_zh', 'name_en', 'sku', 'slug')
    prepopulated_fields = {'slug': ('name_en',)}
    readonly_fields = ('created_at', 'updated_at')
    list_select_related = ('category',)
    list_per_page = 25

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == 'is_active':
            kwargs['help_text'] = (
                'Checked products appear in the customer catalog; unchecked products stay hidden. '
                '/ 勾選後會顯示在顧客商品目錄；取消勾選則會隱藏。'
            )
        elif db_field.name == 'stock_quantity':
            kwargs['help_text'] = (
                'An active product with zero stock still appears as sold out, but cannot be purchased. '
                '/ 上架商品即使庫存為 0 仍會顯示為售完，但無法購買。'
            )
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    class ProductImageInline(admin.TabularInline):
        model = ProductImage
        extra = 1
        fields = ('image', 'alt_text_zh', 'alt_text_en', 'sort_order')

    inlines = [ProductImageInline]
    actions = ('publish_products', 'archive_products', 'feature_products')

    @admin.action(description='Publish selected products / 上架所選商品')
    def publish_products(self, request, queryset):
        queryset.update(is_active=True)

    @admin.action(description='Archive selected products / 將所選商品下架')
    def archive_products(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description='Feature selected products on the homepage / 設為首頁精選')
    def feature_products(self, request, queryset):
        queryset.update(is_featured=True)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ('product', 'product_name_zh', 'product_name_en', 'sku', 'size', 'color', 'unit_price', 'quantity')

    def has_add_permission(self, request, obj=None):
        return False


class OrderAdminForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = '__all__'

    def clean_status(self):
        new_status = self.cleaned_data['status']
        if self.instance.pk and self.instance.status == Order.Status.CANCELLED and new_status != Order.Status.CANCELLED:
            quantities = self.instance.items.values('product_id').annotate(total=Sum('quantity'))
            for item in quantities:
                if item['product_id'] and not Product.objects.filter(
                    pk=item['product_id'], stock_quantity__gte=item['total']
                ).exists():
                    raise ValidationError('There is not enough stock to reopen this cancelled order. / 庫存不足，無法重新開啟此訂單。')
        return new_status

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('status') == Order.Status.SHIPPED and not cleaned_data.get('tracking_number'):
            self.add_error(
                'tracking_number',
                'Add a tracking number before marking an order as shipped. / 將訂單標記為已寄出前，請先填寫追蹤號碼。',
            )
        return cleaned_data


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm
    actions = ('export_orders_csv',)
    list_display = ('order_number', 'customer', 'customer_name', 'email', 'total_amount', 'shipping_method', 'status', 'payment_status', 'created_at')
    list_filter = ('status', 'payment_status', 'created_at')
    search_fields = ('order_number', 'customer_name', 'email', 'phone')
    readonly_fields = (
        'order_number', 'customer', 'customer_name', 'email', 'phone', 'shipping_address',
        'shipping_postal_code', 'shipping_city', 'shipping_district', 'shipping_street_address',
        'shipping_location_type', 'shipping_delivery_note', 'shipping_method', 'shipping_fee',
        'subtotal', 'voucher_code', 'discount_amount', 'total_amount', 'payment_status', 'shipped_at', 'created_at',
    )
    fieldsets = (
        (_('Order information / 訂單資訊'), {
            'fields': ('order_number', 'customer', 'customer_name', 'email', 'phone', 'subtotal', 'voucher_code', 'discount_amount', 'total_amount', 'created_at'),
        }),
        (_('Shipping / 配送'), {
            'fields': (
                'shipping_method', 'shipping_fee', 'shipping_address', 'shipping_postal_code',
                'shipping_city', 'shipping_district', 'shipping_street_address',
                'shipping_location_type', 'shipping_delivery_note', 'shipping_carrier',
                'tracking_number', 'shipped_at',
            ),
        }),
        (_('Order and payment status / 訂單與付款狀態'), {
            'fields': ('status', 'payment_status'),
        }),
    )
    inlines = [OrderItemInline]
    list_select_related = ('customer',)

    def has_add_permission(self, request):
        return False

    @admin.action(description='Export selected orders as CSV / 匯出所選訂單')
    def export_orders_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="soul-in-archive-orders.csv"'
        response.write('\ufeff')
        writer = csv.writer(response)
        writer.writerow(('Order number', 'Customer', 'Status', 'Payment status', 'Shipping method', 'Total', 'Created date'))
        for order in queryset:
            writer.writerow((
                order.order_number, order.customer_name, order.get_status_display(),
                order.get_payment_status_display(), order.get_shipping_method_display(),
                order.total_amount, order.created_at.isoformat(),
            ))
        return response

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            old_status = Order.objects.select_for_update().get(pk=obj.pk).status if change else None
            if obj.status == Order.Status.SHIPPED and not obj.shipped_at:
                obj.shipped_at = timezone.now()
            super().save_model(request, obj, form, change)
            if old_status == obj.status:
                return
            if obj.status == Order.Status.CANCELLED:
                quantities = obj.items.values('product_id').annotate(total=Sum('quantity'))
                for item in quantities:
                    if item['product_id']:
                        Product.objects.filter(pk=item['product_id']).update(
                            stock_quantity=F('stock_quantity') + item['total']
                        )
            elif old_status == Order.Status.CANCELLED:
                quantities = obj.items.values('product_id').annotate(total=Sum('quantity'))
                for item in quantities:
                    if not item['product_id']:
                        continue
                    updated = Product.objects.filter(
                        pk=item['product_id'], stock_quantity__gte=item['total']
                    ).update(stock_quantity=F('stock_quantity') - item['total'])
                    if updated != 1:
                        raise ValidationError('There is not enough stock to reopen this cancelled order. / 庫存不足，無法重新開啟此訂單。')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'order', 'provider', 'method', 'amount', 'status', 'simulated_store', 'simulated_bank_code', 'created_at')
    list_filter = ('provider', 'method', 'status', 'created_at')
    search_fields = ('transaction_id', 'order__order_number', 'order__customer_name', 'order__email')
    readonly_fields = (
        'order', 'provider', 'method', 'transaction_id', 'idempotency_key', 'amount', 'status',
        'simulated_store', 'simulated_bank_code', 'simulation_reference', 'simulation_due_at',
        'created_at', 'updated_at',
    )
    fields = readonly_fields
    actions = ('simulate_refund',)
    list_select_related = ('order',)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description='Simulate a refund for selected paid test payments / 模擬退還所選測試付款')
    def simulate_refund(self, request, queryset):
        for payment_id in queryset.values_list('pk', flat=True):
            with transaction.atomic():
                payment = Payment.objects.select_for_update().select_related('order').get(pk=payment_id)
                if payment.provider != Payment.Provider.SIMULATED or payment.status != Payment.Status.PAID:
                    continue
                payment.status = Payment.Status.REFUNDED
                payment.save(update_fields=['status', 'updated_at'])
                Order.objects.filter(
                    pk=payment.order_id, payment_status=Order.PaymentStatus.PAID
                ).update(payment_status=Order.PaymentStatus.REFUNDED)


@admin.register(Voucher)
class VoucherAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_type', 'amount', 'minimum_subtotal', 'is_active', 'expires_at')
    list_editable = ('is_active',)
    search_fields = ('code',)


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating', 'created_at')
    list_filter = ('rating',)
    readonly_fields = ('product', 'user', 'rating', 'comment', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
