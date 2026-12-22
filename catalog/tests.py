from decimal import Decimal
from io import BytesIO, StringIO
from types import SimpleNamespace
import re
import tempfile

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.views.static import serve
from PIL import Image

from .models import Category, CustomerAddress, CustomerProfile, MascotCharacter, Order, OrderItem, Payment, Product, ProductImage, StoreSettings
from .templatetags.category_icons import category_icon_kind
from .error_views import page_not_found, server_error
from .views import CART_SESSION_KEY


class BatchTwoDisplayTests(TestCase):
    def test_category_icon_slug_and_bilingual_fallbacks(self):
        for slug, zh, en, expected in (
            ('shoes', '鞋子', 'Shoes', 'shoes'),
            ('custom-footwear', '鞋款', 'Footwear', 'shoes'),
            ('daily', '手提包', 'Everyday bags', 'bags'),
            ('custom', '長褲', 'Everyday trousers', 'bottoms'),
            ('tops', '改名', 'Renamed', 'tops'),
            ('misc', '其他', 'Miscellaneous', 'default'),
        ):
            with self.subTest(slug=slug):
                category = SimpleNamespace(slug=slug, name_zh=zh, name_en=en)
                self.assertEqual(category_icon_kind(category), expected)

    def test_custom_mascot_and_default_fallback(self):
        mascot = MascotCharacter.objects.get(identity='mimi')
        mascot.image = 'store/mascots/characters/custom-mimi.png'
        mascot.display_name = 'Mimi Studio'
        mascot.save()
        home = self.client.get(reverse('home'))
        self.assertContains(home, 'store/mascots/characters/custom-mimi.png')
        self.assertContains(home, 'Mimi Studio')
        catalog = self.client.get(reverse('product_list'))
        self.assertContains(catalog, 'store/mascots/characters/custom-mimi.png')
        mascot.is_active = False
        mascot.save()
        self.assertNotContains(self.client.get(reverse('home')), 'custom-mimi.png')
        self.assertNotContains(self.client.get(reverse('product_list')), 'custom-mimi.png')
        mascot.is_active = True
        mascot.image = ''
        mascot.save()
        self.assertContains(self.client.get(reverse('home')), 'cropped/mimi_lounging.png')

    def test_guide_and_category_icons_in_both_languages(self):
        for language, title in (('en', 'Shopping guide'), ('zh-hant', '購物指南')):
            with self.subTest(language=language):
                self.client.post('/i18n/setlang/', {'language': language, 'next': '/'})
                guide = self.client.get(reverse('guide'))
                self.assertContains(guide, title)
                self.assertContains(guide, 'size-chart')
                catalog = self.client.get(reverse('product_list'))
                self.assertContains(catalog, 'category-filter-option')
                self.assertContains(catalog, 'category-icon')
                self.assertContains(catalog, 'category=shoes')

    def test_demo_command_is_repeatable_and_preserves_edits(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            call_command('load_demo_data', stdout=StringIO())
            product = Product.objects.get(sku='SIA-DEMO-KNIT-TOP')
            product.price = Decimal('777.00')
            product.save()
            counts = (Category.objects.count(), Product.objects.count(), ProductImage.objects.count())
            call_command('load_demo_data', stdout=StringIO())
            self.assertEqual(counts, (Category.objects.count(), Product.objects.count(), ProductImage.objects.count()))
            product.refresh_from_db()
            self.assertEqual(product.price, Decimal('777.00'))


class StorefrontTests(TestCase):
    def setUp(self):
        self.category, _ = Category.objects.get_or_create(
            slug='tops', defaults={'name_zh': '上衣', 'name_en': 'Tops'}
        )
        self.product = Product.objects.create(
            category=self.category,
            name_zh='柔軟針織上衣', name_en='Soft knit top',
            slug='soft-knit-top', sku='TOP-001',
            description_zh='柔軟舒適', description_en='Soft and comfortable',
            price=Decimal('1200.00'), sale_price=Decimal('999.00'),
            stock_quantity=5, sizes='S, M', colors='Cream, Black',
            is_active=True, is_featured=True, is_new_arrival=True,
        )
        StoreSettings.objects.get_or_create(pk=1, defaults={'store_name': 'Maison Lumière'})

    def test_home_and_catalog_load(self):
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        response = self.client.get(reverse('product_list'), {'q': '針織'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '柔軟針織上衣')
        no_results = self.client.get(reverse('product_list'), {'q': 'no-matching-piece'})
        self.assertContains(no_results, 'images/mascots/cropped/noa_waiting.png')

    def test_shared_navigation_and_footer_credit_are_bilingual(self):
        home = self.client.get(reverse('home'))
        self.assertContains(home, 'desktop-store-nav')
        self.assertContains(home, 'mobile-nav')
        self.assertContains(home, 'category=tops')
        self.assertContains(home, 'category=dresses')
        english = self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'}, follow=True)
        self.assertContains(english, 'Designed &amp; Developed by the Soul in Archive Team.')
        self.assertContains(home, '本網站由 Soul in Archive 團隊設計與開發。')

    def test_price_range_uses_discounted_price_and_ignores_invalid_values(self):
        regular = Product.objects.create(
            category=self.category, name_zh='日常長褲', name_en='Everyday trousers',
            slug='everyday-trousers', sku='PANTS-002', price=Decimal('1499.00'), stock_quantity=3,
        )
        low_sale = Product.objects.create(
            category=self.category, name_zh='折扣短裙', name_en='Sale mini skirt',
            slug='sale-mini-skirt', sku='SKIRT-003', price=Decimal('850.00'),
            sale_price=Decimal('650.00'), stock_quantity=4,
        )
        response = self.client.get(reverse('product_list'), {'min_price': '800', 'max_price': '1200'})
        self.assertContains(response, self.product.name_zh)
        self.assertNotContains(response, regular.name_zh)
        self.assertNotContains(response, low_sale.name_zh)
        self.assertEqual(response.context['min_price'], Decimal('800'))
        self.assertEqual(response.context['max_price'], Decimal('1200'))

        exact_sale = self.client.get(reverse('product_list'), {'min_price': '650', 'max_price': '650'})
        self.assertContains(exact_sale, low_sale.name_zh)
        self.assertNotContains(exact_sale, self.product.name_zh)

        invalid = self.client.get(reverse('product_list'), {'min_price': 'not-a-number'})
        self.assertEqual(invalid.context['result_count'], Product.objects.count())

    def test_sitemap_robots_and_customer_page_metadata(self):
        robots = self.client.get(reverse('robots_txt'))
        self.assertEqual(robots.status_code, 200)
        self.assertContains(robots, 'Disallow: /admin/')
        self.assertContains(robots, '/sitemap.xml')
        sitemap = self.client.get(reverse('sitemap'))
        self.assertEqual(sitemap.status_code, 200)
        self.assertContains(sitemap, 'soft-knit-top')
        product_page = self.client.get(reverse('product_detail', args=[self.product.slug]))
        self.assertContains(product_page, 'rel="canonical"')
        self.assertContains(product_page, 'name="description"')

    def test_production_security_defaults_and_database_independent_error_pages(self):
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(settings.CSRF_COOKIE_HTTPONLY)
        self.assertTrue(settings.SECURE_CONTENT_TYPE_NOSNIFF)
        self.assertEqual(settings.X_FRAME_OPTIONS, 'DENY')
        request = RequestFactory().get('/missing-page/')
        self.assertEqual(page_not_found(request, None).status_code, 404)
        self.assertEqual(server_error(request).status_code, 500)
        with override_settings(DEBUG=False):
            not_found = self.client.get('/phase-8-page-that-does-not-exist/')
            self.assertContains(not_found, '找不到頁面', status_code=404)

    def test_language_switch_shows_english_product_name(self):
        response = self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/products/'}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Soft knit top')

    def test_mascot_family_appears_on_homepage_and_rue_in_empty_cart(self):
        homepage = self.client.get(reverse('home'))
        self.assertContains(homepage, '認識珍藏夥伴們')
        self.assertContains(homepage, 'Rue ')
        self.assertContains(homepage, 'Mimi ')
        self.assertContains(homepage, 'Noa ')
        self.assertContains(homepage, 'images/mascots/cropped/rue_sitting.png')

        english = self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'}, follow=True)
        self.assertContains(english, 'Meet our archive companions')
        self.assertContains(english, 'THE BOUTIQUE STYLIST')
        self.assertContains(english, 'the Rabbit')
        self.assertContains(english, 'the Bear')

        empty_cart = self.client.get(reverse('cart'))
        self.assertContains(empty_cart, 'Rue is saving a little space for you')
        self.assertContains(empty_cart, 'images/mascots/cropped/noa_waiting.png')
        self.assertContains(empty_cart, 'alt="Rue"')

    def test_storefront_uses_new_brand_mark_and_admin_homepage_controls_render_video(self):
        homepage = self.client.get(reverse('home'))
        self.assertContains(homepage, 'images/brand/soul-in-archive-mark.svg')
        self.assertContains(homepage, 'Soul in Archive')
        self.assertNotContains(homepage, '<video')

        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            settings_row = StoreSettings.objects.get(pk=1)
            settings_row.store_name = 'Soul in Archive'
            settings_row.homepage_video_enabled = True
            settings_row.homepage_video = SimpleUploadedFile(
                'editorial.mp4', b'video-demo', content_type='video/mp4'
            )
            settings_row.save()
            response = self.client.get(reverse('home'))
            self.assertContains(response, '<video', html=False)
            self.assertContains(response, 'autoplay muted loop playsinline', html=False)
            self.assertContains(response, settings_row.homepage_video.url)
            self.assertContains(response, '探索本季選品')

    def test_admin_can_edit_video_banner_and_safe_cta_settings(self):
        settings_row = StoreSettings.objects.get(pk=1)
        settings_row.store_name = 'Soul in Archive'
        settings_row.save()
        admin_user = get_user_model().objects.create_superuser(
            username='banner-admin', email='banner-admin@example.com', password='Banner-admin-pass-123'
        )
        self.client.force_login(admin_user)
        response = self.client.get(reverse('admin:catalog_storesettings_change', args=[1]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'homepage_video_enabled')
        self.assertContains(response, 'homepage_video')
        self.assertContains(response, 'banner_cta_url')
        row = StoreSettings.objects.get(pk=1)
        row.banner_cta_url = '//untrusted.example/path'
        with self.assertRaises(ValidationError):
            row.full_clean()

    def test_customer_can_upload_profile_picture_and_it_replaces_default_account_icon(self):
        customer = get_user_model().objects.create_user(
            username='picture-customer', email='picture@example.com', password='Safe-pass-2026'
        )
        profile = CustomerProfile.objects.create(user=customer, display_name='Picture Customer')
        self.client.force_login(customer)
        image_data = BytesIO()
        Image.new('RGB', (24, 24), '#e8c8c3').save(image_data, format='PNG')
        upload = SimpleUploadedFile('profile.png', image_data.getvalue(), content_type='image/png')
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(reverse('account'), {
                'action': 'profile', 'display_name': 'Picture Customer', 'phone': '', 'profile_image': upload,
            })
            self.assertRedirects(response, reverse('account'))
            profile.refresh_from_db()
            self.assertTrue(profile.profile_image.name.endswith('.png'))
            page = self.client.get(reverse('account'))
            self.assertContains(page, profile.profile_image.url)

    def test_product_detail_and_invalid_size(self):
        response = self.client.get(reverse('product_detail', args=[self.product.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Cream')
        response = self.client.post(reverse('cart_add', args=[self.product.slug]), {
            'size': 'XXL', 'color': 'Cream', 'quantity': '1',
        })
        self.assertRedirects(response, reverse('product_detail', args=[self.product.slug]))
        self.assertNotIn(CART_SESSION_KEY, self.client.session)

    def test_shopping_cart_icon_appears_on_storefront_pages(self):
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        pages = [
            self.client.get(reverse('home')),
            self.client.get(reverse('product_list')),
            self.client.get(reverse('product_detail', args=[self.product.slug])),
            self.client.get(reverse('cart')),
        ]
        for page in pages:
            with self.subTest(path=page.request['PATH_INFO']):
                self.assertEqual(page.status_code, 200)
                self.assertContains(page, 'shopping-cart-icon')
        self.assertContains(pages[-1], 'Your shopping cart')

    def test_cart_add_update_remove_and_displays_product_information(self):
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        media_directory = tempfile.TemporaryDirectory()
        self.addCleanup(media_directory.cleanup)
        add_response = self.client.post(reverse('cart_add', args=[self.product.slug]), {
            'size': 'M', 'color': 'Cream', 'quantity': '2',
        })
        self.assertRedirects(add_response, reverse('cart'))
        with override_settings(MEDIA_ROOT=media_directory.name):
            image = Image.new('RGB', (20, 24), color='#eadbd9')
            image_bytes = BytesIO()
            image.save(image_bytes, format='PNG')
            product_image = ProductImage.objects.create(
                product=self.product,
                image=SimpleUploadedFile('cart-test.png', image_bytes.getvalue(), content_type='image/png'),
            )
            cart_page = self.client.get(reverse('cart'))
            self.assertContains(cart_page, product_image.image.url)
        self.assertContains(cart_page, 'Soft knit top')
        self.assertContains(cart_page, 'Cream')
        self.assertContains(cart_page, 'M')
        self.assertContains(cart_page, 'NT$ 1998')
        self.assertContains(cart_page, 'shopping-cart-icon')

        cart_key = next(iter(self.client.session[CART_SESSION_KEY]))
        update_response = self.client.post(reverse('cart_update'), {
            'cart_key': cart_key, 'quantity': '3',
        })
        self.assertRedirects(update_response, reverse('cart'))
        self.assertContains(self.client.get(reverse('cart')), 'NT$ 2997')
        self.assertEqual(self.client.session[CART_SESSION_KEY][cart_key]['quantity'], 3)

        remove_response = self.client.post(reverse('cart_remove', args=[cart_key]))
        self.assertRedirects(remove_response, reverse('cart'))
        self.assertEqual(self.client.get(reverse('cart')).context['cart_items'], [])
        self.assertEqual(self.client.get(reverse('cart_remove', args=[cart_key])).status_code, 405)

    def test_cart_stock_check_combines_quantities_across_variants(self):
        session = self.client.session
        session[CART_SESSION_KEY] = {
            'cream-size-s': {'product_id': self.product.pk, 'size': 'S', 'color': 'Cream', 'quantity': 3},
            'black-size-m': {'product_id': self.product.pk, 'size': 'M', 'color': 'Black', 'quantity': 3},
        }
        session.save()
        cart_page = self.client.get(reverse('cart'))
        self.assertEqual(sum(not item['available'] for item in cart_page.context['cart_items']), 2)
        response = self.client.post(reverse('checkout'), {
            'customer_name': 'Test Customer', 'email': 'shopper@example.com',
            'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
            'shipping_method': Order.ShippingMethod.HOME_DELIVERY,
        })
        self.assertRedirects(response, reverse('cart'))
        self.assertFalse(Order.objects.exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 5)

    def test_inactive_category_cannot_be_added_or_checked_out(self):
        self.category.is_active = False
        self.category.save(update_fields=['is_active'])
        add_response = self.client.post(reverse('cart_add', args=[self.product.slug]), {
            'size': 'M', 'color': 'Cream', 'quantity': '1',
        })
        self.assertEqual(add_response.status_code, 404)

        session = self.client.session
        session[CART_SESSION_KEY] = {
            'hidden-category-item': {'product_id': self.product.pk, 'size': 'M', 'color': 'Cream', 'quantity': 1},
        }
        session.save()
        self.assertFalse(self.client.get(reverse('cart')).context['cart_items'][0]['available'])
        response = self.client.post(reverse('checkout'), {
            'customer_name': 'Test Customer', 'email': 'shopper@example.com',
            'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
            'shipping_method': Order.ShippingMethod.HOME_DELIVERY,
        })
        self.assertRedirects(response, reverse('cart'))
        self.assertFalse(Order.objects.exists())

    def test_active_zero_stock_product_appears_as_sold_out_but_cannot_be_added(self):
        self.product.stock_quantity = 0
        self.product.save(update_fields=['stock_quantity'])

        listing = self.client.get(reverse('product_list'))
        self.assertContains(listing, '柔軟針織上衣')
        self.assertContains(listing, '已售完')

        detail = self.client.get(reverse('product_detail', args=[self.product.slug]))
        self.assertContains(detail, '目前已售完')
        self.assertContains(detail, 'disabled')
        add_response = self.client.post(reverse('cart_add', args=[self.product.slug]), {
            'size': 'M', 'color': 'Cream', 'quantity': '1',
        })
        self.assertRedirects(add_response, reverse('product_detail', args=[self.product.slug]))
        self.assertNotIn(CART_SESSION_KEY, self.client.session)

    def test_unpublished_products_do_not_appear_publicly(self):
        self.product.is_active = False
        self.product.save(update_fields=['is_active'])
        listing = self.client.get(reverse('product_list'))
        self.assertNotContains(listing, '柔軟針織上衣')
        detail = self.client.get(reverse('product_detail', args=[self.product.slug]))
        self.assertEqual(detail.status_code, 404)

    def test_category_filter_returns_only_products_in_that_category(self):
        response = self.client.get(reverse('product_list'), {'category': 'tops'})
        self.assertContains(response, '柔軟針織上衣')

    def test_products_in_hidden_categories_are_not_public(self):
        self.category.is_active = False
        self.category.save(update_fields=['is_active'])
        listing = self.client.get(reverse('product_list'))
        self.assertNotContains(listing, '柔軟針織上衣')
        self.assertEqual(self.client.get(reverse('product_detail', args=[self.product.slug])).status_code, 404)

    def test_duplicate_product_slug_is_rejected(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.create(
                    category=self.category,
                    name_zh='重複商品', name_en='Duplicate product',
                    slug=self.product.slug, sku='TOP-DUPLICATE',
                    price=Decimal('100.00'), stock_quantity=1,
                )

    def test_checkout_creates_order_decrements_stock_and_clears_cart(self):
        session = self.client.session
        session[CART_SESSION_KEY] = {
            'test-item': {
                'product_id': self.product.pk, 'name_zh': self.product.name_zh,
                'name_en': self.product.name_en, 'size': 'M', 'color': 'Cream',
                'quantity': 2,
            }
        }
        session.save()
        response = self.client.post(reverse('checkout'), {
            'customer_name': 'Test Customer', 'email': 'shopper@example.com',
            'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
            'shipping_method': Order.ShippingMethod.HOME_DELIVERY,
        })
        order = Order.objects.get()
        self.assertIsNone(order.customer)
        self.assertRedirects(response, reverse('order_confirmation', args=[order.order_number]))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)
        self.assertEqual(order.subtotal, Decimal('1998.00'))
        self.assertEqual(order.shipping_method, Order.ShippingMethod.HOME_DELIVERY)
        self.assertEqual(order.shipping_fee, Decimal('100.00'))
        self.assertEqual(order.total_amount, Decimal('2098.00'))
        self.assertEqual(OrderItem.objects.get(order=order).quantity, 2)
        self.assertNotIn(CART_SESSION_KEY, self.client.session)

    def test_shipping_choices_are_saved_and_free_shipping_threshold_is_applied(self):
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        session = self.client.session
        session[CART_SESSION_KEY] = {
            'small-order': {
                'product_id': self.product.pk, 'name_zh': self.product.name_zh,
                'name_en': self.product.name_en, 'size': 'M', 'color': 'Cream', 'quantity': 1,
            }
        }
        session.save()
        checkout = self.client.get(reverse('checkout'))
        choices = [label for _value, label in checkout.context['form'].fields['shipping_method'].choices]
        self.assertTrue(any('NT$100' in label for label in choices))
        self.assertTrue(any('NT$60' in label for label in choices))

        order_response = self.client.post(reverse('checkout'), {
            'customer_name': 'Test Customer', 'email': 'shopper@example.com',
            'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
            'shipping_method': Order.ShippingMethod.CONVENIENCE_STORE,
        })
        self.assertRedirects(order_response, reverse('order_confirmation', args=[Order.objects.latest('created_at').order_number]))
        order = Order.objects.latest('created_at')
        self.assertEqual(order.shipping_fee, Decimal('60.00'))
        self.assertEqual(order.total_amount, Decimal('1059.00'))
        confirmation = self.client.get(reverse('order_confirmation', args=[order.order_number]))
        self.assertContains(confirmation, 'images/mascots/cropped/noa_waiting.png')
        self.assertContains(confirmation, 'Convenience store pickup')
        self.assertContains(confirmation, 'NT$ 1059')

        session = self.client.session
        session[CART_SESSION_KEY] = {
            'qualifies-for-free-shipping': {
                'product_id': self.product.pk, 'name_zh': self.product.name_zh,
                'name_en': self.product.name_en, 'size': 'M', 'color': 'Cream', 'quantity': 3,
            }
        }
        session.save()
        free_shipping_checkout = self.client.get(reverse('checkout'))
        self.assertTrue(any('Free' in label for _value, label in free_shipping_checkout.context['form'].fields['shipping_method'].choices))
        free_order_response = self.client.post(reverse('checkout'), {
            'customer_name': 'Test Customer', 'email': 'shopper@example.com',
            'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
            'shipping_method': Order.ShippingMethod.HOME_DELIVERY,
        })
        self.assertEqual(free_order_response.status_code, 302)
        free_order = Order.objects.order_by('-created_at').first()
        self.assertEqual(free_order.subtotal, Decimal('2997.00'))
        self.assertEqual(free_order.shipping_fee, Decimal('0.00'))
        self.assertEqual(free_order.total_amount, Decimal('2997.00'))

    def test_invalid_shipping_method_does_not_create_an_order(self):
        session = self.client.session
        session[CART_SESSION_KEY] = {
            'test-item': {'product_id': self.product.pk, 'size': 'M', 'color': 'Cream', 'quantity': 1},
        }
        session.save()
        response = self.client.post(reverse('checkout'), {
            'customer_name': 'Test Customer', 'email': 'shopper@example.com',
            'phone': '+886 912 345 678', 'shipping_address': 'Taipei City',
            'shipping_method': 'free_shipping_forever',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())
        self.assertIn(CART_SESSION_KEY, self.client.session)

    def test_customer_cannot_view_admin_until_authenticated(self):
        response = self.client.get(reverse('admin:index'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('admin:login'), response.url)

    def test_staff_can_open_admin(self):
        User = get_user_model()
        User.objects.create_superuser(username='admin', email='admin@example.com', password='Strong-test-pass-123')
        self.client.login(username='admin', password='Strong-test-pass-123')
        self.assertEqual(self.client.get(reverse('admin:index')).status_code, 200)

    def test_admin_dashboard_keeps_simulated_payments_out_of_verified_sales(self):
        User = get_user_model()
        admin_user = User.objects.create_superuser(
            username='dashboard-admin', email='dashboard@example.com', password='Dashboard-pass-123'
        )
        order = Order.objects.create(
            customer_name='Test Customer', email='shopper@example.com', phone='+886 912 345 678',
            shipping_address='Taipei City', subtotal=Decimal('500.00'),
        )
        Payment.objects.create(
            order=order, provider=Payment.Provider.SIMULATED, method=Payment.Method.CREDIT_CARD,
            amount=Decimal('500.00'), status=Payment.Status.PAID,
        )
        self.client.force_login(admin_user)
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/admin/'})
        response = self.client.get(reverse('admin:index'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['store_dashboard']['verified_paid_sales'], Decimal('0.00'))
        self.assertEqual(response.context['store_dashboard']['simulated_paid_total'], Decimal('500.00'))
        self.assertContains(response, 'Test totals, not store revenue')
        self.assertContains(response, 'Store settings and homepage banner')


class CustomerAccountTests(TestCase):
    def setUp(self):
        self.category, _ = Category.objects.get_or_create(
            slug='tops', defaults={'name_zh': '上衣', 'name_en': 'Tops'}
        )
        self.user_model = get_user_model()

    def register(self, username='fashion-fan', email='fan@example.com'):
        return self.client.post(reverse('register'), {
            'username': username,
            'email': email,
            'password1': 'Fash!onPass-2026',
            'password2': 'Fash!onPass-2026',
        })

    def test_registration_login_logout_and_admin_permissions(self):
        response = self.register()
        self.assertRedirects(response, reverse('account'))
        customer = self.user_model.objects.get(username='fashion-fan')
        self.assertTrue(customer.check_password('Fash!onPass-2026'))
        self.assertFalse(customer.is_staff)
        self.assertFalse(customer.is_superuser)
        self.assertTrue(CustomerProfile.objects.filter(user=customer).exists())
        self.assertEqual(self.client.get(reverse('admin:index')).status_code, 302)

        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)
        login_response = self.client.post(reverse('login'), {
            'username': 'fashion-fan', 'password': 'Fash!onPass-2026',
        })
        self.assertRedirects(login_response, reverse('account'))
        self.assertEqual(self.client.get(reverse('account')).status_code, 200)
        self.client.post(reverse('logout'))

        duplicate = self.client.post(reverse('register'), {
            'username': 'another-name', 'email': 'FAN@example.com',
            'password1': 'AnotherPass-2026', 'password2': 'AnotherPass-2026',
        })
        self.assertEqual(duplicate.status_code, 200)
        self.assertFalse(self.user_model.objects.filter(username='another-name').exists())
        english = self.client.post('/i18n/setlang/', {
            'language': 'en', 'next': reverse('login'),
        }, follow=True)
        self.assertContains(english, 'Welcome back')
        self.assertContains(english, 'Sign in')
        self.assertContains(english, 'Forgot your password?')

    def test_profile_saved_addresses_default_and_owner_protection(self):
        customer = self.user_model.objects.create_user(
            username='address-customer', email='address@example.com', password='Safe-pass-2026'
        )
        CustomerProfile.objects.create(user=customer, display_name='Customer')
        other = self.user_model.objects.create_user(
            username='other-customer', email='other@example.com', password='Safe-pass-2026'
        )
        self.client.force_login(customer)

        response = self.client.post(reverse('account'), {
            'action': 'profile', 'display_name': 'Updated Customer', 'phone': '+886 912 345 678',
        })
        self.assertRedirects(response, reverse('account'))
        customer.customer_profile.refresh_from_db()
        self.assertEqual(customer.customer_profile.display_name, 'Updated Customer')

        address_data = {
            'action': 'address', 'recipient_name': 'Customer', 'phone': '+886 912 345 678',
            'postal_code': '100', 'city': 'Taipei City', 'district': 'Zhongzheng',
            'street_address': '1 Example Road',
        }
        self.client.post(reverse('account'), address_data)
        first_address = customer.shipping_addresses.get()
        self.assertTrue(first_address.is_default)
        edit_page = self.client.get(f"{reverse('account')}?edit_address={first_address.pk}")
        self.assertEqual(edit_page.status_code, 200)
        self.assertEqual(edit_page.context['address_form']['city'].value(), 'Taipei City')
        self.client.post(reverse('account'), {
            **address_data, 'address_id': str(first_address.pk),
            'action': 'address_edit', 'city': 'New Taipei City',
        })
        first_address.refresh_from_db()
        self.assertEqual(first_address.city, 'New Taipei City')
        address_data = {**address_data, 'recipient_name': 'Second Address'}
        self.client.post(reverse('account'), address_data)
        second_address = customer.shipping_addresses.get(recipient_name='Second Address')
        self.assertFalse(second_address.is_default)

        foreign_default_url = reverse('account_set_default_address', args=[second_address.pk])
        other_client = self.client_class()
        other_client.force_login(other)
        self.assertEqual(other_client.post(foreign_default_url).status_code, 404)
        self.client.post(foreign_default_url)
        first_address.refresh_from_db()
        second_address.refresh_from_db()
        self.assertFalse(first_address.is_default)
        self.assertTrue(second_address.is_default)

        delete_url = reverse('account_delete_address', args=[second_address.pk])
        self.client.post(delete_url)
        first_address.refresh_from_db()
        self.assertTrue(first_address.is_default)

    def test_signed_in_checkout_saves_order_to_account_and_hides_it_from_other_users(self):
        customer = self.user_model.objects.create_user(
            username='order-customer', email='orders@example.com', password='Safe-pass-2026'
        )
        CustomerProfile.objects.create(user=customer, display_name='Order Customer', phone='+886 912 345 678')
        address = CustomerAddress.objects.create(
            user=customer, recipient_name='Order Customer', phone='+886 912 345 678',
            city='Taipei City', street_address='2 Example Road', is_default=True,
        )
        product = Product.objects.create(
            category=self.category, name_zh='測試上衣', name_en='Account test top',
            slug='account-test-top', sku='ACCOUNT-TOP-01', price=Decimal('500.00'), stock_quantity=3,
        )
        self.client.force_login(customer)
        session = self.client.session
        session[CART_SESSION_KEY] = {
            'account-item': {
                'product_id': product.pk, 'name_zh': product.name_zh, 'name_en': product.name_en,
                'size': '', 'color': '', 'quantity': 1,
            }
        }
        session.save()
        checkout = self.client.get(reverse('checkout'))
        form = checkout.context['form']
        self.assertEqual(form['customer_name'].value(), address.recipient_name)
        self.assertEqual(form['email'].value(), customer.email)
        self.assertIn('Taipei City', form['shipping_address'].value())

        response = self.client.post(reverse('checkout'), {
            'customer_name': 'Order Customer', 'email': customer.email,
            'phone': '+886 912 345 678', 'shipping_address': address.formatted_address,
            'shipping_method': Order.ShippingMethod.CONVENIENCE_STORE,
        })
        order = Order.objects.get(email=customer.email)
        self.assertEqual(order.customer, customer)
        self.assertEqual(order.shipping_fee, Decimal('60.00'))
        self.assertEqual(order.total_amount, Decimal('560.00'))
        self.assertRedirects(response, reverse('order_confirmation', args=[order.order_number]))
        self.assertContains(self.client.get(reverse('account')), str(order.order_number)[:8].upper())
        self.assertContains(self.client.get(reverse('account')), '560')
        self.assertEqual(self.client.get(reverse('customer_order_detail', args=[order.order_number])).status_code, 200)

        other = self.user_model.objects.create_user(
            username='different-customer', email='different@example.com', password='Safe-pass-2026'
        )
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse('customer_order_detail', args=[order.order_number])).status_code, 404)

    def test_password_reset_email_link_can_set_a_new_password(self):
        customer = self.user_model.objects.create_user(
            username='reset-customer', email='reset@example.com', password='Old-safe-pass-2026'
        )
        with self.settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            response = self.client.post(reverse('password_reset'), {'email': customer.email})
            self.assertRedirects(response, reverse('password_reset_done'))
            self.assertEqual(len(mail.outbox), 1)
            reset_link = re.search(
                r'http://testserver/accounts/password-reset/[^/\s]+/[^/\s]+/', mail.outbox[0].body
            ).group(0)
            reset_page = self.client.get(reset_link, follow=True)
            self.assertEqual(reset_page.status_code, 200)
            updated = self.client.post(reset_page.request['PATH_INFO'], {
                'new_password1': 'New-safe-pass-2026',
                'new_password2': 'New-safe-pass-2026',
            })
        self.assertRedirects(updated, reverse('password_reset_complete'))
        customer.refresh_from_db()
        self.assertTrue(customer.check_password('New-safe-pass-2026'))


class AdminProductSyncTests(TestCase):
    def setUp(self):
        self.media_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        media_override = override_settings(MEDIA_ROOT=self.media_directory.name)
        media_override.enable()
        self.addCleanup(media_override.disable)

        self.category, _ = Category.objects.get_or_create(
            slug='tops', defaults={'name_zh': '上衣', 'name_en': 'Tops'}
        )
        User = get_user_model()
        self.admin_user = User.objects.create_superuser(
            username='catalog-admin', email='admin@example.com', password='Test-admin-pass-123'
        )
        self.client.force_login(self.admin_user)

    @staticmethod
    def make_test_image():
        image = Image.new('RGB', (20, 24), color='#eadbd9')
        image_bytes = BytesIO()
        image.save(image_bytes, format='PNG')
        return SimpleUploadedFile('test-blouse.png', image_bytes.getvalue(), content_type='image/png')

    def test_admin_added_product_and_image_appear_in_customer_catalog(self):
        add_url = reverse('admin:catalog_product_add')
        response = self.client.get(add_url)
        self.assertEqual(response.status_code, 200)
        product_form = response.context['adminform'].form
        self.assertIn('appear in the customer catalog', product_form.fields['is_active'].help_text)
        self.assertIn('zero stock still appears as sold out', product_form.fields['stock_quantity'].help_text)

        response = self.client.post(add_url, {
            'category': str(self.category.pk),
            'name_zh': '管理員新增上衣',
            'name_en': 'Admin-added blouse',
            'slug': 'admin-added-blouse',
            'sku': 'ADMIN-TOP-001',
            'description_zh': '新增商品測試介紹',
            'description_en': 'A product created in the admin test.',
            'price': '880.00',
            'sale_price': '',
            'stock_quantity': '0',
            'sizes': 'S, M',
            'colors': 'Cream',
            'is_active': 'on',
            'is_featured': 'on',
            'is_new_arrival': 'on',
            'images-TOTAL_FORMS': '1',
            'images-INITIAL_FORMS': '0',
            'images-MIN_NUM_FORMS': '0',
            'images-MAX_NUM_FORMS': '1000',
            'images-0-image': self.make_test_image(),
            'images-0-alt_text_zh': '奶油色上衣',
            'images-0-alt_text_en': 'Cream blouse',
            'images-0-sort_order': '0',
        })
        self.assertEqual(response.status_code, 302, getattr(response, 'context', None))

        product = Product.objects.get(slug='admin-added-blouse')
        product_image = product.images.get()
        self.assertTrue(product_image.image.storage.exists(product_image.image.name))
        image_request = RequestFactory().get(product_image.image.url)
        image_response = serve(
            image_request, product_image.image.name,
            document_root=self.media_directory.name,
        )
        self.assertEqual(image_response.status_code, 200)

        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/products/'})
        listing = self.client.get(reverse('product_list'))
        self.assertContains(listing, 'Admin-added blouse')
        self.assertContains(listing, product_image.image.url)
        self.assertContains(listing, 'NT$ 880')
        self.assertContains(listing, 'Tops')
        self.assertContains(listing, 'SOLD OUT')

        change_url = reverse('admin:catalog_product_change', args=[product.pk])
        change_page = self.client.get(change_url)
        self.assertEqual(change_page.status_code, 200)
        inline_formset = change_page.context['inline_admin_formsets'][0].formset
        inline_prefix = inline_formset.prefix
        inline_form = inline_formset.forms[0]
        update_data = {
            'category': str(self.category.pk),
            'name_zh': '編輯後的上衣',
            'name_en': 'Updated blouse',
            'slug': product.slug,
            'sku': product.sku,
            'description_zh': '更新後的商品介紹',
            'description_en': 'Updated product description.',
            'price': '920.00',
            'sale_price': '',
            'stock_quantity': '2',
            'sizes': 'S, M',
            'colors': 'Cream',
            'is_active': 'on',
            'is_featured': 'on',
            'is_new_arrival': 'on',
            f'{inline_prefix}-TOTAL_FORMS': '1',
            f'{inline_prefix}-INITIAL_FORMS': '1',
            f'{inline_prefix}-MIN_NUM_FORMS': '0',
            f'{inline_prefix}-MAX_NUM_FORMS': '1000',
        }
        for field_name in inline_form.fields:
            if field_name == 'image':
                # An omitted upload field means keep the already saved image.
                continue
            if field_name == 'id':
                value = product_image.pk
            elif field_name == 'product':
                value = product.pk
            else:
                value = inline_form.initial.get(field_name, '')
            update_data[f'{inline_prefix}-0-{field_name}'] = str(value)

        update_response = self.client.post(change_url, update_data)
        self.assertEqual(update_response.status_code, 302, getattr(update_response, 'context', None))
        product.refresh_from_db()
        self.assertEqual(product.name_en, 'Updated blouse')
        self.assertEqual(product.price, Decimal('920.00'))
        self.assertEqual(product.images.get().image.name, product_image.image.name)

        updated_listing = self.client.get(reverse('product_list'))
        self.assertContains(updated_listing, 'Updated blouse')
        self.assertContains(updated_listing, 'NT$ 920')
        detail = self.client.get(reverse('product_detail', args=[product.slug]))
        self.assertContains(detail, 'Updated product description.')


class OrderManagementTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name_zh='上衣', name_en='Tops', slug='order-tops')
        self.product = Product.objects.create(
            category=self.category, name_zh='測試上衣', name_en='Order test top',
            slug='order-test-top', sku='ORDER-TOP-01', price=Decimal('500.00'), stock_quantity=1,
        )
        self.order = Order.objects.create(
            customer_name='Order Customer', email='customer@example.com', phone='+886 912 345 678',
            shipping_address='Taipei City', shipping_method=Order.ShippingMethod.HOME_DELIVERY,
            shipping_fee=Decimal('100.00'), subtotal=Decimal('1000.00'),
        )
        OrderItem.objects.create(
            order=self.order, product=self.product,
            product_name_zh='測試上衣', product_name_en='Order test top', sku=self.product.sku,
            unit_price=Decimal('500.00'), quantity=2,
        )
        User = get_user_model()
        self.admin_user = User.objects.create_superuser(
            username='order-admin', email='orders-admin@example.com', password='Test-admin-pass-123'
        )

    def test_admin_can_review_shipping_and_change_order_status_safely(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('admin:catalog_order_change', args=[self.order.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'shipping_method')
        self.assertContains(response, 'shipping_fee')
        self.assertContains(response, 'total_amount')
        self.assertContains(response, 'status')
        self.assertContains(response, 'tracking_number')

        admin_form_class = response.context['adminform'].form.__class__
        missing_tracking_form = admin_form_class(
            data={'status': Order.Status.SHIPPED, 'shipping_carrier': 'Test Post', 'tracking_number': ''},
            instance=self.order,
        )
        self.assertFalse(missing_tracking_form.is_valid())
        self.assertIn('tracking_number', missing_tracking_form.errors)

        from django.contrib import admin as django_admin
        from django.test import RequestFactory
        from .admin import OrderAdmin

        request = RequestFactory().post(reverse('admin:catalog_order_change', args=[self.order.pk]))
        request.user = self.admin_user
        order_admin = OrderAdmin(Order, django_admin.site)
        self.order.status = Order.Status.CANCELLED
        order_admin.save_model(request, self.order, form=None, change=True)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)

        self.order.status = Order.Status.PROCESSING
        order_admin.save_model(request, self.order, form=None, change=True)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 1)

        self.order.status = Order.Status.SHIPPED
        self.order.shipping_carrier = 'Test Post'
        self.order.tracking_number = 'TEST-TRACK-123'
        order_admin.save_model(request, self.order, form=None, change=True)
        self.assertIsNotNone(self.order.shipped_at)
        session = self.client.session
        session['authorized_order_numbers'] = [str(self.order.order_number)]
        session.save()
        tracking_page = self.client.get(reverse('customer_order_detail', args=[self.order.order_number]))
        self.assertContains(tracking_page, 'TEST-TRACK-123')
        self.assertContains(tracking_page, 'Test Post')

    def test_guest_can_find_order_with_matching_number_and_email(self):
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        response = self.client.post(reverse('order_lookup'), {
            'order_number': str(self.order.order_number), 'email': 'CUSTOMER@example.com',
        })
        self.assertRedirects(response, reverse('customer_order_detail', args=[self.order.order_number]))
        details = self.client.get(reverse('customer_order_detail', args=[self.order.order_number]))
        self.assertContains(details, 'Home delivery')
        self.assertContains(details, 'NT$ 1100')
        self.assertEqual(details.status_code, 200)

    def test_order_csv_contains_selected_order(self):
        from django.contrib import admin as django_admin
        from .admin import OrderAdmin

        request = RequestFactory().get(reverse('admin:catalog_order_changelist'))
        request.user = self.admin_user
        response = OrderAdmin(Order, django_admin.site).export_orders_csv(
            request, Order.objects.filter(pk=self.order.pk)
        )
        content = response.content.decode('utf-8-sig')
        self.assertIn('Order number,Customer,Status,Payment status,Shipping method,Total,Created date', content)
        self.assertIn(str(self.order.order_number), content)
        self.assertIn('Order Customer', content)
        self.assertIn('1100.00', content)

    def test_dashboard_reports_simulated_sales_separately(self):
        from .context_processors import admin_dashboard_summary

        Payment.objects.create(
            order=self.order, provider=Payment.Provider.SIMULATED,
            method=Payment.Method.CREDIT_CARD, status=Payment.Status.PAID,
            amount=Decimal('1100.00'),
        )
        request = RequestFactory().get(reverse('admin:index'))
        request.user = self.admin_user
        request.LANGUAGE_CODE = 'en'
        summary = admin_dashboard_summary(request)['store_dashboard']
        self.assertEqual(summary['verified_paid_sales'], Decimal('0.00'))
        self.assertEqual(summary['simulated_paid_total'], Decimal('1100.00'))


@override_settings(DEBUG=True)
class PaymentSimulationTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name_zh='上衣', name_en='Tops', slug='payment-tops')
        self.product = Product.objects.create(
            category=self.category, name_zh='測試上衣', name_en='Payment test top',
            slug='payment-test-top', sku='PAYMENT-TOP-01', price=Decimal('500.00'), stock_quantity=2,
        )
        self.order = Order.objects.create(
            customer_name='Payment Customer', email='payment@example.com', phone='+886 912 345 678',
            shipping_address='Taipei City', shipping_method=Order.ShippingMethod.HOME_DELIVERY,
            shipping_fee=Decimal('100.00'), subtotal=Decimal('500.00'),
        )
        OrderItem.objects.create(
            order=self.order, product=self.product, product_name_zh=self.product.name_zh,
            product_name_en=self.product.name_en, sku=self.product.sku,
            unit_price=Decimal('500.00'), quantity=1,
        )
        session = self.client.session
        session['recent_order_id'] = self.order.pk
        session.save()

    def start_payment(self, method=Payment.Method.CREDIT_CARD):
        return self.client.post(reverse('payment_start', args=[self.order.order_number]), {'method': method})

    def test_simulated_success_saves_payment_and_duplicate_result_is_idempotent(self):
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        start = self.start_payment()
        payment = Payment.objects.get(order=self.order)
        self.assertEqual(payment.provider, Payment.Provider.SIMULATED)
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.amount, Decimal('600.00'))
        self.assertRedirects(start, reverse('simulated_payment', args=[payment.transaction_id]))

        page = self.client.get(reverse('simulated_payment', args=[payment.transaction_id]))
        self.assertContains(page, 'No real payment is made')
        result_url = reverse('payment_simulated_result', args=[payment.transaction_id])
        success = self.client.post(result_url, {'outcome': 'success'})
        self.assertRedirects(success, reverse('customer_order_detail', args=[self.order.order_number]))
        payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(self.order.status, Order.Status.PROCESSING)
        self.assertContains(
            self.client.get(reverse('customer_order_detail', args=[self.order.order_number])),
            'Paid (simulated)',
        )

        self.client.post(result_url, {'outcome': 'success'})
        self.client.post(result_url, {'outcome': 'failure'})
        payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(Payment.objects.filter(order=self.order).count(), 1)
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)

    def test_failed_attempt_can_be_retried_without_creating_duplicate_pending_records(self):
        self.start_payment(Payment.Method.ATM_TRANSFER)
        first_attempt = Payment.objects.get(order=self.order)
        self.client.post(reverse('payment_simulated_result', args=[first_attempt.transaction_id]), {'outcome': 'failure'})
        first_attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(first_attempt.status, Payment.Status.FAILED)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.FAILED)

        retry = self.start_payment(Payment.Method.CONVENIENCE_STORE)
        retry_attempt = Payment.objects.get(order=self.order, status=Payment.Status.PENDING)
        self.assertRedirects(retry, reverse('simulated_payment', args=[retry_attempt.transaction_id]))
        self.start_payment(Payment.Method.CREDIT_CARD)
        self.assertEqual(Payment.objects.filter(order=self.order).count(), 2)
        self.assertEqual(retry_attempt.method, Payment.Method.CONVENIENCE_STORE)

    def test_invalid_outcome_and_unauthorized_order_access_are_rejected(self):
        self.start_payment()
        payment = Payment.objects.get(order=self.order)
        result_url = reverse('payment_simulated_result', args=[payment.transaction_id])
        self.client.post(result_url, {'outcome': 'paid'})
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)

        other_client = self.client_class()
        self.assertEqual(other_client.get(reverse('simulated_payment', args=[payment.transaction_id])).status_code, 404)
        self.assertEqual(other_client.post(result_url, {'outcome': 'success'}).status_code, 404)
        self.assertEqual(self.client.get(reverse('payment_start', args=[self.order.order_number])).status_code, 405)

    def test_order_payment_choice_explains_simulation_and_disables_real_payment(self):
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        page = self.client.get(reverse('customer_order_detail', args=[self.order.order_number]))
        self.assertContains(page, 'Payment Mode Notice')
        self.assertContains(page, 'No real money will be charged')
        self.assertContains(page, 'Continue with Simulated Payment')
        self.assertContains(page, 'Currently Unavailable')
        self.assertContains(page, 'Coming Soon')
        self.assertNotContains(page, 'Pay with ECPay')
        self.assertNotContains(page, 'Pay with NewebPay')

    def test_customer_account_shows_payment_attempt_history(self):
        customer = get_user_model().objects.create_user(
            username='payment-customer', email='payment-customer@example.com', password='Safe-pass-2026'
        )
        self.order.customer = customer
        self.order.save(update_fields=['customer'])
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        self.client.force_login(customer)
        self.start_payment(Payment.Method.ATM_TRANSFER)
        account = self.client.get(reverse('account'))
        self.assertContains(account, 'ATM transfer')
        self.assertContains(account, 'Pending')
        self.assertContains(account, 'Simulation')

    @override_settings(DEBUG=False)
    def test_simulated_payment_is_disabled_outside_development_mode(self):
        self.assertEqual(self.start_payment().status_code, 404)
        self.assertFalse(Payment.objects.exists())

    def test_payment_screen_and_result_route_are_disabled_outside_development_mode(self):
        with override_settings(DEBUG=True):
            self.start_payment()
        payment = Payment.objects.get(order=self.order)
        with override_settings(DEBUG=False):
            self.assertEqual(self.client.get(reverse('simulated_payment', args=[payment.transaction_id])).status_code, 404)
            self.assertEqual(
                self.client.post(reverse('payment_simulated_result', args=[payment.transaction_id]), {'outcome': 'success'}).status_code,
                404,
            )

    def test_admin_can_only_refund_completed_simulated_payments(self):
        self.start_payment()
        payment = Payment.objects.get(order=self.order)
        self.client.post(reverse('payment_simulated_result', args=[payment.transaction_id]), {'outcome': 'success'})
        from django.contrib import admin as django_admin
        from django.test import RequestFactory
        from .admin import OrderAdmin, PaymentAdmin

        admin_user = get_user_model().objects.create_superuser(
            username='payment-admin', email='payment-admin@example.com', password='Payment-admin-pass-123'
        )
        request = RequestFactory().post('/')
        request.user = admin_user
        payment_admin = PaymentAdmin(Payment, django_admin.site)
        payment_admin.simulate_refund(request, Payment.objects.filter(pk=payment.pk))
        payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.REFUNDED)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.REFUNDED)

        order_admin = OrderAdmin(Order, django_admin.site)
        self.client.force_login(admin_user)
        self.assertNotIn('mark_as_paid', order_admin.get_actions(request))
        self.assertEqual(self.client.get(reverse('admin:catalog_payment_changelist')).status_code, 200)
