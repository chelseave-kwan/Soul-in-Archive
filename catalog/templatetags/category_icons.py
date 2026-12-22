from django import template

register = template.Library()

# Prefer the slug so renamed categories keep their illustration.
SLUG_ICONS = {
    'shoes': 'shoes', 'shoe': 'shoes', 'footwear': 'shoes',
    'tops': 'tops', 'top': 'tops', 't-shirt': 'tops', 't-shirts': 'tops',
    'shirts': 'shirts', 'shirt': 'shirts', 'blouses': 'shirts',
    'bottoms': 'bottoms', 'pants': 'bottoms', 'trousers': 'bottoms', 'skirts': 'skirts',
    'outerwear': 'outerwear', 'jackets': 'outerwear', 'coats': 'outerwear',
    'dresses': 'dresses', 'dress': 'dresses',
    'bags': 'bags', 'bag': 'bags', 'handbags': 'bags',
    'accessories': 'accessories', 'accessory': 'accessories',
    'new-arrivals': 'new', 'sale': 'sale',
}

KEYWORDS = (
    ('shoes', ('shoe', 'footwear', 'sneaker', '鞋', '靴')),
    ('bags', ('bag', 'handbag', '包')),
    ('outerwear', ('outerwear', 'jacket', 'coat', '外套')),
    ('dresses', ('dress', '洋裝', '連身裙')),
    ('skirts', ('skirt', '裙')),
    ('bottoms', ('bottom', 'pant', 'trouser', '褲')),
    ('tops', ('t-shirt', 't shirt', 'T恤')),
    ('shirts', ('shirt', 'blouse', '襯衫')),
    ('tops', ('top', '上衣', 'T恤')),
    ('accessories', ('accessor', '配件')),
    ('new', ('new arrival', '新品')),
    ('sale', ('sale', '特價')),
)


@register.filter
def category_icon_kind(category):
    slug = (getattr(category, 'slug', '') or '').lower()
    if slug in SLUG_ICONS:
        return SLUG_ICONS[slug]
    names = ' '.join((
        slug.replace('-', ' '),
        getattr(category, 'name_en', '') or '',
        getattr(category, 'name_zh', '') or '',
    )).lower()
    for kind, words in KEYWORDS:
        if any(word.lower() in names for word in words):
            return kind
    return 'default'
