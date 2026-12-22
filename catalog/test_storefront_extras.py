from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, StoreSettings


class StorefrontExtrasTests(TestCase):
    def test_information_pages_and_region(self):
        for page in ('help', 'privacy', 'about', 'contact', 'region'):
            with self.subTest(page=page):
                self.assertEqual(self.client.get(reverse('store_info', args=[page])).status_code, 200)
        response = self.client.post(reverse('store_info', args=['region']), {'region': 'TW-TWD'})
        self.assertRedirects(response, reverse('store_info', args=['region']))
        self.assertEqual(self.client.session['store_region'], 'TW-TWD')

    def test_holiday_promotion_and_swatches(self):
        store, _ = StoreSettings.objects.get_or_create(pk=1)
        store.holiday_theme = StoreSettings.HolidayTheme.CHRISTMAS
        store.promo_alert_enabled = True
        store.promo_alert_zh = '節日選品'
        store.save()
        category = Category.objects.create(name_zh='上衣', name_en='Tops', slug='test-tops')
        product = Product.objects.create(
            category=category, name_zh='上衣', name_en='Top', slug='test-top',
            sku='EXTRA-1', price=100, stock_quantity=2, colors='Black, Cream',
            is_featured=True, is_new_arrival=True,
        )
        listing = self.client.get(reverse('product_list'))
        self.assertContains(listing, '節日選品')
        self.assertContains(listing, '#292629')
        self.assertContains(listing, 'holiday-sparkle')
        self.assertContains(self.client.get(reverse('product_detail', args=[product.slug])), '#f3e7d1')
