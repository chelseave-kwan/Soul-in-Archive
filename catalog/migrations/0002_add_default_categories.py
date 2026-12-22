from django.db import migrations


def add_categories(apps, schema_editor):
    Category = apps.get_model('catalog', 'Category')
    categories = [
        ('上衣', 'Tops', 'tops'),
        ('外套', 'Outerwear', 'outerwear'),
        ('褲子', 'Pants', 'pants'),
        ('裙子', 'Skirts', 'skirts'),
        ('洋裝', 'Dresses', 'dresses'),
        ('襯衫', 'Shirts', 'shirts'),
        ('配件', 'Accessories', 'accessories'),
        ('新品', 'New Arrivals', 'new-arrivals'),
        ('特價商品', 'Sale', 'sale'),
    ]
    for order, (name_zh, name_en, slug) in enumerate(categories):
        Category.objects.get_or_create(
            slug=slug,
            defaults={
                'name_zh': name_zh,
                'name_en': name_en,
                'sort_order': order,
            },
        )


def remove_default_categories(apps, schema_editor):
    Category = apps.get_model('catalog', 'Category')
    Category.objects.filter(slug__in=[
        'tops', 'outerwear', 'pants', 'skirts', 'dresses', 'shirts',
        'accessories', 'new-arrivals', 'sale',
    ]).delete()


class Migration(migrations.Migration):
    dependencies = [('catalog', '0001_initial')]

    operations = [migrations.RunPython(add_categories, remove_default_categories)]
