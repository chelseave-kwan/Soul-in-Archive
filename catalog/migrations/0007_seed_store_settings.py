from django.db import migrations


def create_default_settings(apps, schema_editor):
    StoreSettings = apps.get_model('catalog', 'StoreSettings')
    StoreSettings.objects.get_or_create(
        pk=1,
        defaults={
            'store_name': 'Soul in Archive',
            'primary_color': '#aa7778',
            'accent_color': '#f1e3df',
        },
    )


class Migration(migrations.Migration):
    dependencies = [('catalog', '0006_storesettings')]

    operations = [migrations.RunPython(create_default_settings, migrations.RunPython.noop)]
