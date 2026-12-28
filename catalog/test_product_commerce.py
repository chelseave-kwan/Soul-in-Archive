from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from .models import Category, Order, OrderItem, Product, ProductReview, Voucher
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
        self.voucher = Voucher.objects.create(
            code='SAVE100', discount_type=Voucher.DiscountType.FIXED, amount=100, minimum_subtotal=500,
        )

    def test_price_sort_uses_regular_price_without_sale_price(self):
        category = self.product.category
        cheap = Product.objects.create(category=category, name_zh='便宜', name_en='Cheap',
                                       slug='cheap', sku='CHEAP', price=500, stock_quantity=1)
        sale = Product.objects.create(category=category, name_zh='特價', name_en='Sale',
                                      slug='sale', sku='SALE', price=1500, sale_price=750, stock_quantity=1)
        for sort, expected in (
            ('price_low', [cheap.pk, sale.pk, self.product.pk]),
            ('price_high', [self.product.pk, sale.pk, cheap.pk]),
        ):
            with self.subTest(sort=sort):
                response = self.client.get(reverse('product_list'), {'sort': sort})
                self.assertEqual([product.pk for product in response.context['products']], expected)

    def test_home_collection_tiles_use_new_and_sale_filters(self):
        Category.objects.get_or_create(slug='new-arrivals', defaults={'name_zh': '新品', 'name_en': 'New Arrivals'})
        Category.objects.get_or_create(slug='sale', defaults={'name_zh': '特價商品', 'name_en': 'Sale'})
        page = self.client.get(reverse('home'))
        self.assertContains(page, '/products/?new=1" aria-label=')
        self.assertContains(page, '/products/?sale=1" aria-label=')

    def test_checkout_locks_stock_inside_atomic_block(self):
        session = self.client.session
        session[CART_SESSION_KEY] = {
            'item': {'product_id': self.product.pk, 'size': 'M', 'color': 'Black', 'quantity': 2},
        }
        session.save()
        atomic_depth = len(connection.atomic_blocks)
        select_for_update = Product.objects.select_for_update

        def lock_products(*args, **kwargs):
            self.assertGreater(len(connection.atomic_blocks), atomic_depth)
            return select_for_update(*args, **kwargs)

        with patch.object(Product.objects, 'select_for_update', side_effect=lock_products) as lock:
            response = self.client.post(reverse('checkout'), {
                'customer_name': 'Test Customer', 'email': 'shopper@example.com',
                'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
                'shipping_method': Order.ShippingMethod.HOME_DELIVERY,
            })
        lock.assert_called_once_with()
        order = Order.objects.get()
        self.assertRedirects(response, reverse('order_confirmation', args=[order.order_number]))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)

    def test_specs_and_review(self):
        self.client.force_login(self.user)
        order = Order.objects.create(
            customer=self.user, customer_name='Test Shopper', email='shopper@example.com',
            phone='0912345678', shipping_address='Taipei', subtotal=1000, status=Order.Status.COMPLETED,
        )
        OrderItem.objects.create(
            order=order, product=self.product, product_name_zh=self.product.name_zh,
            product_name_en=self.product.name_en, sku=self.product.sku, unit_price=1000, quantity=1,
        )
        self.client.post(reverse('submit_product_review', args=[self.product.slug]), {
            'order': order.pk, 'rating': '5', 'comment': 'Nice fit',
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
