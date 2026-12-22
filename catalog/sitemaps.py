from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Category, Product


class StorefrontSitemap(Sitemap):
    """Public pages that customers and search engines can access."""
    changefreq = 'weekly'
    priority = 1

    def items(self):
        return ['home']

    def location(self, item):
        return reverse(item)


class CategorySitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.7

    def items(self):
        return Category.objects.filter(is_active=True)

    def location(self, item):
        return f"{reverse('product_list')}?category={item.slug}"


class ProductSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return Product.objects.filter(is_active=True, category__is_active=True)

    def location(self, item):
        return reverse('product_detail', kwargs={'slug': item.slug})

    def lastmod(self, item):
        return item.updated_at
