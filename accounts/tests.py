from django.test import TestCase
from django.urls import reverse

from .models import User

PASSWORD = 'booktree-pw-2026'


class SignUpTests(TestCase):
    """FR-01 회원가입 (NFR-07 P0 테스트)"""

    fixtures = ['items']  # 기본 토퍼가 있어야 가입할 수 있다 (BE-03)

    def signup(self, **overrides):
        data = {'username': 'santa', 'nickname': '산타',
                'password1': PASSWORD, 'password2': PASSWORD, **overrides}
        return self.client.post(reverse('accounts:signup'), data)

    def test_signup_creates_user_logs_in_and_redirects_home(self):
        response = self.signup()
        self.assertRedirects(response, reverse('home'))
        user = User.objects.get(username='santa')
        self.assertEqual(user.nickname, '산타')
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)  # 자동 로그인

    def test_signup_applies_default_topper(self):
        self.signup()
        topper = User.objects.get(username='santa').topper
        self.assertTrue(topper.is_default)
        self.assertEqual(topper.slot, 'TOPPER')

    def test_duplicate_username_is_rejected(self):
        self.signup()
        self.client.logout()
        response = self.signup(nickname='다른산타')
        self.assertEqual(response.status_code, 200)
        self.assertIn('username', response.context['form'].errors)

    def test_nickname_length_2_to_12(self):
        self.assertIn('nickname', self.signup(nickname='산').context['form'].errors)
        self.assertIn('nickname', self.signup(nickname='가' * 13).context['form'].errors)

    def test_duplicate_nickname_is_allowed(self):
        self.signup()
        self.client.logout()
        self.signup(username='rudolph')
        self.assertEqual(User.objects.filter(nickname='산타').count(), 2)

    def test_logged_in_user_is_redirected_from_signup(self):
        self.signup()
        self.assertRedirects(self.client.get(reverse('accounts:signup')), reverse('home'))

    def test_logged_in_user_is_redirected_from_login(self):
        self.signup()
        res = self.client.get(reverse('accounts:login'))
        self.assertRedirects(res, reverse('home'), fetch_redirect_response=False)

    def test_logged_in_user_sees_tree_instead_of_start(self):
        self.signup()
        self.assertTemplateUsed(self.client.get(reverse('home')), 'rollingpaper/my_tree.html')


class AccessTests(TestCase):
    """FR-01 비로그인 접근 제한, 로그아웃"""

    def setUp(self):
        self.user = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')

    def test_guest_pages_are_open(self):
        for name in ('home', 'accounts:login', 'accounts:signup'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_mypage_requires_login(self):
        url = reverse('accounts:mypage')
        self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")

    def test_mypage_shows_profile(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('accounts:mypage'))
        self.assertEqual(response.context['profile'], self.user)
        self.assertEqual(response.context['tab'], 'received')
        self.assertEqual(response.context['streak'], 1)  # 들어오면서 오늘 출석이 찍힌다 (FR-08)

    def test_logout_only_by_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('accounts:logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('accounts:logout')), reverse('home'))


class ActiveTabTests(TestCase):
    """하단 탭 현재 위치 (interface.md 2.2, config/context_processors.py)"""

    def setUp(self):
        self.me = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        self.friend = User.objects.create_user('santa', password=PASSWORD, nickname='산타')
        self.client.force_login(self.me)

    def tab(self, url):
        return self.client.get(url).context['active_tab']

    def test_tab_by_screen(self):
        self.assertEqual(self.tab(reverse('home')), 'tree')
        self.assertEqual(self.tab(reverse('rollingpaper:search')), 'search')
        self.assertEqual(self.tab(reverse('rollingpaper:tree', args=['santa'])), 'search')
        self.assertEqual(self.tab(reverse('books:list')), 'books')
        self.assertEqual(self.tab(reverse('accounts:mypage')), 'my')

    def test_message_detail_depends_on_viewer(self):
        from books.models import Book
        from rollingpaper.models import Message
        from shop.models import Item
        book = Book.objects.create(title='책', author='저자', publisher='출판사')
        ornament = Item.objects.create(name='방울', kind='ORNAMENT', price=0, is_default=True)
        msg = Message.objects.create(sender=self.me, receiver=self.friend, book=book,
                                     kind='RECOMMEND', content='추천', ornament=ornament)
        url = reverse('rollingpaper:detail', args=[msg.pk])
        self.assertEqual(self.tab(url), 'search')   # 쓴 사람
        self.client.force_login(self.friend)
        self.assertEqual(self.tab(url), 'tree')     # 받은 사람

    def test_current_tab_marked_in_html(self):
        res = self.client.get(reverse('books:list'))
        self.assertContains(res, f'href="{reverse("books:list")}" aria-current="page"')

    def test_guest_has_no_tab(self):
        self.client.logout()
        self.assertIsNone(self.client.get(reverse('accounts:login')).context['active_tab'])
