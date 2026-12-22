"""Create illustrative store data without replacing existing records."""

from getpass import getpass
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from PIL import Image, ImageDraw

from catalog.models import (
    Category, CustomerProfile, FooterLink, FooterLinkGroup, FooterSettings,
    MascotCharacter, StoreSettings, Product, ProductImage,
)


CATEGORIES = (
    ('tops', '上衣', 'Tops'),
    ('outerwear', '外套', 'Outerwear'),
    ('pants', '褲子', 'Pants'),
    ('skirts', '裙子', 'Skirts'),
    ('dresses', '洋裝', 'Dresses'),
    ('shirts', '襯衫', 'Shirts'),
    ('accessories', '配件', 'Accessories'),
    ('shoes', '鞋子', 'Shoes'),
    ('new-arrivals', '新品', 'New Arrivals'),
    ('sale', '特價商品', 'Sale'),
)

PRODUCTS = (
    ('knit-top', 'tops', '柔軟針織上衣', 'Soft Knit Top', '890', 'S, M, L', '奶油白, Cream', '#d6a6a4'),
    ('short-jacket', 'outerwear', '短版外套', 'Cropped Jacket', '1680', 'S, M, L', '米色, Beige', '#b9957d'),
    ('straight-pants', 'pants', '直筒長褲', 'Straight Pants', '1180', 'S, M, L', '灰色, Gray', '#99908c'),
    ('pleated-skirt', 'skirts', '百褶裙', 'Pleated Skirt', '980', 'S, M, L', '藕粉, Dusty Pink', '#c5949d'),
    ('day-dress', 'dresses', '日常洋裝', 'Day Dress', '1580', 'S, M, L', '奶油白, Cream', '#d9b4a7'),
    ('cotton-shirt', 'shirts', '棉質襯衫', 'Cotton Shirt', '1080', 'S, M, L', '白色, White', '#d2c5b4'),
    ('mini-bag', 'accessories', '小巧提袋', 'Mini Bag', '790', 'One size', '棕色, Brown', '#a77964'),
    ('ballet-flats', 'shoes', '芭蕾平底鞋', 'Ballet Flats', '1290', '36, 37, 38, 39', '粉色, Pink', '#c9979a'),
)


def illustration(kind, color):
    """Draw original sample product artwork for the demo catalog."""
    image = Image.new('RGB', (600, 760), '#f8f1eb')
    draw = ImageDraw.Draw(image)
    edge = '#765e56'
    draw.ellipse((105, 642, 495, 675), fill='#eaded5')

    def shape(points):
        draw.polygon(points, fill=color, outline=edge, width=4)

    if kind in ('knit-top', 'short-jacket', 'cotton-shirt'):
        shape([(205, 165), (255, 145), (300, 175), (345, 145), (395, 165),
               (490, 310), (430, 350), (390, 285), (390, 555),
               (210, 555), (210, 285), (170, 350), (110, 310)])
        draw.arc((252, 125, 348, 205), 0, 180, fill=edge, width=4)
        if kind != 'knit-top':
            draw.line((300, 175, 300, 555), fill=edge, width=4)
            for y in range(240, 520, 55):
                draw.ellipse((308, y, 316, y + 8), fill=edge)
    elif kind == 'straight-pants':
        shape([(205, 145), (395, 145), (415, 610), (320, 610), (300, 335),
               (280, 610), (185, 610)])
        draw.line((205, 175, 395, 175), fill=edge, width=4)
    elif kind == 'pleated-skirt':
        shape([(230, 170), (370, 170), (455, 580), (145, 580)])
        for x in range(190, 420, 38):
            draw.line((300 + (x - 300) // 2, 205, x, 565), fill=edge, width=2)
    elif kind == 'day-dress':
        shape([(245, 145), (270, 145), (300, 195), (330, 145), (355, 145),
               (350, 260), (430, 590), (170, 590), (250, 260)])
        draw.line((250, 260, 350, 260), fill=edge, width=4)
    elif kind == 'mini-bag':
        draw.arc((220, 165, 380, 380), 180, 360, fill=edge, width=12)
        shape([(165, 300), (435, 300), (455, 540), (145, 540)])
        draw.line((165, 330, 435, 330), fill=edge, width=4)
    else:
        for x, y in ((125, 255), (315, 335)):
            shape([(x, y + 85), (x + 20, y + 20), (x + 55, y),
                   (x + 95, y + 65), (x + 155, y + 85), (x + 155, y + 110), (x, y + 110)])
            draw.arc((x + 25, y + 12, x + 92, y + 75), 0, 180, fill=edge, width=3)
    buffer = BytesIO()
    image.save(buffer, format='PNG', optimize=True)
    return ContentFile(buffer.getvalue(), name=f'demo-{kind}.png')


class Command(BaseCommand):
    help = 'Create sample catalog, customer and store settings without overwriting existing data.'

    def add_arguments(self, parser):
        parser.add_argument('--set-password', action='store_true',
                            help='Prompt for a password when creating the demo customer.')

    def handle(self, *args, **options):
        user_model = get_user_model()
        username = 'soul_demo_customer'
        password = None
        if options['set_password'] and not user_model.objects.filter(username=username).exists():
            password = getpass('New demo customer password: ')
            if not password or password != getpass('Confirm password: '):
                raise CommandError('Passwords must be nonempty and match.')

        with transaction.atomic():
            categories = {}
            category_count = product_count = 0
            for index, (slug, zh, en) in enumerate(CATEGORIES):
                if slug == 'shoes':
                    existing = Category.objects.filter(
                        Q(slug__iexact='footwear') | Q(name_en__icontains='shoe') |
                        Q(name_en__icontains='footwear') | Q(name_zh__contains='鞋')
                    ).first()
                    if existing:
                        categories[slug] = existing
                        continue
                category, created = Category.objects.get_or_create(
                    slug=slug, defaults={'name_zh': zh, 'name_en': en, 'sort_order': index},
                )
                categories[slug] = category
                category_count += created

            for slug, category, zh, en, price, sizes, colors, color in PRODUCTS:
                sku = f'SIA-DEMO-{slug.upper()}'
                if Product.objects.filter(slug=f'demo-{slug}').exclude(sku=sku).exists():
                    self.stdout.write(f'Skipped {sku} because its demo slug is already in use.')
                    continue
                product, created = Product.objects.get_or_create(
                    sku=sku, defaults={
                        'slug': f'demo-{slug}', 'category': categories[category],
                        'name_zh': zh, 'name_en': en, 'price': price, 'stock_quantity': 12,
                        'sizes': sizes, 'colors': colors, 'is_active': True,
                        'is_featured': slug in ('knit-top', 'day-dress', 'ballet-flats'),
                        'is_new_arrival': True,
                        'description_zh': f'{zh}，Soul in Archive 示範選品。',
                        'description_en': f'{en}, an illustrative Soul in Archive sample.',
                    },
                )
                if created:
                    product_count += 1
                    photo = ProductImage(product=product, alt_text_zh=zh, alt_text_en=en)
                    photo.image.save(f'demo-{slug}.png', illustration(slug, color), save=True)

            customer, created = user_model.objects.get_or_create(
                username=username, defaults={
                    'email': 'soul-demo-customer@example.com', 'password': make_password(password),
                },
            )
            if created:
                CustomerProfile.objects.get_or_create(user=customer, defaults={'display_name': 'Demo Customer'})

            StoreSettings.objects.get_or_create(pk=1, defaults={
                'store_name': 'Soul in Archive',
                'store_description_zh': '為日常精選的溫柔衣著。',
                'store_description_en': 'Thoughtful pieces for an everyday wardrobe.',
            })
            for identity, zh, en in (
                ('rue', 'Rue 陪你探索選品。', 'Rue welcomes you to the archive.'),
                ('mimi', 'Mimi 幫你挑選穿搭。', 'Mimi loves styling your look.'),
                ('noa', 'Noa 帶你發現新品。', 'Noa introduces new arrivals.'),
            ):
                MascotCharacter.objects.get_or_create(identity=identity, defaults={
                    'display_name': identity.title(), 'message_zh': zh, 'message_en': en,
                })
            footer, _ = FooterSettings.objects.get_or_create(pk=1, defaults={
                'intro_zh': '為日常精選的溫柔衣著。', 'intro_en': 'Thoughtful pieces for every day.',
                'disclaimer_zh': '本店付款流程僅供模擬，不會收取真實款項。',
                'disclaimer_en': 'Payments are simulated. No real money is charged.',
            })
            group = FooterLinkGroup.objects.filter(footer=footer, title_en='Shopping').first()
            if group is None:
                group = FooterLinkGroup.objects.create(footer=footer, title_en='Shopping', title_zh='購物資訊')
            if not FooterLink.objects.filter(group=group, destination=reverse('guide')).exists():
                FooterLink.objects.create(
                    group=group, destination=reverse('guide'), label_zh='購物指南', label_en='Shopping guide',
                )

        self.stdout.write(self.style.SUCCESS(
            f'Created {category_count} categories and {product_count} products. '
            f'Demo customer {"created" if created else "already exists"}; existing records preserved.'
        ))
        if created and password is None:
            self.stdout.write('Demo customer has no login password. Use --set-password on the first run to set one.')
