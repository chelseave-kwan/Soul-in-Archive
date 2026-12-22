"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.http import HttpResponse
from django.urls import include, path, re_path, reverse

from catalog.views import (
    CustomerLoginView, cart_add, cart_remove, cart_update, cart_view, checkout, customer_account,
    customer_delete_address, customer_logout, customer_order_detail, customer_register,
    customer_set_default_address, guide, home, order_confirmation, order_lookup, product_detail, product_list,
    product_suggestions, simulated_payment, simulate_payment_result, start_simulated_payment,
    taiwan_district_options, store_info, submit_product_review,
)
from catalog.error_views import bad_request, page_not_found, permission_denied, server_error
from catalog.sitemaps import CategorySitemap, ProductSitemap, StorefrontSitemap

handler400 = bad_request
handler403 = permission_denied
handler404 = page_not_found
handler500 = server_error


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse('sitemap'))
    content = '\n'.join([
        'User-agent: *',
        'Allow: /',
        'Disallow: /admin/',
        'Disallow: /account/',
        'Disallow: /cart/',
        'Disallow: /checkout/',
        'Disallow: /orders/',
        'Disallow: /payments/',
        f'Sitemap: {sitemap_url}',
        '',
    ])
    return HttpResponse(content, content_type='text/plain; charset=utf-8')


sitemaps = {
    'store': StorefrontSitemap,
    'categories': CategorySitemap,
    'products': ProductSitemap,
}

urlpatterns = [
    path('robots.txt', robots_txt, name='robots_txt'),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='sitemap'),
    path('i18n/', include('django.conf.urls.i18n')),
    path('admin/', admin.site.urls),
    path('accounts/register/', customer_register, name='register'),
    path('accounts/login/', CustomerLoginView.as_view(), name='login'),
    path('accounts/logout/', customer_logout, name='logout'),
    path('accounts/password-reset/', auth_views.PasswordResetView.as_view(
        template_name='accounts/password_reset.html',
        email_template_name='registration/password_reset_email.html',
        subject_template_name='registration/password_reset_subject.txt',
    ), name='password_reset'),
    path('accounts/password-reset/sent/', auth_views.PasswordResetDoneView.as_view(
        template_name='accounts/password_reset_done.html',
    ), name='password_reset_done'),
    path('accounts/password-reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='accounts/password_reset_confirm.html',
    ), name='password_reset_confirm'),
    path('accounts/password-reset/complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='accounts/password_reset_complete.html',
    ), name='password_reset_complete'),
    path('account/', customer_account, name='account'),
    path('account/addresses/<int:address_id>/default/', customer_set_default_address, name='account_set_default_address'),
    path('account/addresses/<int:address_id>/delete/', customer_delete_address, name='account_delete_address'),
    path('locations/districts/', taiwan_district_options, name='taiwan_district_options'),
    path('guide/', guide, name='guide'),
    re_path(r'^(?P<page>help|privacy|about|contact|region)/$', store_info, name='store_info'),

    path('', home, name='home'),
    path('products/suggestions/', product_suggestions, name='product_suggestions'),
    path('products/', product_list, name='product_list'),
    path('products/<slug:slug>/', product_detail, name='product_detail'),
    path('products/<slug:slug>/review/', submit_product_review, name='submit_product_review'),
    path('cart/', cart_view, name='cart'),
    path('cart/add/<slug:slug>/', cart_add, name='cart_add'),
    path('cart/update/', cart_update, name='cart_update'),
    path('cart/remove/<str:item_key>/', cart_remove, name='cart_remove'),
    path('checkout/', checkout, name='checkout'),
    path('orders/<uuid:order_number>/confirmation/', order_confirmation, name='order_confirmation'),
    path('orders/<uuid:order_number>/pay/', start_simulated_payment, name='payment_start'),
    path('payments/<uuid:transaction_id>/simulate/', simulated_payment, name='simulated_payment'),
    path('payments/<uuid:transaction_id>/result/', simulate_payment_result, name='payment_simulated_result'),
    path('orders/lookup/', order_lookup, name='order_lookup'),
    path('orders/<uuid:order_number>/', customer_order_detail, name='customer_order_detail'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
