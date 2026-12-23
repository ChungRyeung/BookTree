from io import StringIO

from django.core.management import CommandError, call_command
from django.db.models import F
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from books.models import Book
from shop.models import Item, UserItem

from .management.commands.seed_demo import DEMO_PASSWORD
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

    def test_book_mode_links_straight_to_writing(self):
        response = self.client.get(reverse('rollingpaper:search'), {'q': '루돌프', 'book': self.book.pk})
        self.assertContains(response, f'href="{reverse("rollingpaper:create", args=["rudolph", self.book.pk])}"')
        self.assertContains(response, f'name="book" value="{self.book.pk}"')  # 다시 검색해도 책이 유지된다
        self.assertContains(response, f'href="{reverse("books:detail", args=[self.book.pk])}"')

    def test_bad_book_falls_back_to_normal_search(self):
        for book in ('999999', 'abc', '-1', '²', ''):
            response = self.client.get(reverse('rollingpaper:search'), {'q': '루돌프', 'book': book})
            self.assertIsNone(response.context['book'])
            self.assertContains(response, f'href="{reverse("rollingpaper:tree", args=["rudolph"])}"')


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

    def test_my_messages_are_marked_on_friend_tree_only(self):
        url = reverse('rollingpaper:tree', args=['rudolph'])
        other = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        Message.objects.create(sender=other, receiver=self.friend, book=self.book,
                               kind='RECOMMEND', content='다른 사람', ornament=self.bauble)
        self.assertNotContains(self.client.get(url), 'mine-badge')
        self.post_message()
        response = self.client.get(url)
        self.assertContains(response, '내가 쓴 메시지 1개')
        self.assertContains(response, 'mine-badge', count=2)  # 안내 하나, 내 오너먼트 하나
        self.client.force_login(self.friend)
        self.assertNotContains(self.client.get(reverse('home')), 'mine-badge')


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


class NavigationTests(RollingPaperTestBase):
    """메시지를 쓰는 중이나 보낸 뒤에 메인(내 트리)과 이전 단계로 돌아갈 수 있는지"""

    def back_link(self, url):
        return f'<a class="icon-btn" href="{url}" aria-label="뒤로 가기">'

    def test_tree_after_sending_links_home_and_not_back_to_form(self):
        res = self.client.post(self.write_url(), {'kind': 'QUOTE', 'content': '읽어 봐!', 'ornament': self.bauble.pk},
                               follow=True)
        self.assertRedirects(res, reverse('rollingpaper:tree', args=['rudolph']))
        self.assertContains(res, 'class="tabbar"')
        self.assertContains(res, f'href="{reverse("home")}"')
        self.assertContains(res, self.back_link(reverse('rollingpaper:search')))
        self.assertNotContains(res, 'history.back()')

    def test_write_page_links_home(self):
        res = self.client.get(self.write_url())
        self.assertContains(res, f'href="{reverse("home")}" aria-label="내 트리로 가기"')
        self.assertContains(res, 'history.back()')  # 뽑은 책 화면으로

    def test_draw_page_goes_back_to_tree_or_received_message(self):
        url = reverse('rollingpaper:draw', args=['rudolph'])
        self.assertContains(self.client.get(url), self.back_link(reverse('rollingpaper:tree', args=['rudolph'])))
        received = Message.objects.create(sender=self.friend, receiver=self.me, book=self.book,
                                          kind='QUOTE', content='안녕', ornament=self.bauble)
        self.assertContains(self.client.get(url, {'reply_to': received.pk}),
                            self.back_link(reverse('rollingpaper:detail', args=[received.pk])))

    def test_browsing_pages_have_tabbar_instead_of_home_button(self):
        def message(sender, receiver):
            return Message.objects.create(sender=sender, receiver=receiver, book=self.book,
                                          kind='QUOTE', content='안녕', ornament=self.bauble)
        other = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        pages = [  # (주소, 상태 코드, 켜지는 탭)
            (reverse('books:detail', args=[self.book.pk]), 200, 'books'),
            (reverse('attendance:calendar'), 200, 'my'),
            (reverse('rollingpaper:detail', args=[message(self.friend, self.me).pk]), 200, 'tree'),
            (reverse('rollingpaper:detail', args=[message(self.me, self.friend).pk]), 200, 'search'),
            (reverse('rollingpaper:detail', args=[message(self.friend, other).pk]), 403, 'search'),
        ]
        for url, status, tab in pages:
            with self.subTest(url=url):
                res = self.client.get(url)
                self.assertContains(res, 'class="tabbar"', status_code=status)
                self.assertNotContains(res, '내 트리로 가기', status_code=status)
                self.assertEqual(res.context['active_tab'], tab)

    def test_task_pages_have_home_button_instead_of_tabbar(self):
        for url in [self.write_url(), reverse('rollingpaper:draw', args=['rudolph']),
                    reverse('books:review_create', args=[self.book.pk]), reverse('shop:decorate')]:
            with self.subTest(url=url):
                res = self.client.get(url)
                self.assertContains(res, '내 트리로 가기')
                self.assertNotContains(res, 'class="tabbar"')

    def test_login_page_has_no_home_button(self):
        self.client.logout()
        self.assertNotContains(self.client.get(reverse('accounts:login')), '내 트리로 가기')


class MyTreeTests(RollingPaperTestBase):
    """S04 내 트리 (BE-07)"""

    def test_shows_received_ornaments_with_links(self):
        msg = Message.objects.create(sender=self.friend, receiver=self.me, book=self.book,
                                     kind='RECOMMEND', content='추천!', ornament=self.bauble)
        res = self.client.get(reverse('home'))
        self.assertEqual(res.context['received_count'], 1)
        self.assertContains(res, reverse('rollingpaper:detail', args=[msg.pk]))

    def test_eight_per_page(self):
        for i in range(9):
            Message.objects.create(sender=self.friend, receiver=self.me, book=self.book,
                                   kind='RECOMMEND', content=str(i), ornament=self.bauble)
        res = self.client.get(reverse('home'), {'page': 2})
        self.assertEqual(len(res.context['page_obj']), 1)


class MessageDetailTests(RollingPaperTestBase):
    """S09 / S11 메시지 상세 + 열람 권한 (FR-05, FR-06, NFR-03)"""

    def setUp(self):
        super().setUp()
        self.stranger = User.objects.create_user('elf', password=PASSWORD, nickname='요정')
        self.msg = Message.objects.create(sender=self.me, receiver=self.friend, book=self.book,
                                          kind='QUOTE', quote='인용', content='비밀 내용', ornament=self.bauble)
        self.url = reverse('rollingpaper:detail', args=[self.msg.pk])

    def test_sender_sees_edit_buttons(self):
        res = self.client.get(self.url)
        self.assertTemplateUsed(res, 'rollingpaper/message_detail_sender.html')
        self.assertContains(res, reverse('rollingpaper:update', args=[self.msg.pk]))

    def test_receiver_sees_book_link(self):
        self.client.force_login(self.friend)
        res = self.client.get(self.url)
        self.assertTemplateUsed(res, 'rollingpaper/message_detail_owner.html')
        self.assertContains(res, reverse('books:detail', args=[self.book.pk]))

    def test_stranger_cannot_read(self):
        self.client.force_login(self.stranger)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 403)
        self.assertNotContains(res, '비밀 내용', status_code=403)

    def test_friend_tree_links_only_my_ornaments(self):
        other = Message.objects.create(sender=self.stranger, receiver=self.friend, book=self.book,
                                       kind='RECOMMEND', content='남의 것', ornament=self.bauble)
        res = self.client.get(reverse('rollingpaper:tree', args=[self.friend.username]))
        self.assertContains(res, self.url)
        self.assertNotContains(res, reverse('rollingpaper:detail', args=[other.pk]))

    def test_missing_message_404(self):
        self.assertEqual(self.client.get(reverse('rollingpaper:detail', args=[9999])).status_code, 404)

    def test_login_required(self):
        self.client.logout()
        res = self.client.get(self.url)
        self.assertRedirects(res, f"{reverse('accounts:login')}?next={self.url}")


class MessageUpdateDeleteTests(RollingPaperTestBase):
    """S08 수정 / S10 삭제 (FR-05, NFR-03)"""

    def setUp(self):
        super().setUp()
        self.msg = Message.objects.create(sender=self.me, receiver=self.friend, book=self.book,
                                          kind='QUOTE', quote='인용', content='처음', ornament=self.bauble)

    def edit(self, **data):
        base = {'kind': 'QUOTE', 'quote': '인용', 'content': '고침', 'ornament': self.bauble.pk}
        return self.client.post(reverse('rollingpaper:update', args=[self.msg.pk]), {**base, **data})

    def test_sender_can_edit(self):
        res = self.edit()
        self.assertRedirects(res, reverse('rollingpaper:detail', args=[self.msg.pk]))
        self.msg.refresh_from_db()
        self.assertEqual(self.msg.content, '고침')

    def test_back_after_edit_goes_to_tree_not_form(self):
        detail = reverse('rollingpaper:detail', args=[self.msg.pk])
        back = f'href="{reverse("rollingpaper:tree", args=[self.friend.username])}" aria-label="뒤로 가기"'
        update = 'http://testserver' + reverse('rollingpaper:update', args=[self.msg.pk])
        self.assertContains(self.client.get(detail, headers={'referer': update}), back)
        res = self.client.get(detail)  # 평소에는 이전 화면으로
        self.assertNotContains(res, back)
        self.assertContains(res, 'history.back()')

    def test_save_form_script_gets_next_url(self):
        """save_form.js에는 이동 대신 주소를 준다. 입력이 틀리면 폼을 그대로 돌려준다."""
        script = {'X-Requested-With': 'save-form'}
        url = reverse('rollingpaper:update', args=[self.msg.pk])
        data = {'kind': 'RECOMMEND', 'content': '스크립트로 고침', 'ornament': self.msg.ornament_id}
        res = self.client.post(url, data, headers=script)
        self.assertEqual(res.json(), {'url': reverse('rollingpaper:detail', args=[self.msg.pk])})
        self.msg.refresh_from_db()
        self.assertEqual(self.msg.content, '스크립트로 고침')
        res = self.client.post(url, {**data, 'content': ''}, headers=script)
        self.assertTemplateUsed(res, 'rollingpaper/message_form.html')

    def test_detail_is_not_cached(self):
        res = self.client.get(reverse('rollingpaper:detail', args=[self.msg.pk]))
        self.assertIn('no-store', res['Cache-Control'])

    def test_edit_cannot_change_book(self):
        other = Book.objects.create(title='다른 책', author='누군가', publisher='어딘가')
        self.edit(book=other.pk)
        self.msg.refresh_from_db()
        self.assertEqual(self.msg.book, self.book)

    def test_edit_to_recommend_clears_quote(self):
        self.edit(kind='RECOMMEND')
        self.msg.refresh_from_db()
        self.assertEqual(self.msg.quote, '')

    def test_receiver_cannot_edit_or_delete(self):
        self.client.force_login(self.friend)
        self.assertEqual(self.edit().status_code, 403)
        res = self.client.post(reverse('rollingpaper:delete', args=[self.msg.pk]))
        self.assertEqual(res.status_code, 403)
        self.assertTrue(Message.objects.filter(pk=self.msg.pk).exists())

    def test_delete_get_only_confirms(self):
        res = self.client.get(reverse('rollingpaper:delete', args=[self.msg.pk]))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(Message.objects.filter(pk=self.msg.pk).exists())

    def test_delete_post_removes_and_redirects(self):
        res = self.client.post(reverse('rollingpaper:delete', args=[self.msg.pk]))
        self.assertRedirects(res, reverse('rollingpaper:tree', args=[self.friend.username]))
        self.assertFalse(Message.objects.filter(pk=self.msg.pk).exists())


class SeedDemoTests(TestCase):
    """시연용 더미 데이터 명령 (이슈 #32)"""

    def seed(self, *args):
        call_command('seed_demo', *args, stdout=StringIO())

    def test_creates_users_and_messages(self):
        self.seed()
        self.assertEqual(User.objects.filter(username__startswith='demo_').count(), 5)
        self.assertEqual(Message.objects.count(), 16)
        santa = User.objects.get(username='demo_santa')
        self.assertEqual(santa.received_messages.count(), 10)  # 트리 2페이지
        self.assertIsNotNone(santa.topper)

    def test_demo_users_can_login(self):
        self.seed()
        self.assertTrue(self.client.login(username='demo_elf', password=DEMO_PASSWORD))
        self.assertEqual(self.client.get(reverse('home'), {'page': 2}).status_code, 200)

    def test_messages_follow_rules(self):
        self.seed()
        self.assertFalse(Message.objects.filter(sender=F('receiver')).exists())
        self.assertFalse(Message.objects.filter(kind='RECOMMEND').exclude(quote='').exists())
        # 산 적 없는 오너먼트는 쓰지 않는다 (rudolph만 눈사람을 가짐).
        bought = Message.objects.filter(ornament__is_default=False)
        self.assertFalse(bought.exclude(sender__username='demo_rudolph').exists())

    def test_twice_without_reset_fails(self):
        self.seed()
        with self.assertRaises(CommandError):
            self.seed()

    def test_reset_keeps_real_accounts(self):
        User.objects.create_user('santa', password='pw-real-1', nickname='진짜산타')
        self.seed()
        self.seed('--reset')
        self.assertTrue(User.objects.filter(username='santa').exists())

    def test_reset_recreates(self):
        self.seed()
        self.seed('--reset')
        self.assertEqual(User.objects.filter(username__startswith='demo_').count(), 5)
        self.assertEqual(Message.objects.count(), 16)


class ReplyTests(RollingPaperTestBase):
    """답장 오너먼트 (FR-14, P2)"""

    def setUp(self):
        super().setUp()
        # 루돌프가 산타(나)에게 쓴 메시지. 산타가 여기에 답장한다.
        self.received = Message.objects.create(
            sender=self.friend, receiver=self.me, book=self.book, kind='RECOMMEND',
            content='이 책 꼭 읽어', ornament=self.bauble,
        )
        self.data = {'kind': 'RECOMMEND', 'quote': '', 'content': '고마워!', 'ornament': self.bauble.pk}

    def test_owner_detail_has_reply_button(self):
        res = self.client.get(reverse('rollingpaper:detail', args=[self.received.pk]))
        self.assertContains(res, f"{reverse('rollingpaper:draw', args=['rudolph'])}?reply_to={self.received.pk}")
        self.assertContains(res, '답장 오너먼트 달기')

    def test_reply_to_passes_through_draw(self):
        res = self.client.get(reverse('rollingpaper:draw', args=['rudolph']), {'reply_to': self.received.pk})
        self.assertEqual(res.context['reply_to'], self.received)
        self.assertContains(res, f'?reply_to={self.received.pk}')

    def test_create_reply(self):
        url = self.write_url() + f'?reply_to={self.received.pk}'
        self.assertEqual(self.client.get(url).context['reply_to'], self.received)
        res = self.client.post(url, self.data)
        self.assertRedirects(res, reverse('rollingpaper:tree', args=['rudolph']))
        reply = Message.objects.get(sender=self.me)
        self.assertEqual((reply.receiver, reply.reply_to), (self.friend, self.received))

    def test_reply_via_hidden_field(self):
        self.client.post(self.write_url(), {**self.data, 'reply_to': self.received.pk})
        self.assertEqual(Message.objects.get(sender=self.me).reply_to, self.received)

    def test_cannot_reply_to_others_message(self):
        """남이 받은 메시지 id를 넣어도 답장으로 연결되지 않는다."""
        third = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        others = Message.objects.create(sender=self.friend, receiver=third, book=self.book,
                                        kind='RECOMMEND', content='엘프에게', ornament=self.bauble)
        self.client.post(self.write_url() + f'?reply_to={others.pk}', self.data)
        self.assertIsNone(Message.objects.get(sender=self.me).reply_to)

    def test_reply_must_go_to_original_sender(self):
        """루돌프에게 받은 메시지 답장을 엘프 트리에 달 수는 없다."""
        third = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        self.client.post(self.write_url(user=third) + f'?reply_to={self.received.pk}', self.data)
        self.assertIsNone(Message.objects.get(sender=self.me).reply_to)

    def test_bad_reply_id_is_ignored(self):
        for bad in ('abc', '9999', ''):
            res = self.client.post(self.write_url() + f'?reply_to={bad}', self.data)
            self.assertEqual(res.status_code, 302, bad)
        self.assertFalse(Message.objects.filter(sender=self.me).exclude(reply_to=None).exists())

    def test_reply_marked_on_detail_and_tree(self):
        self.client.post(self.write_url() + f'?reply_to={self.received.pk}', self.data)
        reply = Message.objects.get(sender=self.me)
        self.assertContains(self.client.get(reverse('rollingpaper:detail', args=[reply.pk])), '보낸 답장')
        self.assertContains(self.client.get(reverse('rollingpaper:tree', args=['rudolph'])), 'ornament--reply')
        res = self.client.get(reverse('rollingpaper:detail', args=[self.received.pk]))
        self.assertContains(res, '답장 오너먼트 하나 더 달기')
        self.client.force_login(self.friend)
        self.assertContains(self.client.get(reverse('rollingpaper:detail', args=[reply.pk])), '내 메시지에 온 답장')

    def test_original_deleted_keeps_reply(self):
        self.client.post(self.write_url() + f'?reply_to={self.received.pk}', self.data)
        self.received.delete()
        reply = Message.objects.get(sender=self.me)
        self.assertIsNone(reply.reply_to)
        self.assertEqual(self.client.get(reverse('rollingpaper:detail', args=[reply.pk])).status_code, 200)
