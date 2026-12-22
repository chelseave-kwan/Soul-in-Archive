from django.db import migrations
from django.db.models import Q


def add_shoes_category(apps, schema_editor):
    Category = apps.get_model('catalog', 'Category')
    categories = Category.objects.using(schema_editor.connection.alias)
    if categories.filter(
        Q(slug__iexact='shoes') | Q(slug__iexact='footwear') |
        Q(name_en__icontains='shoe') | Q(name_en__icontains='footwear') | Q(name_zh__contains='鞋')
    ).exists():
        return
    categories.create(name_zh='鞋子', name_en='Shoes', slug='shoes', sort_order=7)


class Migration(migrations.Migration):
    dependencies = [('catalog', '0018_mascot_characters')]
    operations = [migrations.RunPython(add_shoes_category, migrations.RunPython.noop)]
