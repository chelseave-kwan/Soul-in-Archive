import colorsys
import hashlib
import re
import unicodedata

from django import template

register = template.Library()

# Ordered by specificity when matching a longer fashion color label.
COLORS = (
    ('黑色', 'Black', '#292629', ('黑',)),
    ('白色', 'White', '#ffffff', ('純白', '雪白')),
    ('奶油白', 'Cream', '#f3e7d1', ('奶油', 'cream white', 'creamy')),
    ('米白', 'Ivory', '#eee4cd', ('象牙白', '象牙色', 'ivory white')),
    ('米色', 'Beige', '#d8c3a5', ('杏色', 'sand')),
    ('粉色', 'Pink', '#e7a8b5', ('粉紅', '粉紅色')),
    ('藕粉', 'Dusty pink', '#c58e99', ('乾燥玫瑰', '玫瑰粉', 'dusty rose')),
    ('灰色', 'Gray', '#999396', ('灰', 'grey', '混灰', '麻花灰')),
    ('銀色', 'Silver', '#b8bcc2', ('銀灰', '銀白', 'silver gray', 'silver grey')),
    ('棕色', 'Brown', '#886149', ('褐色', '咖啡色', 'coffee')),
    ('藍色', 'Blue', '#6d91b8', ('藍',)),
    ('深藍', 'Navy', '#303c58', ('藏青', '海軍藍', 'navy blue')),
    ('綠色', 'Green', '#739076', ('綠',)),
    ('紅色', 'Red', '#b84a53', ('紅',)),
    ('黃色', 'Yellow', '#e5c66c', ('黃',)),
    ('橄欖綠', 'Olive', '#777b49', ('橄欖色', 'olive green')),
    ('酒紅', 'Burgundy', '#743342', ('葡萄酒紅', 'wine red', 'wine')),
    ('炭灰', 'Charcoal', '#48474b', ('碳灰', 'charcoal gray', 'charcoal grey')),
    ('駝色', 'Camel', '#ba9065', ('駝',)),
    ('燕麥色', 'Oatmeal', '#cbbca3', ('燕麥',)),
    ('藕紫', 'Mauve', '#a98699', ('灰紫',)),
    ('焦糖色', 'Caramel', '#b77d48', ('焦糖',)),
)


def normalized_color(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def color_without_material(value):
    normalized = normalized_color(value)
    normalized = re.sub(
        r'(?<![a-z])(?:synthetic leather|faux leather|leather|enamel|matte|suede|cotton|linen|silk|satin|wool|polyester|denim|knit|fabric)(?![a-z])',
        ' ', normalized,
    )
    for material in ('人造皮革', '合成皮革', '真皮', '皮革', '琺瑯', '琺琅', '珐琅', '霧面', '麂皮', '絨面革', '棉布', '羊毛', '絲綢', '緞面', '牛仔布', '布料'):
        normalized = normalized.replace(material, ' ')
    return ' '.join(normalized.strip(' /-–—,，()').split())


def estimated_color(value):
    """Stable muted display color for labels without a known color term."""
    digest = hashlib.sha256(normalized_color(value).encode('utf-8')).digest()
    hue = int.from_bytes(digest[:2], 'big') / 65535
    saturation = .18 + digest[2] / 255 * .14
    lightness = .55 + digest[3] / 255 * .14
    rgb = colorsys.hls_to_rgb(hue, lightness, saturation)
    return '#' + ''.join(f'{round(channel * 255):02x}' for channel in rgb)


def resolve_color(value):
    normalized = color_without_material(value)
    terms = []
    for zh, en, hex_code, aliases in COLORS:
        for term in (zh, en, *aliases):
            terms.append((normalized_color(term), zh, en, hex_code))
    for term, zh, en, hex_code in terms:
        if normalized == term:
            return {'zh': zh, 'en': en, 'hex': hex_code}
    for term, zh, en, hex_code in sorted(terms, key=lambda item: len(item[0]), reverse=True):
        if re.search(r'[\u4e00-\u9fff]', term):
            matched = term in normalized
        else:
            matched = re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', normalized)
        if matched:
            return {'zh': zh, 'en': en, 'hex': hex_code}
    if 'melange' in normalized or 'mélange' in normalized or '混色' in normalized:
        return {'zh': '混灰', 'en': 'Melange', 'hex': '#999396'}
    return {'zh': value, 'en': value, 'hex': estimated_color(normalized or value)}


@register.simple_tag
def color_swatches(colors):
    return [resolve_color(value.strip()) for value in colors.replace('，', ',').split(',') if value.strip()]
