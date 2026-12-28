from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Category, Order, Payment, Product, Voucher
from .views import CART_SESSION_KEY, expire_unpaid_orders


class VoucherInventoryTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name_zh='測試上衣', name_en='Test tops', slug='voucher-inventory-test-tops')
        self.product = Product.objects.create(
            category=category, name_zh='測試上衣', name_en='Test top', slug='voucher-inventory-test-top',
            sku='VOUCHER-INVENTORY-TEST', price=Decimal('1000.00'), stock_quantity=5,
        )

    def test_voucher_percentage_fixed_and_date_boundaries(self):
        now = timezone.now()
        voucher = Voucher(code='TEST', discount_type=Voucher.DiscountType.PERCENT, amount=15,
                          minimum_subtotal=100, starts_at=now + timedelta(hours=1))
        self.assertEqual(voucher.discount_for(Decimal('1000'), now), Decimal('0.00'))
        voucher.starts_at = now
        self.assertEqual(voucher.discount_for(Decimal('1000'), now), Decimal('150.00'))
        voucher.amount = Decimal('150')
        self.assertEqual(voucher.discount_for(Decimal('1000'), now), Decimal('1000.00'))
        voucher.discount_type = Voucher.DiscountType.FIXED
        voucher.amount = Decimal('100')
        self.assertEqual(voucher.discount_for(Decimal('1000'), now), Decimal('100.00'))
        voucher.expires_at = now
        self.assertEqual(voucher.discount_for(Decimal('1000'), now), Decimal('0.00'))

    def place_order(self):
        session = self.client.session
        session[CART_SESSION_KEY] = {'item': {'product_id': self.product.pk, 'quantity': 2}}
        session.save()
        response = self.client.post(reverse('checkout'), {
            'customer_name': 'Test Customer', 'email': 'shopper@example.com',
            'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
            'shipping_method': Order.ShippingMethod.HOME_DELIVERY,
        })
        order = Order.objects.get()
        self.assertRedirects(response, reverse('order_confirmation', args=[order.order_number]))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)
        return order

    @override_settings(DEBUG=True)
    def test_failed_and_abandoned_reservations_expire_once(self):
        order = self.place_order()
        self.client.post(reverse('payment_start', args=[order.order_number]), {'method': Payment.Method.ATM_TRANSFER})
        payment = Payment.objects.get(order=order)
        self.client.post(reverse('payment_simulated_result', args=[payment.transaction_id]), {'outcome': 'failure'})
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.FAILED)
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(hours=1))
        expire_unpaid_orders()
        expire_unpaid_orders()
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.product.stock_quantity, 5)
        self.client.post(reverse('payment_simulated_result', args=[payment.transaction_id]), {'outcome': 'success'})
        order.refresh_from_db()
        self.assertNotEqual(order.payment_status, Order.PaymentStatus.PAID)

    @override_settings(DEBUG=True)
    def test_abandoned_pending_expires_but_paid_order_keeps_stock(self):
        order = self.place_order()
        self.client.post(reverse('payment_start', args=[order.order_number]), {'method': Payment.Method.CREDIT_CARD})
        payment = Payment.objects.get(order=order)
        self.client.post(reverse('payment_simulated_result', args=[payment.transaction_id]), {'outcome': 'success'})
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(hours=1))
        expire_unpaid_orders()
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(self.product.stock_quantity, 3)

    def test_abandoned_pending_releases_stock(self):
        order = self.place_order()
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(hours=1))
        expire_unpaid_orders()
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.product.stock_quantity, 5)

    def test_zero_sale_price_is_displayed_and_charged(self):
        self.product.sale_price = Decimal('0.00')
        self.product.save(update_fields=['sale_price'])
        self.assertContains(self.client.get(reverse('product_detail', args=[self.product.slug])), 'NT$ 0')
        order = self.place_order()
        self.assertEqual(order.subtotal, Decimal('0.00'))
        self.assertEqual(order.items.get().unit_price, Decimal('0.00'))

    @override_settings(DEBUG=False)
    def test_payment_controls_are_unavailable_outside_debug(self):
        order = self.place_order()
        response = self.client.get(reverse('order_confirmation', args=[order.order_number]))
        self.assertContains(response, '目前無法進行付款。')
        self.assertNotContains(response, 'name="method"')
        self.assertEqual(self.client.post(reverse('payment_start', args=[order.order_number]),
                                          {'method': Payment.Method.CREDIT_CARD}).status_code, 404)

    def test_profile_hides_future_vouchers(self):
        user = get_user_model().objects.create_user(username='voucher-profile-test')
        Voucher.objects.create(code='FUTURE-TEST', amount=100, starts_at=timezone.now() + timedelta(days=1))
        self.client.force_login(user)
        self.assertNotContains(self.client.get(reverse('account')), 'FUTURE-TEST')
