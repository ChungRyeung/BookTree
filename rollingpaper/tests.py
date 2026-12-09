from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from books.models import Book
from shop.models import Item, UserItem

from .models import Message

PASSWORD = 'pw-booktree-1'


class RollingPaperTestBase(TestCase):
    fixtures = ['items']

    def setUp(self):
        self.me = User.objects.create_user('santa', password=PASSWORD, nickname='산타')
        self.friend = User.objects.create_user('rudolph', password=PASSWORD, nickname='루돌프')
        self.book = Book.objects.create(title='크리스마스 캐럴', author='찰스 디킨스', publisher='열린책들')
        self.bauble = Item.objects.get(pk=1)  # 기본 오너먼트 '방울'
        self.client.force_login(self.me)

    def write_url(self, user=None, book=None):
        return reverse('rollingpaper:create', args=[(user or self.friend).username, (book or self.book).pk])

    def post_message(self, **overrides):
        data = {'kind': 'QUOTE', 'quote': '모두에게 메리 크리스마스', 'content': '읽어 봐!',
                'ornament': self.bauble.pk, **overrides}
        return self.client.post(self.write_url(), data)


class UserSearchTests(RollingPaperTestBase):
    """S05 친구 찾기"""

    def search(self, q):
        return list(self.client.get(reverse('rollingpaper:search'), {'q': q}).context['results'])

    def test_search_by_nickname_or_username(self):
        self.assertEqual(self.search('루돌'), [self.friend])
        self.assertEqual(self.search('rudo'), [self.friend])

    def test_excludes_me(self):
        self.assertEqual(self.search('산타'), [])

    def test_empty_query_shows_nothing(self):
        self.assertEqual(self.search(''), [])

    def test_shows_received_count(self):
        self.post_message()
        self.assertEqual(self.search('루돌프')[0].received_count, 1)


class TreeTests(RollingPaperTestBase):
    """S06 친구 트리"""

    def test_my_own_tree_redirects_home(self):
        response = self.client.get(reverse('rollingpaper:tree', args=['santa']))
        self.assertRedirects(response, reverse('home'))

    def test_unknown_user_is_404(self):
        self.assertEqual(self.client.get(reverse('rollingpaper:tree', args=['nobody'])).status_code, 404)

    def test_eight_per_page_oldest_first(self):
        for i in range(10):
            self.post_message(content=f'메시지 {i}')
        url = reverse('rollingpaper:tree', args=['rudolph'])
        page1 = self.client.get(url).context['page_obj']
        page2 = self.client.get(url, {'page': 2}).context['page_obj']
        self.assertEqual([m.content for m in page1], [f'메시지 {i}' for i in range(8)])
        self.assertEqual(len(page2), 2)
        self.assertEqual(page1.paginator.count, 10)

    def test_is_mine_flag(self):
        self.post_message()
        other = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        Message.objects.create(sender=other, receiver=self.friend, book=self.book,
                               kind='RECOMMEND', content='다른 사람', ornament=self.bauble)
        page = self.client.get(reverse('rollingpaper:tree', args=['rudolph'])).context['page_obj']
        self.assertEqual([m.is_mine for m in page], [True, False])


class DrawBookTests(RollingPaperTestBase):
    """S07 랜덤 도서 (FR-03)"""

    def test_draws_a_book_with_stats(self):
        book = self.client.get(reverse('rollingpaper:draw', args=['rudolph'])).context['book']
        self.assertEqual(book, self.book)
        self.assertEqual(book.gift_count, 0)

    def test_no_books(self):
        Book.objects.all().delete()
        response = self.client.get(reverse('rollingpaper:draw', args=['rudolph']))
        self.assertContains(response, '아직 등록된 책이 없어요')
        self.assertNotContains(response, '이 책으로 쓰기')

    def test_cannot_draw_for_my_tree(self):
        self.assertEqual(self.client.get(reverse('rollingpaper:draw', args=['santa'])).status_code, 403)


class MessageCreateTests(RollingPaperTestBase):
    """S08 메시지 작성 (FR-04)"""

    def test_create_message(self):
        response = self.post_message()
        self.assertRedirects(response, reverse('rollingpaper:tree', args=['rudolph']))
        message = Message.objects.get()
        self.assertEqual((message.sender, message.receiver, message.book), (self.me, self.friend, self.book))
        self.assertEqual(message.quote, '모두에게 메리 크리스마스')

    def test_book_is_fixed_by_url(self):
        other_book = Book.objects.create(title='데미안', author='헤세', publisher='민음사')
        self.client.post(self.write_url(book=other_book),
                         {'kind': 'RECOMMEND', 'content': '추천', 'ornament': self.bauble.pk})
        self.assertEqual(Message.objects.get().book, other_book)

    def test_recommend_clears_quote(self):
        self.post_message(kind='RECOMMEND', quote='무시돼야 함')
        self.assertEqual(Message.objects.get().quote, '')

    def test_content_required_and_max_300(self):
        self.assertIn('content', self.post_message(content='').context['form'].errors)
        self.assertIn('content', self.post_message(content='가' * 301).context['form'].errors)
        self.assertIn('quote', self.post_message(quote='가' * 151).context['form'].errors)
        self.assertFalse(Message.objects.exists())

    def test_cannot_write_on_my_tree(self):
        response = self.client.post(self.write_url(user=self.me),
                                    {'kind': 'RECOMMEND', 'content': '셀프', 'ornament': self.bauble.pk})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Message.objects.exists())

    def test_can_write_multiple_times(self):
        self.post_message()
        self.post_message()
        self.assertEqual(Message.objects.count(), 2)

    def test_ornament_choices_default_plus_owned(self):
        snowman = Item.objects.get(pk=11)  # 판매 오너먼트
        form = self.client.get(self.write_url()).context['form']
        self.assertEqual(list(form.fields['ornament'].queryset.values_list('pk', flat=True)), [1, 2, 3, 4, 5])

        UserItem.objects.create(user=self.me, item=snowman)
        form = self.client.get(self.write_url()).context['form']
        self.assertIn(snowman, form.fields['ornament'].queryset)

    def test_cannot_use_unowned_ornament(self):
        response = self.post_message(ornament=11)
        self.assertIn('ornament', response.context['form'].errors)
        self.assertFalse(Message.objects.exists())

    def test_get_or_post_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.write_url()).status_code, 302)
