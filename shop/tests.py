from unittest.mock import patch

from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from attendance.models import PointLog

from .models import Item, UserItem
from .services import AlreadyOwned, NotEnoughPoints, purchase

PASSWORD = 'pw-booktree-1'
SNOWMAN, RIBBON, ANGEL, NIGHT = 11, 21, 22, 31  # fixtures/items.json
DEFAULT_TOPPER = 6


class ShopTestCase(TestCase):
    fixtures = ['items']

    def setUp(self):
        self.user = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        User.objects.filter(pk=self.user.pk).update(points=100)
        self.user.refresh_from_db()
        self.client.force_login(self.user)
        # 들어올 때 출석 포인트가 붙지 않게 오늘 출석은 이미 한 걸로 둔다.
        self.patcher = patch('attendance.middleware.check_in', return_value=None)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def points(self):
        self.user.refresh_from_db()
        return self.user.points


class PurchaseServiceTests(ShopTestCase):
    """구매 트랜잭션 (FR-10, NFR-04, database.md 4.2)"""

    def test_purchase(self):
        purchase(self.user, Item.objects.get(pk=ANGEL))
        self.assertEqual(self.points(), 40)
        self.assertTrue(UserItem.objects.filter(user=self.user, item_id=ANGEL).exists())
        log = PointLog.objects.get()
        self.assertEqual((log.amount, log.reason, log.item_id), (-60, 'PURCHASE', ANGEL))

    def test_not_enough_points(self):
        User.objects.filter(pk=self.user.pk).update(points=59)
        with self.assertRaises(NotEnoughPoints):
            purchase(self.user, Item.objects.get(pk=ANGEL))
        self.assertEqual(self.points(), 59)
        self.assertFalse(UserItem.objects.exists() or PointLog.objects.exists())

    def test_exact_points(self):
        User.objects.filter(pk=self.user.pk).update(points=60)
        purchase(self.user, Item.objects.get(pk=ANGEL))
        self.assertEqual(self.points(), 0)

    def test_already_owned(self):
        item = Item.objects.get(pk=SNOWMAN)
        purchase(self.user, item)
        with self.assertRaises(AlreadyOwned):
            purchase(self.user, item)
        self.assertEqual(self.points(), 80)

    def test_race_on_same_item_rolls_back(self):
        """보유 확인을 같이 통과해도 UNIQUE에 걸려서 포인트 차감까지 되돌아간다."""
        item = Item.objects.get(pk=SNOWMAN)
        UserItem.objects.create(user=self.user, item=item)
        with patch('shop.services.UserItem.objects.filter') as owned:
            owned.return_value.exists.return_value = False
            with self.assertRaises(AlreadyOwned):
                purchase(self.user, item)
        self.assertEqual(self.points(), 100)
        self.assertFalse(PointLog.objects.exists())

    def test_spend_many_never_below_zero(self):
        for pk in (SNOWMAN, 12, 13):  # 20 + 20 + 30
            purchase(self.user, Item.objects.get(pk=pk))
        with self.assertRaises(NotEnoughPoints):
            purchase(self.user, Item.objects.get(pk=14))  # 40 > 30
        self.assertEqual(self.points(), 30)

    def test_points_constraint(self):
        with self.assertRaises(IntegrityError):
            User.objects.filter(pk=self.user.pk).update(points=-1)


class ShopViewTests(ShopTestCase):
    """S17 상점, S18 구매 확인 (interface.md 3.5)"""

    def test_list_excludes_default_and_shows_status(self):
        UserItem.objects.create(user=self.user, item_id=SNOWMAN)
        UserItem.objects.create(user=self.user, item_id=RIBBON)
        User.objects.filter(pk=self.user.pk).update(topper_id=RIBBON)
        res = self.client.get(reverse('shop:list'))
        status = {i.pk: i.status for i in res.context['items']}
        self.assertNotIn(1, status)
        self.assertEqual((status[SNOWMAN], status[RIBBON], status[ANGEL]), ('OWNED', 'APPLIED', 'ON_SALE'))
        self.assertEqual(res.context['points'], 100)
        self.assertEqual(res.context['active_tab'], 'shop')

    def test_category(self):
        res = self.client.get(reverse('shop:list'), {'category': 'ornament'})
        self.assertTrue(all(i.kind == 'ORNAMENT' for i in res.context['items']))
        res = self.client.get(reverse('shop:list'), {'category': 'decoration'})
        self.assertTrue(all(i.kind == 'DECORATION' for i in res.context['items']))
        res = self.client.get(reverse('shop:list'), {'category': 'nope'})
        self.assertEqual(res.context['category'], 'all')

    def test_buy_page(self):
        res = self.client.get(reverse('shop:buy', args=[ANGEL]))
        self.assertEqual((res.context['after_points'], res.context['shortage'], res.context['owned']), (40, 0, False))
        User.objects.filter(pk=self.user.pk).update(points=10)
        res = self.client.get(reverse('shop:buy', args=[ANGEL]))
        self.assertEqual(res.context['shortage'], 50)
        self.assertNotContains(res, '<button type="submit">사기</button>', html=True)

    def test_buy_get_does_not_buy(self):
        self.client.get(reverse('shop:buy', args=[ANGEL]))
        self.assertEqual(self.points(), 100)

    def test_buy_post(self):
        res = self.client.post(reverse('shop:buy', args=[ANGEL]))
        self.assertRedirects(res, reverse('shop:list'))
        self.assertEqual(self.points(), 40)

    def test_buy_post_fails_on_same_page(self):
        User.objects.filter(pk=self.user.pk).update(points=10)
        res = self.client.post(reverse('shop:buy', args=[ANGEL]))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context['error'], '포인트가 모자라요')
        self.assertEqual(res.context['points'], 10)

    def test_default_or_missing_item_404(self):
        self.assertEqual(self.client.get(reverse('shop:buy', args=[1])).status_code, 404)
        self.assertEqual(self.client.post(reverse('shop:buy', args=[9999])).status_code, 404)

    def test_login_required(self):
        self.client.logout()
        url = reverse('shop:list')
        self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")


class DecorateTests(ShopTestCase):
    """S19 꾸미기 (FR-11, interface.md 3.5)"""

    def test_choices_are_default_plus_owned(self):
        UserItem.objects.create(user=self.user, item_id=RIBBON)
        res = self.client.get(reverse('shop:decorate'))
        self.assertEqual({i.pk for i in res.context['toppers']}, {DEFAULT_TOPPER, RIBBON})
        self.assertNotIn(ANGEL, {i.pk for i in res.context['toppers']})
        self.assertEqual(res.context['active_tab'], 'tree')

    def test_apply_owned(self):
        UserItem.objects.create(user=self.user, item_id=RIBBON)
        UserItem.objects.create(user=self.user, item_id=NIGHT)
        res = self.client.post(reverse('shop:decorate'), {'topper': RIBBON, 'background': NIGHT})
        self.assertRedirects(res, reverse('home'))
        self.user.refresh_from_db()
        self.assertEqual((self.user.topper_id, self.user.background_id), (RIBBON, NIGHT))

    def test_cannot_apply_not_owned(self):
        res = self.client.post(reverse('shop:decorate'), {'topper': ANGEL})
        self.assertEqual(res.status_code, 200)
        self.assertIn('topper', res.context['form'].errors)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.topper_id, ANGEL)

    def test_cannot_put_background_in_topper(self):
        UserItem.objects.create(user=self.user, item_id=NIGHT)
        res = self.client.post(reverse('shop:decorate'), {'topper': NIGHT})
        self.assertIn('topper', res.context['form'].errors)

    def test_other_users_item_not_allowed(self):
        other = User.objects.create_user('santa', password=PASSWORD, nickname='산타')
        UserItem.objects.create(user=other, item_id=RIBBON)
        res = self.client.post(reverse('shop:decorate'), {'topper': RIBBON})
        self.assertIn('topper', res.context['form'].errors)

    def test_remove_background(self):
        UserItem.objects.create(user=self.user, item_id=NIGHT)
        User.objects.filter(pk=self.user.pk).update(background_id=NIGHT)
        self.client.post(reverse('shop:decorate'), {'topper': DEFAULT_TOPPER, 'background': ''})
        self.user.refresh_from_db()
        self.assertIsNone(self.user.background_id)
