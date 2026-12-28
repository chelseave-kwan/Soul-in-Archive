from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Order, OrderItem, Product, ProductReview


class VerifiedReviewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='buyer')
        self.other = get_user_model().objects.create_user(username='other')
        category = Category.objects.create(name_zh='測試上衣', name_en='Test tops', slug='review-test-tops')
        self.product = Product.objects.create(
            category=category, name_zh='上衣', name_en='Top', slug='top',
            sku='TOP-1', price=100, stock_quantity=5,
        )
        self.url = reverse('submit_product_review', args=[self.product.slug])

    def make_order(self, user, status):
        order = Order.objects.create(
            customer=user, customer_name='Test Buyer', email='buyer@example.com',
            phone='0912345678', shipping_address='Taipei', subtotal=100, status=status,
        )
        OrderItem.objects.create(
            order=order, product=self.product, product_name_zh='上衣',
            product_name_en='Top', sku='TOP-1', unit_price=100, quantity=1,
        )
        return order

    def test_completed_purchase_and_one_review_per_order(self):
        completed = self.make_order(self.user, Order.Status.COMPLETED)
        second = self.make_order(self.user, Order.Status.COMPLETED)
        pending = self.make_order(self.user, Order.Status.PENDING)
        other = self.make_order(self.other, Order.Status.COMPLETED)
        self.client.force_login(self.user)
        for order in (pending, other):
            self.client.post(self.url, {'order': order.pk, 'rating': 5, 'comment': 'Nice'})
        self.assertFalse(ProductReview.objects.exists())
        for order in (completed, completed, second):
            self.client.post(self.url, {'order': order.pk, 'rating': 5, 'comment': 'Nice'})
        self.assertEqual(ProductReview.objects.filter(user=self.user, product=self.product).count(), 2)
        page = self.client.get(reverse('product_detail', args=[self.product.slug]))
        self.assertContains(page, 'Test Buyer')
        self.assertContains(page, 'Nice')
        self.assertContains(page, '已驗證購買')

    def test_legacy_review_does_not_hide_eligible_orders(self):
        ProductReview.objects.create(product=self.product, user=self.user, rating=4)
        order = self.make_order(self.user, Order.Status.COMPLETED)
        self.client.force_login(self.user)
        self.client.post(self.url, {'order': order.pk, 'rating': 5})
        self.assertTrue(ProductReview.objects.filter(order=order).exists())
