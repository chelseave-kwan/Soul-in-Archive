import hashlib
import secrets
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import IntegrityError, transaction
from django.db.models import Avg, F, Q, prefetch_related_objects
from django.db.models.functions import Coalesce
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .forms import (
    CheckoutForm, CustomerAddressForm, CustomerAuthenticationForm, SimulatedPaymentDetailsForm,
    CustomerProfileForm, CustomerRegistrationForm, OrderLookupForm, SimulatedPaymentForm, ProductReviewForm,
)
from .models import Category, CustomerAddress, CustomerProfile, Order, OrderItem, Payment, Product, ProductReview, Voucher
from .taiwan_locations import districts_for_city


CART_SESSION_KEY = 'shopping_cart'
UNPAID_ORDER_EXPIRY = timedelta(minutes=30)


def expire_unpaid_orders():
    """Release checkout reservations on the next store request after expiry."""
    cutoff = timezone.now() - UNPAID_ORDER_EXPIRY
    unpaid = (Order.PaymentStatus.UNPAID, Order.PaymentStatus.FAILED)
    expired_ids = list(Order.objects.filter(
        status=Order.Status.PENDING, payment_status__in=unpaid, created_at__lte=cutoff,
    ).values_list('pk', flat=True))
    for order_id in expired_ids:
        with transaction.atomic():
            # Claim the reservation once, even when requests overlap.
            changed = Order.objects.filter(
                pk=order_id, status=Order.Status.PENDING, payment_status__in=unpaid,
                created_at__lte=cutoff,
            ).update(status=Order.Status.CANCELLED)
            if not changed:
                continue
            quantities = defaultdict(int)
            for product_id, quantity in OrderItem.objects.filter(order_id=order_id).values_list('product_id', 'quantity'):
                if product_id:
                    quantities[product_id] += quantity
            for product_id, quantity in quantities.items():
                Product.objects.filter(pk=product_id).update(stock_quantity=F('stock_quantity') + quantity)
            Payment.objects.filter(order_id=order_id, status=Payment.Status.PENDING).update(
                status=Payment.Status.FAILED, updated_at=timezone.now(),
            )


class CustomerLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = CustomerAuthenticationForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['language'] = get_store_language(self.request)
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['language'] = get_store_language(self.request)
        return context


def customer_register(request):
    language = get_store_language(request)
    if request.user.is_authenticated:
        return redirect('account')
    form = CustomerRegistrationForm(request.POST or None, language=language)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        CustomerProfile.objects.create(user=user, display_name=user.get_username())
        login(request, user)
        messages.success(request, '帳戶已建立，歡迎加入。' if language != 'en' else 'Your account is ready. Welcome!')
        return redirect('account')
    return render(request, 'accounts/register.html', {'language': language, 'form': form})


@require_POST
def customer_logout(request):
    language = get_store_language(request)
    logout(request)
    messages.success(request, '已成功登出。' if language != 'en' else 'You have signed out successfully.')
    return redirect('home')


@login_required
def customer_account(request):
    language = get_store_language(request)
    profile, _ = CustomerProfile.objects.get_or_create(
        user=request.user, defaults={'display_name': request.user.get_username()}
    )
    editing_address = None
    if request.method == 'GET' and request.GET.get('edit_address'):
        editing_address = get_object_or_404(
            CustomerAddress, pk=request.GET['edit_address'], user=request.user
        )
    address_form = CustomerAddressForm(instance=editing_address, language=language)
    profile_form = CustomerProfileForm(instance=profile, language=language)

    if request.method == 'POST' and request.POST.get('action') == 'profile':
        profile_form = CustomerProfileForm(request.POST, request.FILES, instance=profile, language=language)
        if profile_form.is_valid():
            profile_form.save()
            messages.success(request, '個人資料已更新。' if language != 'en' else 'Your profile has been updated.')
            return redirect('account')
    elif request.method == 'POST' and request.POST.get('action') == 'address':
        address_form = CustomerAddressForm(request.POST, language=language)
        if address_form.is_valid():
            address = address_form.save(commit=False)
            address.user = request.user
            if address.is_default or not request.user.shipping_addresses.exists():
                request.user.shipping_addresses.filter(is_default=True).update(is_default=False)
                address.is_default = True
            address.save()
            messages.success(request, '收件地址已儲存。' if language != 'en' else 'Your shipping address has been saved.')
            return redirect('account')
    elif request.method == 'POST' and request.POST.get('action') == 'address_edit':
        editing_address = get_object_or_404(
            CustomerAddress, pk=request.POST.get('address_id'), user=request.user
        )
        address_form = CustomerAddressForm(request.POST, instance=editing_address, language=language)
        if address_form.is_valid():
            address = address_form.save(commit=False)
            if address.is_default:
                request.user.shipping_addresses.filter(is_default=True).exclude(pk=address.pk).update(is_default=False)
            address.save()
            messages.success(request, '收件地址已更新。' if language != 'en' else 'Your shipping address has been updated.')
            return redirect('account')

    orders = list(request.user.store_orders.prefetch_related('items', 'payments')[:20])
    for order in orders:
        order.status_label, order.payment_status_label = order_status_labels(order, language)
        order.shipping_location_label = {
            CustomerAddress.LocationType.HOME: ('Home', '住家'),
            CustomerAddress.LocationType.OFFICE: ('Office / work', '辦公室／工作地點'),
            CustomerAddress.LocationType.BUILDING: ('Building / apartment', '大樓／公寓'),
        }.get(order.shipping_location_type, ('Delivery address', '配送地址'))[0 if language == 'en' else 1]
        order.payment_history = []
        for payment in order.payments.all():
            payment.status_label = payment_status_label(payment.status, language)
            method_labels = {
                Payment.Method.CREDIT_CARD: ('Credit card', '信用卡'),
                Payment.Method.ATM_TRANSFER: ('ATM transfer', 'ATM 轉帳'),
                Payment.Method.CONVENIENCE_STORE: ('Convenience store code', '超商代碼'),
            }
            payment.method_label = method_labels.get(payment.method, (payment.method, payment.method))[0 if language == 'en' else 1]
            payment.store_label = payment.get_simulated_store_display() if payment.simulated_store else ''
            payment.bank_label = payment.get_simulated_bank_code_display() if payment.simulated_bank_code else ''
            order.payment_history.append(payment)

    saved_addresses = request.user.shipping_addresses.all()
    saved_address_data = [
        {
            'id': address.pk, 'recipient_name': address.recipient_name, 'phone': address.phone,
            'postal_code': address.postal_code, 'city': address.city, 'district': address.district,
            'street_address': address.street_address, 'location_type': address.location_type,
            'delivery_note': address.delivery_note,
        }
        for address in saved_addresses
    ]
    return render(request, 'accounts/account.html', {
        'language': language,
        'profile_form': profile_form,
        'address_form': address_form,
        'editing_address': editing_address,
        'addresses': saved_addresses,
        'saved_address_data': saved_address_data,
        'orders': orders,
        'vouchers': Voucher.objects.filter(is_active=True).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=timezone.now()),
            Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()),
        ),
    })


@login_required
@require_POST
def customer_set_default_address(request, address_id):
    language = get_store_language(request)
    address = get_object_or_404(CustomerAddress, pk=address_id, user=request.user)
    with transaction.atomic():
        request.user.shipping_addresses.filter(is_default=True).update(is_default=False)
        address.is_default = True
        address.save(update_fields=['is_default'])
    messages.success(request, '預設地址已更新。' if language != 'en' else 'Your default address has been updated.')
    return redirect('account')


@login_required
@require_POST
def customer_delete_address(request, address_id):
    language = get_store_language(request)
    address = get_object_or_404(CustomerAddress, pk=address_id, user=request.user)
    was_default = address.is_default
    with transaction.atomic():
        address.delete()
        if was_default:
            next_address = request.user.shipping_addresses.order_by('-created_at', '-pk').first()
            if next_address:
                next_address.is_default = True
                next_address.save(update_fields=['is_default'])
    messages.success(request, '收件地址已移除。' if language != 'en' else 'The shipping address has been removed.')
    return redirect('account')


def get_store_language(request):
    """Use Django's language middleware choice for every customer page."""
    return request.LANGUAGE_CODE if request.LANGUAGE_CODE in {'zh-hant', 'en'} else 'zh-hant'


@require_GET
def taiwan_district_options(request):
    """Return the built-in districts for one selected county/city."""
    city = request.GET.get('city', '')
    return JsonResponse({'districts': districts_for_city(city, get_store_language(request))})


def cart_item_count(request):
    cart = request.session.get(CART_SESSION_KEY, {})
    count = 0
    for item in cart.values():
        if isinstance(item, dict):
            try:
                count += max(0, int(item.get('quantity', 0)))
            except (TypeError, ValueError):
                continue
    return count


def cart_context(request):
    cart = request.session.get(CART_SESSION_KEY, {})
    if not isinstance(cart, dict):
        cart = {}
    valid_items = []
    quantities_by_product = defaultdict(int)
    for key, data in cart.items():
        if not isinstance(data, dict):
            continue
        try:
            product_id = int(data.get('product_id'))
            quantity = int(data.get('quantity', 0))
        except (TypeError, ValueError):
            continue
        if quantity < 1:
            continue
        valid_items.append((key, data, product_id, quantity))
        quantities_by_product[product_id] += quantity
    product_ids = quantities_by_product.keys()
    products = Product.objects.filter(pk__in=product_ids).select_related('category')
    product_by_id = {product.pk: product for product in products}
    rows = []
    subtotal = Decimal('0.00')

    for key, data, product_id, quantity in valid_items:
        product = product_by_id.get(product_id)
        price = (product.sale_price if product.sale_price is not None else product.price) if product else Decimal('0.00')
        line_total = price * quantity
        available = bool(
            product and product.is_active and product.category.is_active
            and product.stock_quantity >= quantities_by_product[product_id]
        )
        subtotal += line_total
        rows.append({
            'key': key,
            'product': product,
            'name_zh': product.name_zh if product else data.get('name_zh', '無法提供的商品'),
            'name_en': product.name_en if product else data.get('name_en', 'Unavailable item'),
            'quantity': quantity,
            'size': data.get('size', ''),
            'color': data.get('color', ''),
            'unit_price': price,
            'line_total': line_total,
            'available': available,
        })
    return {'cart_items': rows, 'subtotal': subtotal, 'cart_item_count': cart_item_count(request)}


def home(request):
    expire_unpaid_orders()
    """Show the boutique homepage and the products selected in the admin."""
    language = get_store_language(request)
    context = {
        'language': language,
        'cart_item_count': cart_item_count(request),
        'categories': Category.objects.filter(is_active=True),
        'featured_products': Product.objects.filter(
            is_active=True, category__is_active=True, is_featured=True, stock_quantity__gt=0
        ).select_related('category').prefetch_related('images')[:4],
        'new_products': Product.objects.filter(
            is_active=True, category__is_active=True, is_new_arrival=True, stock_quantity__gt=0
        ).select_related('category').prefetch_related('images')[:4],
    }
    return render(request, 'home.html', context)


def product_list(request):
    """Search, filter, and sort the currently available products."""
    expire_unpaid_orders()
    language = get_store_language(request)
    # An active product belongs in the catalog even when its default stock is 0.
    # The detail page already prevents sold-out items from being added to a cart.
    products = Product.objects.filter(is_active=True, category__is_active=True)

    search_text = request.GET.get('q', '').strip()
    if search_text:
        products = products.filter(
            Q(name_zh__icontains=search_text)
            | Q(name_en__icontains=search_text)
            | Q(sku__icontains=search_text)
            | Q(category__name_zh__icontains=search_text)
            | Q(category__name_en__icontains=search_text)
            | Q(colors__icontains=search_text)
        )

    selected_category = request.GET.get('category', '')
    if selected_category:
        products = products.filter(category__slug=selected_category)

    sale_only = request.GET.get('sale') == '1'
    if sale_only:
        products = products.filter(sale_price__isnull=False)

    new_only = request.GET.get('new') == '1'
    if new_only:
        products = products.filter(is_new_arrival=True)

    def read_price_filter(value):
        try:
            price = Decimal(value)
            return price if price.is_finite() and price >= 0 else None
        except (InvalidOperation, TypeError, ValueError):
            return None

    min_price = read_price_filter(request.GET.get('min_price', '').strip())
    max_price = read_price_filter(request.GET.get('max_price', '').strip())
    if min_price is not None or max_price is not None:
        products = products.annotate(effective_price=Coalesce('sale_price', 'price'))
        if min_price is not None:
            products = products.filter(effective_price__gte=min_price)
        if max_price is not None:
            products = products.filter(effective_price__lte=max_price)

    sort = request.GET.get('sort', 'newest')
    sort_fields = {
        'newest': '-created_at',
        'name': 'name_en',
    }
    products = products.select_related('category').prefetch_related('images')
    if sort in {'price_low', 'price_high'}:
        products = products.annotate(effective_price=Coalesce('sale_price', 'price'))
        products = products.order_by('effective_price' if sort == 'price_low' else '-effective_price', '-created_at', '-pk')
    else:
        products = products.order_by(sort_fields.get(sort, '-created_at'))

    context = {
        'language': language,
        'cart_item_count': cart_item_count(request),
        'products': products,
        'categories': Category.objects.filter(is_active=True),
        'search_text': search_text,
        'selected_category': selected_category,
        'sale_only': sale_only,
        'new_only': new_only,
        'min_price': min_price if min_price is not None else '',
        'max_price': max_price if max_price is not None else '',
        'sort': sort,
        'result_count': products.count(),
    }
    return render(request, 'catalog/product_list.html', context)


def product_suggestions(request):
    """Return a small set of public product suggestions for catalog search."""
    if request.method != 'GET':
        return JsonResponse({'results': []}, status=405)
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'results': []})

    language = get_store_language(request)
    matches = Product.objects.filter(
        is_active=True,
        category__is_active=True,
    ).filter(
        Q(name_zh__icontains=query)
        | Q(name_en__icontains=query)
        | Q(sku__icontains=query)
        | Q(category__name_zh__icontains=query)
        | Q(category__name_en__icontains=query)
        | Q(colors__icontains=query)
    ).select_related('category').order_by('-created_at')[:6]

    results = []
    for product in matches:
        results.append({
            'name': product.name_en if language == 'en' else product.name_zh,
            'category': product.category.name_en if language == 'en' else product.category.name_zh,
            'price': f"NT$ {product.sale_price if product.sale_price is not None else product.price:.0f}",
            'url': f'/products/{product.slug}/',
        })
    return JsonResponse({'results': results})


def guide(request):
    return render(request, 'guide.html', {
        'language': get_store_language(request),
        'cart_item_count': cart_item_count(request),
    })


def product_detail(request, slug):
    expire_unpaid_orders()
    language = get_store_language(request)
    product = get_object_or_404(
        Product.objects.select_related('category').prefetch_related('images'),
        slug=slug,
        is_active=True,
        category__is_active=True,
    )
    sizes = [value.strip() for value in product.sizes.split(',') if value.strip()]
    colors = [value.strip() for value in product.colors.split(',') if value.strip()]
    review_form = ProductReviewForm(language=language, user=request.user, product=product) if request.user.is_authenticated else None
    can_review = bool(review_form and review_form.fields['order'].queryset.exists())
    rating = product.reviews.aggregate(average=Avg('rating'))
    return render(request, 'catalog/product_detail.html', {
        'language': language,
        'cart_item_count': cart_item_count(request),
        'product': product,
        'sizes': sizes,
        'colors': colors,
        'review_form': review_form,
        'can_review': can_review,
        'reviews': product.reviews.select_related('user', 'order'),
        'rating_average': rating['average'],
    })


@login_required
@require_POST
def submit_product_review(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True, category__is_active=True)
    language = get_store_language(request)
    form = ProductReviewForm(request.POST, language=language, user=request.user, product=product)
    if form.is_valid():
        with transaction.atomic():
            order = Order.objects.select_for_update().filter(
                pk=form.cleaned_data['order'].pk, customer=request.user, status=Order.Status.COMPLETED,
            ).first()
            eligible = order and order.items.filter(product=product).exists()
            if eligible:
                _, created = ProductReview.objects.get_or_create(
                    product=product, user=request.user, order=order,
                    defaults={'rating': form.cleaned_data['rating'], 'comment': form.cleaned_data['comment']},
                )
        if eligible:
            if created:
                messages.success(request, 'Review saved.' if language == 'en' else '評論已儲存。')
            else:
                messages.info(request, 'This purchase has already been reviewed.' if language == 'en' else '此筆購買紀錄已完成評論。')
        else:
            messages.error(request, 'A completed purchase is required to review.' if language == 'en' else '僅能評論已完成訂單中的商品。')
    else:
        messages.error(request, 'Please select an eligible completed order and check your review.' if language == 'en' else '請選擇可評論的已完成訂單，並確認評分及評論內容。')
    return redirect('product_detail', slug=slug)


@require_POST
def cart_add(request, slug):
    expire_unpaid_orders()
    language = get_store_language(request)
    product = get_object_or_404(Product, slug=slug, is_active=True, category__is_active=True)
    if product.stock_quantity < 1:
        messages.error(request, '此商品目前沒有庫存。' if language != 'en' else 'This item is currently out of stock.')
        return redirect('product_detail', slug=slug)

    valid_sizes = [value.strip() for value in product.sizes.split(',') if value.strip()]
    valid_colors = [value.strip() for value in product.colors.split(',') if value.strip()]
    size = request.POST.get('size', '').strip()
    color = request.POST.get('color', '').strip()
    try:
        quantity = int(request.POST.get('quantity', '1'))
    except (TypeError, ValueError):
        quantity = 0

    if (valid_sizes and size not in valid_sizes) or (not valid_sizes and size):
        messages.error(request, '請選擇有效尺寸。' if language != 'en' else 'Choose a valid size.')
        return redirect('product_detail', slug=slug)
    if (valid_colors and color not in valid_colors) or (not valid_colors and color):
        messages.error(request, '請選擇有效顏色。' if language != 'en' else 'Choose a valid color.')
        return redirect('product_detail', slug=slug)
    if quantity < 1 or quantity > product.stock_quantity:
        messages.error(request, '數量超過目前庫存，請重新選擇。' if language != 'en' else 'That quantity is not available. Please choose a smaller amount.')
        return redirect('product_detail', slug=slug)

    variant = f'{size}|{color}'
    variant_hash = hashlib.sha256(variant.encode('utf-8')).hexdigest()[:10]
    key = f'{product.pk}-{variant_hash}'
    cart = request.session.get(CART_SESSION_KEY, {})
    if not isinstance(cart, dict):
        cart = {}
    product_quantity_in_cart = 0
    for cart_item in cart.values():
        if isinstance(cart_item, dict) and str(cart_item.get('product_id')) == str(product.pk):
            try:
                product_quantity_in_cart += int(cart_item.get('quantity', 0))
            except (TypeError, ValueError):
                continue
    previous_quantity = cart.get(key, {}).get('quantity', 0)
    try:
        previous_quantity = int(previous_quantity)
    except (TypeError, ValueError):
        previous_quantity = 0
    if product_quantity_in_cart + quantity > product.stock_quantity:
        messages.error(request, '購物車中的數量將超過庫存。' if language != 'en' else 'Your cart would exceed the available stock.')
        return redirect('product_detail', slug=slug)

    cart[key] = {
        'product_id': product.pk,
        'name_zh': product.name_zh,
        'name_en': product.name_en,
        'size': size,
        'color': color,
        'quantity': previous_quantity + quantity,
    }
    request.session[CART_SESSION_KEY] = cart
    messages.success(request, '已加入購物車。' if language != 'en' else 'Added to your cart.')
    return redirect('cart')


def cart_view(request):
    language = get_store_language(request)
    context = {'language': language, **cart_context(request)}
    return render(request, 'orders/cart.html', context)


@require_POST
def cart_update(request):
    language = get_store_language(request)
    key = request.POST.get('cart_key', '')
    cart = request.session.get(CART_SESSION_KEY, {})
    if not isinstance(cart, dict):
        cart = {}
    item = cart.get(key)
    if not item:
        return redirect('cart')
    try:
        quantity = int(request.POST.get('quantity', '0'))
        product = Product.objects.get(pk=item.get('product_id'), is_active=True, category__is_active=True)
    except (TypeError, ValueError, Product.DoesNotExist):
        messages.error(request, '商品目前無法更新。' if language != 'en' else 'This item can no longer be updated.')
        return redirect('cart')
    other_quantity = 0
    for other_key, other_item in cart.items():
        if other_key != key and isinstance(other_item, dict) and str(other_item.get('product_id')) == str(product.pk):
            try:
                other_quantity += int(other_item.get('quantity', 0))
            except (TypeError, ValueError):
                continue
    if quantity < 1 or quantity + other_quantity > product.stock_quantity:
        messages.error(request, '請輸入有效且不超過庫存的數量。' if language != 'en' else 'Enter a quantity within the available stock.')
    else:
        item['quantity'] = quantity
        cart[key] = item
        request.session[CART_SESSION_KEY] = cart
        messages.success(request, '購物車已更新。' if language != 'en' else 'Your cart has been updated.')
    return redirect('cart')


@require_POST
def cart_remove(request, item_key):
    language = get_store_language(request)
    cart = request.session.get(CART_SESSION_KEY, {})
    if not isinstance(cart, dict):
        cart = {}
    cart.pop(item_key, None)
    request.session[CART_SESSION_KEY] = cart
    messages.success(request, '已從購物袋移除。' if language != 'en' else 'Item removed from your bag.')
    return redirect('cart')


class CartStockError(Exception):
    pass


def checkout(request):
    expire_unpaid_orders()
    language = get_store_language(request)
    context = cart_context(request)
    if not context['cart_items']:
        messages.info(request, '購物袋目前是空的。' if language != 'en' else 'Your bag is empty.')
        return redirect('cart')

    initial = {}
    voucher_action = request.POST.get('voucher_action') if request.method == 'POST' else None
    if voucher_action:
        if voucher_action == 'remove':
            request.session.pop('voucher_code', None)
        elif voucher_action == 'apply':
            code = request.POST.get('voucher_code', '').strip().upper()
            candidate = Voucher.objects.filter(code=code).first() if code else None
            if candidate and candidate.discount_for(context['subtotal'], timezone.now()) > 0:
                request.session['voucher_code'] = candidate.code
            else:
                request.session.pop('voucher_code', None)
                messages.error(request, 'This voucher is unavailable or its minimum spend is not met.' if language == 'en' else '折價券無法使用或未達最低消費金額。')
    voucher = Voucher.objects.filter(code=request.session.get('voucher_code', '')).first()
    discount = voucher.discount_for(context['subtotal'], timezone.now()) if voucher else Decimal('0.00')
    if not discount:
        if request.session.get('voucher_code') and request.method == 'POST' and not voucher_action:
            request.session.pop('voucher_code', None)
            messages.error(request, 'Your voucher is no longer available. Please review your total.' if language == 'en' else '折價券已無法使用，請重新確認訂單總額。')
            return redirect('checkout')
        request.session.pop('voucher_code', None)
        voucher = None
    saved_addresses = []
    if request.user.is_authenticated:
        profile = CustomerProfile.objects.filter(user=request.user).first()
        default_address = request.user.shipping_addresses.filter(is_default=True).first()
        saved_addresses = list(request.user.shipping_addresses.all())
        initial = {
            'customer_name': (default_address.recipient_name if default_address else '') or (profile.display_name if profile else ''),
            'email': request.user.email,
            'phone': (default_address.phone if default_address else '') or (profile.phone if profile else ''),
            'saved_address': default_address.pk if default_address else '',
            'postal_code': default_address.postal_code if default_address else '',
            'city': default_address.city if default_address else '',
            'district': default_address.district if default_address else '',
            'street_address': default_address.street_address if default_address else '',
            'location_type': default_address.location_type if default_address else CustomerAddress.LocationType.HOME,
            'delivery_note': default_address.delivery_note if default_address else '',
            # Keep the legacy combined field populated for browser helpers and
            # older clients while the visible form uses structured fields.
            'shipping_address': default_address.formatted_address if default_address else '',
        }
    if voucher_action:
        initial.update(request.POST.dict())
    initial.setdefault('shipping_method', Order.ShippingMethod.HOME_DELIVERY)
    form = CheckoutForm(
        None if voucher_action else (request.POST or None), language=language, initial=initial,
        subtotal=context['subtotal'], user=request.user,
    )
    selected_shipping_method = form['shipping_method'].value() or Order.ShippingMethod.HOME_DELIVERY
    shipping_fee = Order.calculate_shipping_fee(selected_shipping_method, context['subtotal'])
    context.update({
        'shipping_fee': shipping_fee,
        'order_total': context['subtotal'] + shipping_fee - discount,
        'voucher': voucher, 'discount': discount,
        'shipping_threshold': Order.FREE_SHIPPING_THRESHOLD,
        'home_delivery_fee': Order.HOME_DELIVERY_FEE,
        'convenience_store_fee': Order.CONVENIENCE_STORE_FEE,
    })
    if request.method == 'POST' and not voucher_action and form.is_valid():
        if any(not item['available'] for item in context['cart_items']):
            messages.error(request, '購物袋中的商品庫存已變動，請先更新購物袋。' if language != 'en' else 'Stock changed for an item. Please review your bag before checking out.')
            return redirect('cart')

        quantities_by_product = defaultdict(int)
        for item in context['cart_items']:
            quantities_by_product[item['product'].pk] += item['quantity']

        try:
            with transaction.atomic():
                current_products = {
                    product.pk: product
                    for product in Product.objects.select_for_update().filter(
                        pk__in=quantities_by_product, is_active=True, category__is_active=True
                    ).order_by('pk')
                }
                if len(current_products) != len(quantities_by_product):
                    raise CartStockError
                for product_id, total_quantity in quantities_by_product.items():
                    if current_products[product_id].stock_quantity < total_quantity:
                        raise CartStockError

                subtotal = Decimal('0.00')
                for item in context['cart_items']:
                    product = current_products[item['product'].pk]
                    item['product'] = product
                    item['unit_price'] = product.sale_price if product.sale_price is not None else product.price
                    subtotal += item['unit_price'] * item['quantity']

                shipping_fee = Order.calculate_shipping_fee(
                    form.cleaned_data['shipping_method'], subtotal
                )
                current_voucher = Voucher.objects.filter(code=voucher.code).first() if voucher else None
                current_discount = current_voucher.discount_for(subtotal, timezone.now()) if current_voucher else Decimal('0.00')
                if voucher and not current_discount:
                    request.session.pop('voucher_code', None)
                    messages.error(request, 'Your voucher is no longer available.' if language == 'en' else '折價券已無法使用。')
                    return redirect('checkout')

                address_fields = {
                    field: form.cleaned_data[field]
                    for field in ('postal_code', 'city', 'district', 'street_address', 'location_type', 'delivery_note')
                }
                shipping_address = ' '.join(
                    value for value in (
                        address_fields['postal_code'], address_fields['city'], address_fields['district'],
                        address_fields['street_address'],
                    ) if value
                )

                order = Order.objects.create(
                    customer=request.user if request.user.is_authenticated else None,
                    customer_name=form.cleaned_data['customer_name'],
                    email=form.cleaned_data['email'],
                    phone=form.cleaned_data['phone'],
                    shipping_address=shipping_address,
                    shipping_method=form.cleaned_data['shipping_method'],
                    shipping_postal_code=address_fields['postal_code'],
                    shipping_city=address_fields['city'],
                    shipping_district=address_fields['district'],
                    shipping_street_address=address_fields['street_address'],
                    shipping_location_type=address_fields['location_type'],
                    shipping_delivery_note=address_fields['delivery_note'],
                    shipping_fee=shipping_fee,
                    subtotal=subtotal,
                    voucher=current_voucher if current_discount else None,
                    voucher_code=current_voucher.code if current_discount else '',
                    discount_amount=current_discount,
                )
                if (
                    request.user.is_authenticated
                    and form.cleaned_data.get('save_address')
                    and not form.cleaned_data.get('saved_address')
                ):
                    make_default = not request.user.shipping_addresses.exists()
                    if make_default:
                        request.user.shipping_addresses.filter(is_default=True).update(is_default=False)
                    CustomerAddress.objects.create(
                        user=request.user,
                        recipient_name=form.cleaned_data['customer_name'],
                        phone=form.cleaned_data['phone'],
                        postal_code=address_fields['postal_code'],
                        city=address_fields['city'],
                        district=address_fields['district'],
                        street_address=address_fields['street_address'],
                        location_type=address_fields['location_type'],
                        delivery_note=address_fields['delivery_note'],
                        is_default=make_default,
                    )
                for item in context['cart_items']:
                    product = item['product']
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        product_name_zh=product.name_zh,
                        product_name_en=product.name_en,
                        sku=product.sku,
                        size=item['size'],
                        color=item['color'],
                        unit_price=item['unit_price'],
                        quantity=item['quantity'],
                    )
                for product_id, total_quantity in quantities_by_product.items():
                    changed = Product.objects.filter(
                        pk=product_id, is_active=True, category__is_active=True,
                        stock_quantity__gte=total_quantity
                    ).update(stock_quantity=F('stock_quantity') - total_quantity)
                    if changed != 1:
                        raise CartStockError
        except CartStockError:
            messages.error(request, '商品庫存剛剛更新，請重新確認購物袋。' if language != 'en' else 'Stock just changed. Please review your bag again.')
            return redirect('cart')

        request.session.pop(CART_SESSION_KEY, None)
        request.session.pop('voucher_code', None)
        request.session['recent_order_id'] = order.pk
        messages.success(request, '訂單已建立，付款狀態為待付款。' if language != 'en' else 'Your order is placed. Payment is currently pending.')
        return redirect('order_confirmation', order_number=order.order_number)

    saved_address_data = [
        {
            'id': address.pk, 'recipient_name': address.recipient_name, 'phone': address.phone,
            'postal_code': address.postal_code, 'city': address.city, 'district': address.district,
            'street_address': address.street_address, 'location_type': address.location_type,
            'delivery_note': address.delivery_note,
        }
        for address in saved_addresses
    ]
    context.update({'language': language, 'form': form, 'saved_address_data': saved_address_data})
    return render(request, 'orders/checkout.html', context)


def order_confirmation(request, order_number):
    language = get_store_language(request)
    order = get_authorized_order(request, order_number)
    prefetch_related_objects([order], 'items')
    status, payment_status = order_status_labels(order, language)
    return render(request, 'orders/confirmation.html', {
        'language': language,
        'order': order,
        'status_label': status,
        'payment_status_label': payment_status,
    })


def order_status_labels(order, language):
    if language == 'en':
        status_labels = {
            Order.Status.PENDING: 'Pending',
            Order.Status.PROCESSING: 'Processing',
            Order.Status.SHIPPED: 'Shipped',
            Order.Status.COMPLETED: 'Completed',
            Order.Status.CANCELLED: 'Cancelled',
        }
        payment_labels = {
            Order.PaymentStatus.UNPAID: 'Unpaid',
            Order.PaymentStatus.FAILED: 'Failed',
            Order.PaymentStatus.PAID: 'Paid',
            Order.PaymentStatus.REFUNDED: 'Refunded',
        }
    else:
        status_labels = {
            Order.Status.PENDING: '待處理',
            Order.Status.PROCESSING: '準備中',
            Order.Status.SHIPPED: '已寄出',
            Order.Status.COMPLETED: '已完成',
            Order.Status.CANCELLED: '已取消',
        }
        payment_labels = {
            Order.PaymentStatus.UNPAID: '待付款',
            Order.PaymentStatus.FAILED: '付款失敗',
            Order.PaymentStatus.PAID: '已付款',
            Order.PaymentStatus.REFUNDED: '已退款',
        }
    payment = order.payments.order_by('-created_at', '-pk').first()
    if payment and payment.provider == Payment.Provider.SIMULATED:
        displayed_payment_status = payment_status_label(payment.status, language)
    else:
        displayed_payment_status = payment_labels.get(order.payment_status, order.payment_status)
    return status_labels.get(order.status, order.status), displayed_payment_status


def get_authorized_order(request, order_number):
    """Hide an order unless this session or signed-in customer is allowed to view it."""
    order = get_object_or_404(Order, order_number=order_number)
    authorized_orders = request.session.get('authorized_order_numbers', [])
    if not isinstance(authorized_orders, list):
        authorized_orders = []
    allowed = (
        request.session.get('recent_order_id') == order.pk
        or str(order.order_number) in authorized_orders
        or (request.user.is_authenticated and order.customer_id == request.user.pk)
    )
    if not allowed:
        raise Http404
    return order


@require_POST
def start_simulated_payment(request, order_number):
    if not settings.DEBUG:
        raise Http404
    expire_unpaid_orders()
    language = get_store_language(request)
    order = get_authorized_order(request, order_number)
    form = SimulatedPaymentForm(request.POST, language=language)
    if not form.is_valid():
        messages.error(request, '請選擇有效的模擬付款方式。' if language != 'en' else 'Choose a valid simulated payment method.')
        return redirect('customer_order_detail', order_number=order.order_number)
    if order.status == Order.Status.CANCELLED or order.payment_status in {
        Order.PaymentStatus.PAID, Order.PaymentStatus.REFUNDED,
    }:
        messages.info(request, '此訂單目前無法付款。' if language != 'en' else 'This order cannot accept another payment.')
        return redirect('customer_order_detail', order_number=order.order_number)

    try:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order.pk)
            if order.status == Order.Status.CANCELLED or order.payment_status in {
                Order.PaymentStatus.PAID, Order.PaymentStatus.REFUNDED,
            }:
                messages.info(request, '此訂單目前無法付款。' if language != 'en' else 'This order cannot accept another payment.')
                return redirect('customer_order_detail', order_number=order.order_number)
            payment = order.payments.filter(status=Payment.Status.PENDING).first()
            if payment is None:
                payment = Payment.objects.create(
                    order=order,
                    provider=Payment.Provider.SIMULATED,
                    method=form.cleaned_data['method'],
                    amount=order.total_amount,
                )
    except IntegrityError:
        # A concurrent retry may have created the order's single pending attempt.
        payment = Payment.objects.get(order=order, status=Payment.Status.PENDING)
    return redirect('simulated_payment', transaction_id=payment.transaction_id)


def simulated_payment(request, transaction_id):
    if not settings.DEBUG:
        raise Http404
    expire_unpaid_orders()
    language = get_store_language(request)
    payment = get_object_or_404(Payment.objects.select_related('order'), transaction_id=transaction_id)
    get_authorized_order(request, payment.order.order_number)
    payment_form = None
    if payment.status == Payment.Status.PENDING:
        payment_form = SimulatedPaymentDetailsForm(method=payment.method, language=language)
    return render(request, 'orders/simulated_payment.html', {
        'language': language,
        'payment': payment,
        'order': payment.order,
        'payment_form': payment_form,
        'payment_status_label': payment_status_label(payment.status, language),
    })


def payment_status_label(status, language):
    labels = {
        Payment.Status.PENDING: ('Pending', '待付款'),
        Payment.Status.PAID: ('Paid (simulated)', '已付款（模擬）'),
        Payment.Status.FAILED: ('Failed (simulated)', '付款失敗（模擬）'),
        Payment.Status.REFUNDED: ('Refunded (simulated)', '已退款（模擬）'),
    }
    english, chinese = labels.get(status, (status, status))
    return english if language == 'en' else chinese


@require_POST
def simulate_payment_result(request, transaction_id):
    if not settings.DEBUG:
        raise Http404
    expire_unpaid_orders()
    language = get_store_language(request)
    payment = get_object_or_404(Payment.objects.select_related('order'), transaction_id=transaction_id)
    order = get_authorized_order(request, payment.order.order_number)
    outcome = request.POST.get('outcome')
    if outcome not in {'success', 'failure'}:
        messages.error(request, '無效的模擬付款結果。' if language != 'en' else 'Invalid simulated payment result.')
        return redirect('simulated_payment', transaction_id=payment.transaction_id)

    details_form = None
    legacy_demo_confirmation = not any(
        name in request.POST for name in ('store', 'bank_code', 'card_number', 'expiry', 'cvv', 'cardholder')
    )
    if outcome == 'success' and not legacy_demo_confirmation:
        details_form = SimulatedPaymentDetailsForm(request.POST, method=payment.method, language=language)
        if not details_form.is_valid():
            # Do not echo card number or security code back into HTML after a
            # validation error; the demo form must never retain these values.
            safe_post = request.POST.copy()
            safe_post['card_number'] = ''
            safe_post['cvv'] = ''
            details_form.data = safe_post
            return render(request, 'orders/simulated_payment.html', {
                'language': language,
                'payment': payment,
                'order': order,
                'payment_form': details_form,
                'payment_status_label': payment_status_label(payment.status, language),
            }, status=400)

    result_saved = False
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.provider == Payment.Provider.SIMULATED and payment.status == Payment.Status.PENDING and order.status != Order.Status.CANCELLED and order.payment_status not in {
            Order.PaymentStatus.PAID, Order.PaymentStatus.REFUNDED,
        }:
            update_fields = ['status', 'updated_at']
            if outcome == 'success':
                if details_form is not None:
                    details = details_form.cleaned_data
                    if payment.method == Payment.Method.CONVENIENCE_STORE:
                        payment.simulated_store = details['store']
                        payment.simulation_due_at = timezone.now() + timedelta(days=7)
                        update_fields.extend(['simulated_store', 'simulation_due_at'])
                    elif payment.method == Payment.Method.ATM_TRANSFER:
                        payment.simulated_bank_code = details['bank_code']
                        payment.simulation_due_at = timezone.now() + timedelta(days=2)
                        update_fields.extend(['simulated_bank_code', 'simulation_due_at'])
                    if payment.method in {Payment.Method.CONVENIENCE_STORE, Payment.Method.ATM_TRANSFER}:
                        # The reserved-looking demo prefix helps make the
                        # generated number visibly distinct from a bank code.
                        payment.simulation_reference = f'999{secrets.randbelow(10**11):011d}'
                        update_fields.append('simulation_reference')
                payment.status = Payment.Status.PAID
                order.payment_status = Order.PaymentStatus.PAID
                if order.status == Order.Status.PENDING:
                    order.status = Order.Status.PROCESSING
            else:
                payment.status = Payment.Status.FAILED
                order.payment_status = Order.PaymentStatus.FAILED
            payment.save(update_fields=update_fields)
            order.save(update_fields=['payment_status', 'status'])
            result_saved = True
    if not result_saved:
        messages.info(request, '此測試付款已完成或訂單已取消，狀態沒有變更。' if language != 'en' else 'This test payment is already finished or the order was cancelled. No status changed.')
    elif outcome == 'success' and language == 'en':
        messages.success(request, 'Payment confirmed for this simulation only. No money was charged.')
    elif outcome == 'success':
        messages.success(request, '模擬付款已確認，沒有收取任何款項。')
    elif language == 'en':
        messages.info(request, 'The simulated payment was marked as failed. No money was charged.')
    else:
        messages.info(request, '模擬付款已標記為失敗，沒有收取任何款項。')
    return redirect('customer_order_detail', order_number=order.order_number)


def order_lookup(request):
    language = get_store_language(request)
    form = OrderLookupForm(request.POST or None, language=language)
    if request.method == 'POST' and form.is_valid():
        order = Order.objects.filter(
            order_number=form.cleaned_data['order_number'],
            email__iexact=form.cleaned_data['email'],
        ).first()
        if order is None:
            form.add_error(None, '找不到符合的訂單，請確認訂單編號與電子郵件。' if language != 'en' else 'No order matched those details. Check the order number and email.')
        else:
            authorized = request.session.get('authorized_order_numbers', [])
            order_token = str(order.order_number)
            if order_token not in authorized:
                authorized.append(order_token)
            request.session['authorized_order_numbers'] = authorized[-20:]
            return redirect('customer_order_detail', order_number=order.order_number)
    return render(request, 'orders/order_lookup.html', {'language': language, 'form': form})


def customer_order_detail(request, order_number):
    expire_unpaid_orders()
    language = get_store_language(request)
    order_token = str(order_number)
    authorized_orders = request.session.get('authorized_order_numbers', [])
    recent_order_id = request.session.get('recent_order_id')
    order_query = Order.objects.prefetch_related('items').filter(order_number=order_number)
    access = Q(order_number__in=authorized_orders)
    if recent_order_id:
        access |= Q(pk=recent_order_id)
    if request.user.is_authenticated:
        access |= Q(customer=request.user)
    order_query = order_query.filter(access)
    order = get_object_or_404(order_query)
    status, payment_status = order_status_labels(order, language)
    latest_payment = order.payments.order_by('-created_at', '-pk').first()
    return render(request, 'orders/customer_order_detail.html', {
        'language': language,
        'order': order,
        'status_label': status,
        'payment_status_label': payment_status,
        'latest_payment': latest_payment,
    })


def store_info(request, page):
    titles = {
        'help': ('Help', '購物協助'),
        'privacy': ('Privacy Policy', '隱私政策'),
        'about': ('About Us', '關於我們'),
        'contact': ('Contact Us', '聯絡我們'),
        'region': ('Region / Currency', '地區／貨幣'),
    }
    if page not in titles:
        raise Http404
    language = get_store_language(request)
    if page == 'region' and request.method == 'POST':
        if request.POST.get('region') == 'TW-TWD':
            request.session['store_region'] = 'TW-TWD'
            return redirect('store_info', page='region')
    return render(request, 'store_info.html', {
        'language': language, 'page': page,
        'page_title': titles[page][0 if language == 'en' else 1],
    })
