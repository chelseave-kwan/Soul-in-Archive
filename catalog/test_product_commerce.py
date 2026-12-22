from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Order, Product, ProductReview, Voucher
from .views import CART_SESSION_KEY


class ProductCommerceTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name_zh='上衣', name_en='Tops', slug='tops-test')
        self.product = Product.objects.create(
            category=category, name_zh='上衣', name_en='Top', slug='test-top',
            sku='TEST-TOP', price=Decimal('1000'), stock_quantity=5,
            material_zh='棉', material_en='Cotton', sizes='M', colors='Black',
        )
        self.user = get_user_model().objects.create_user(username='shopper')
        self.voucher = Voucher.objects.create(code='SAVE100', amount=100, minimum_subtotal=500)

    def test_specs_and_review(self):
        self.client.force_login(self.user)
        self.client.post(reverse('submit_product_review', args=[self.product.slug]), {
            'rating': '5', 'comment': 'Nice fit',
        })
        self.assertEqual(ProductReview.objects.get(product=self.product).rating, 5)
        page = self.client.get(reverse('product_detail', args=[self.product.slug]))
        self.assertContains(page, '棉')
        self.assertContains(page, 'Nice fit')

    def test_voucher_checkout_and_profile(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse('account')), 'SAVE100')
        session = self.client.session
        session[CART_SESSION_KEY] = {
            'item': {'product_id': self.product.pk, 'size': 'M', 'color': 'Black', 'quantity': 1},
        }
        session.save()
        page = self.client.post(reverse('checkout'), {'voucher_action': 'apply', 'voucher_code': 'save100'})
        self.assertEqual(page.context['discount'], Decimal('100'))
        response = self.client.post(reverse('checkout'), {
            'customer_name': 'Test Customer', 'email': 'shopper@example.com',
            'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
            'shipping_method': Order.ShippingMethod.HOME_DELIVERY,
        })
        order = Order.objects.get()
        self.assertRedirects(response, reverse('order_confirmation', args=[order.order_number]))
        self.assertEqual(order.discount_amount, Decimal('100'))
        self.assertEqual(order.total_amount, Decimal('1000'))
        self.assertEqual(order.voucher_code, 'SAVE100')
