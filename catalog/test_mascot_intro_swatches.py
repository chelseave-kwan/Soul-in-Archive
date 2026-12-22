from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .models import MascotSettings
from .templatetags.product_swatches import resolve_color


class ColorResolverTests(SimpleTestCase):
    def test_material_labels_do_not_change_color(self):
        for label, expected in (
            ('Silver-Leather / 銀色皮革', '#b8bcc2'),
            ('Ivory cotton / 米白棉布', '#eee4cd'),
            ('Olive suede / 橄欖綠麂皮', '#777b49'),
        ):
            with self.subTest(label=label):
                self.assertEqual(resolve_color(label)['hex'], expected)
        self.assertEqual(resolve_color('Studio Mist leather')['hex'], resolve_color('Studio Mist')['hex'])
        self.assertRegex(resolve_color('Studio Mist')['hex'], r'^#[0-9a-f]{6}$')

    def test_fashion_terms_and_stable_fallback(self):
        for label, expected in (
            ('Ivory', '#eee4cd'), ('深橄欖綠', '#777b49'),
            ('Burgundy', '#743342'), ('灰色 mélange', '#999396'),
            ('olive melange', '#777b49'),
        ):
            with self.subTest(label=label):
                self.assertEqual(resolve_color(label)['hex'], expected)
        self.assertEqual(resolve_color('Studio Mist')['hex'], resolve_color(' studio mist ')['hex'])
        self.assertRegex(resolve_color('Studio Mist')['hex'], r'^#[0-9a-f]{6}$')


class MascotIntroTests(TestCase):
    def test_intro_is_optional_and_bilingual(self):
        settings_row, _ = MascotSettings.objects.get_or_create(pk=1)
        settings_row.intro_zh = '夥伴的故事'
        settings_row.intro_en = 'Companion stories'
        settings_row.group_photo = 'store/mascots/group/test.png'
        settings_row.save()
        self.assertNotContains(self.client.get(reverse('home')), '夥伴的故事')
        settings_row.intro_enabled = True
        settings_row.save()
        self.assertContains(self.client.get(reverse('home')), '夥伴的故事')
        self.client.post('/i18n/setlang/', {'language': 'en', 'next': '/'})
        self.assertContains(self.client.get(reverse('home')), 'Companion stories')
        self.assertNotContains(self.client.get(reverse('product_list')), 'Companion stories')
