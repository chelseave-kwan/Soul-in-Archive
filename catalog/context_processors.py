from decimal import Decimal

from django.conf import settings
from django.db.models import Sum
from django.urls import reverse


def admin_dashboard_summary(request):
    """Add store totals only to the staff-only Django admin home page."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return {}
    if request.path != reverse('admin:index'):
        return {}

    from .models import Category, CustomerProfile, Order, Payment, Product, StoreSettings

    verified_paid_sales = Payment.objects.filter(
        status=Payment.Status.PAID,
    ).exclude(provider=Payment.Provider.SIMULATED).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    simulated_paid_total = Payment.objects.filter(
        provider=Payment.Provider.SIMULATED,
        status=Payment.Status.PAID,
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    return {
        'store_dashboard': {
            'language': request.LANGUAGE_CODE,
            'store_name': StoreSettings.objects.filter(pk=1).values_list('store_name', flat=True).first() or 'Soul in Archive',
            'product_count': Product.objects.count(),
            'active_product_count': Product.objects.filter(is_active=True).count(),
            'category_count': Category.objects.count(),
            'customer_count': CustomerProfile.objects.count(),
            'order_count': Order.objects.count(),
            'unpaid_order_count': Order.objects.filter(
                payment_status__in=[Order.PaymentStatus.UNPAID, Order.PaymentStatus.FAILED],
            ).count(),
            'pending_payment_count': Payment.objects.filter(status=Payment.Status.PENDING).count(),
            'failed_payment_count': Payment.objects.filter(status=Payment.Status.FAILED).count(),
            'untracked_shipment_count': Order.objects.filter(
                status=Order.Status.SHIPPED, tracking_number=''
            ).count(),
            'verified_paid_sales': verified_paid_sales,
            'simulated_paid_total': simulated_paid_total,
        },
    }


def storefront_settings(request):
    """Make the singleton storefront settings available on customer pages."""
    if request.path.startswith('/admin/'):
        return {}
    from .models import Category, CustomerProfile, FooterSettings, MascotCharacter, MascotSettings, Order, StoreSettings

    profile = None
    if request.user.is_authenticated:
        profile = CustomerProfile.objects.filter(user=request.user).only('profile_image').first()
    store = StoreSettings.objects.filter(pk=1).first()
    order_alerts = []
    if request.user.is_authenticated:
        labels = dict(Order.Status.choices)
        for order in Order.objects.filter(customer=request.user).only('order_number', 'status')[:5]:
            status = labels.get(order.status, order.status).split(' / ')
            order_alerts.append({'number': order.order_number, 'status_zh': status[0], 'status_en': status[-1]})
    promo_alert = bool(store and store.promo_alert_enabled and (store.promo_alert_zh or store.promo_alert_en))
    characters = list(MascotCharacter.objects.all())
    character_map = {character.identity: character for character in characters}
    floating = [character for character in characters if character.is_active
                and character.position != MascotCharacter.Position.INLINE]
    return {
        'store_simulation_enabled': settings.DEBUG,
        'store_settings': store,
        'store_order_alerts': order_alerts,
        'store_has_promo_alert': promo_alert,
        'store_alert_count': len(order_alerts) + int(promo_alert),
        'navigation_categories': Category.objects.filter(is_active=True).exclude(slug__in=['new-arrivals', 'sale']),
        'mascot_settings': MascotSettings.objects.filter(pk=1).first(),
        'mascot_characters': character_map,
        'mascot_character_list': [character_map[key] for key in ('rue', 'mimi', 'noa') if key in character_map],
        'active_mascots': [character_map[key] for key in ('rue', 'mimi', 'noa')
                           if key in character_map and character_map[key].is_active],
        'floating_mascots': floating,
        'has_custom_mascots': any(character.image for character in characters),
        'use_family_lineup': len(character_map) == 3 and all(
            character.is_active and not character.image for character in characters
        ),
        'footer_settings': FooterSettings.objects.filter(pk=1).prefetch_related('link_groups__links').first(),
        'customer_profile': profile,
    }


def admin_store_branding(request):
    """Show the configured shop name in the authenticated admin interface."""
    if not request.path.startswith('/admin/') or not request.user.is_authenticated or not request.user.is_staff:
        return {}
    from .models import StoreSettings

    settings_row = StoreSettings.objects.filter(pk=1).only('store_name').first()
    return {'store_admin_name': settings_row.store_name if settings_row else 'Soul in Archive'}
