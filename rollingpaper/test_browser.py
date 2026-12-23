"""실제 브라우저로 핵심 흐름을 확인하는 테스트

    pip install -r requirements-dev.txt
    python manage.py test rollingpaper.test_browser

PC에 설치된 Edge나 Chrome을 쓴다. playwright나 브라우저가 없으면 건너뛴다(skipped로 표시된다).
AI는 부르지 않고 정해 둔 답을 돌려준다. 외부 주소로 나가는 요청도 막는다.
"""
import json
import os
from unittest import SkipTest
from unittest.mock import patch

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.urls import reverse

from accounts.models import User
from books import quotes
from books.models import Book, Excerpt

from .models import Message

try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None

PASSWORD = 'pw-booktree-1'
QUOTES = ['첫 번째 발췌문이다.', '두 번째 발췌문이다.']


def launch(playwright):
    for channel in ('msedge', 'chrome', None):  # None은 playwright install로 받은 브라우저
        try:
            return playwright.chromium.launch(channel=channel)
        except PlaywrightError:
            continue
    return None


class BrowserFlowTests(StaticLiveServerTestCase):
    fixtures = ['items']

    @classmethod
    def setUpClass(cls):
        if sync_playwright is None:
            raise SkipTest('playwright가 없어요: pip install -r requirements-dev.txt')
        super().setUpClass()
        # playwright가 이벤트 루프를 돌려서, 이 값이 없으면 Django가 테스트의 DB 조회를 막는다.
        env = patch.dict(os.environ, {'DJANGO_ALLOW_ASYNC_UNSAFE': 'true'})
        env.start()
        cls.addClassCleanup(env.stop)
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = launch(playwright)
        if cls.browser is None:
            raise SkipTest('Edge나 Chrome을 찾지 못했어요')
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.sender = User.objects.create_user('rudolph', password=PASSWORD, nickname='루돌프')
        self.receiver = User.objects.create_user('santa', password=PASSWORD, nickname='산타')
        # 책이 한 권이라 뽑기 결과가 항상 같다.
        self.book = Book.objects.create(title='데미안', author='헤르만 헤세', publisher='민음사')
        for order, content in enumerate(QUOTES, 1):
            Excerpt.objects.create(book=self.book, order=order, content=content)
        reply = json.dumps({'quotes': [{'text': q, 'reason': '따뜻해요'} for q in QUOTES]})
        configured = patch('books.quotes.is_configured', return_value=True)
        configured.start()
        self.addCleanup(configured.stop)
        llm = patch('books.quotes.call_llm', return_value=reply)
        self.llm = llm.start()
        self.addCleanup(llm.stop)

    def path(self, name, *args):
        return self.live_server_url + reverse(name, args=args)

    def login(self, user):
        """로그인 화면에서 직접 로그인한 새 브라우저 창 (휴대폰 크기)"""
        context = self.browser.new_context(viewport={'width': 390, 'height': 844})
        self.addCleanup(context.close)
        context.set_default_timeout(10_000)
        context.route(lambda url: not url.startswith(self.live_server_url), lambda route: route.abort())
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, [], '화면에서 JS 오류가 났다'))
        page.goto(self.path('accounts:login'))
        page.get_by_label('아이디').fill(user.username)
        page.get_by_label('비밀번호').fill(PASSWORD)
        page.get_by_role('button', name='로그인').click()
        expect(page.get_by_role('heading', name=f'{user.nickname}님의 트리')).to_be_visible()
        return page

    def open_write_page(self, page, friend):
        page.goto(self.path('rollingpaper:tree', friend.username))
        page.get_by_role('link', name='책 뽑고 오너먼트 달기').click()
        page.get_by_role('link', name='이 책으로 쓰기').click()

    @staticmethod
    def choose_kind(page, label):
        page.locator('.chip', has_text=label).click()

    def test_send_read_and_reply(self):
        """친구 찾기 → 책 뽑기 → AI 인용 → 트리에 걸기 → 친구가 읽기 → 답장 → 답장 읽기"""
        sender = self.login(self.sender)
        sender.get_by_role('link', name='친구 트리 찾기').click()
        sender.get_by_label('친구 검색').fill('산타')
        sender.get_by_label('친구 검색').press('Enter')
        sender.get_by_role('link', name='@santa').click()
        sender.get_by_role('link', name='책 뽑고 오너먼트 달기').click()
        expect(sender.get_by_role('heading', name='데미안')).to_be_visible()
        sender.get_by_role('link', name='이 책으로 쓰기').click()

        sender.get_by_role('button', name='AI 추천 문장 받기').click()
        sender.get_by_role('button', name=QUOTES[1]).click()
        expect(sender.get_by_label('인용할 문장')).to_have_value(QUOTES[1])
        expect(sender.get_by_label('문장 인용')).to_be_checked()  # 형식을 따로 고르지 않아도 된다
        sender.get_by_label('메시지', exact=True).fill('올해 고마웠어')
        sender.locator('.ornament-option:has(input)').nth(1).click()
        sender.get_by_role('button', name='트리에 걸기').click()

        expect(sender).to_have_url(self.path('rollingpaper:tree', 'santa'))
        expect(sender.locator('.ornament')).to_have_count(1)
        message = Message.objects.get()
        self.assertEqual((message.sender, message.receiver, message.book), (self.sender, self.receiver, self.book))

        receiver = self.login(self.receiver)
        receiver.locator('.ornament').click()
        letter = receiver.locator('.letter')
        for text in ('From. 루돌프', '데미안', QUOTES[1], '올해 고마웠어'):
            expect(letter).to_contain_text(text)

        receiver.get_by_role('link', name='답장 오너먼트 달기').click()
        receiver.get_by_role('link', name='이 책으로 쓰기').click()
        self.choose_kind(receiver, '책 추천')
        receiver.get_by_label('메시지', exact=True).fill('나도 고마워')
        receiver.locator('.ornament-option:has(input)').first.click()
        receiver.get_by_role('button', name='트리에 걸기').click()
        expect(receiver).to_have_url(self.path('rollingpaper:tree', 'rudolph'))

        sender.get_by_role('link', name='내 트리', exact=True).click()
        sender.locator('.ornament--reply').click()
        expect(sender.get_by_text('내 메시지에 온 답장이에요')).to_be_visible()
        expect(sender.locator('.letter')).to_contain_text('나도 고마워')

    def test_send_from_book_page_and_find_my_message(self):
        """책 정보 → 친구 고르기 → 뽑기 없이 쓰기 → 친구 트리에서 내 메시지 알아보기"""
        elf = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        Message.objects.create(sender=elf, receiver=self.receiver, book=self.book,
                               kind='RECOMMEND', ornament_id=1, content='엘프가 씀')
        page = self.login(self.sender)
        page.goto(self.path('books:detail', self.book.pk))
        page.get_by_role('link', name='이 책으로 메시지 보내기').click()
        page.get_by_label('친구 검색').fill('산타')
        page.get_by_label('친구 검색').press('Enter')
        page.get_by_role('link', name='@santa').click()
        expect(page).to_have_url(self.path('rollingpaper:create', 'santa', self.book.pk))
        self.choose_kind(page, '책 추천')
        page.get_by_label('메시지', exact=True).fill('내가 고른 책')
        page.locator('.ornament-option:has(input)').first.click()
        page.get_by_role('button', name='트리에 걸기').click()

        expect(page.locator('.ornament')).to_have_count(2)
        mine = page.locator('.ornament:has(.mine-badge)')
        expect(mine).to_have_count(1)
        mine.click()
        expect(page.locator('.letter')).to_contain_text('내가 고른 책')

    def test_leaving_unfinished_message_asks_first(self):
        page = self.login(self.sender)
        self.open_write_page(page, self.receiver)
        page.get_by_label('메시지', exact=True).click()
        page.keyboard.type('쓰던 글')
        dialogs = []

        def answer(dialog):
            dialogs.append(dialog.type)
            # 처음에는 남고, 두 번째에는 나간다.
            dialog.dismiss() if len(dialogs) == 1 else dialog.accept()

        page.on('dialog', answer)
        home = page.get_by_role('link', name='내 트리로 가기')
        home.click(no_wait_after=True)
        expect(page.get_by_label('메시지', exact=True)).to_have_value('쓰던 글')
        self.assertEqual(dialogs, ['beforeunload'])
        home.click(no_wait_after=True)
        expect(page).to_have_url(self.path('home'))
        self.assertEqual(dialogs, ['beforeunload'] * 2)
        self.assertFalse(Message.objects.exists())

    def test_back_after_editing_skips_the_form(self):
        message = Message.objects.create(sender=self.sender, receiver=self.receiver, book=self.book,
                                         kind='RECOMMEND', ornament_id=1, content='처음')
        page = self.login(self.sender)
        page.goto(self.path('rollingpaper:tree', 'santa'))
        page.locator('.ornament').click()
        page.get_by_role('link', name='수정하기').click()
        page.get_by_label('메시지', exact=True).fill('고친 글')
        page.get_by_role('button', name='저장하기').click()
        expect(page.locator('.letter')).to_contain_text('고친 글')
        expect(page).to_have_url(self.path('rollingpaper:detail', message.pk))
        page.get_by_label('뒤로 가기').click()
        expect(page).to_have_url(self.path('rollingpaper:tree', 'santa'))

    def test_back_after_review_skips_the_form(self):
        page = self.login(self.sender)
        page.goto(self.path('books:detail', self.book.pk))
        page.get_by_role('link', name='리뷰 쓰기').click()
        page.get_by_label('4점').click()
        page.get_by_label('리뷰', exact=True).fill('좋았다')
        page.get_by_role('button', name='리뷰 등록').click()
        expect(page.get_by_text('좋았다')).to_be_visible()
        page.get_by_label('뒤로 가기').click()
        expect(page).to_have_url(self.path('books:list'))

    def write_message(self, page, content):
        self.open_write_page(page, self.receiver)
        self.choose_kind(page, '책 추천')
        page.get_by_label('메시지', exact=True).fill(content)
        page.locator('.ornament-option:has(input)').first.click()

    # go_back()은 휴대폰이나 브라우저 자체의 뒤로 가기다.
    def test_phone_back_after_sending_skips_the_form(self):
        page = self.login(self.sender)
        self.write_message(page, '한 번만 보낸다')
        page.get_by_role('button', name='트리에 걸기').click()
        expect(page.get_by_text('오너먼트를 걸었어요')).to_be_visible()
        expect(page).to_have_url(self.path('rollingpaper:tree', 'santa'))
        page.go_back()
        expect(page).to_have_url(self.path('rollingpaper:draw', 'santa'))
        self.assertEqual(Message.objects.count(), 1)

    def test_phone_back_after_editing_shows_new_text(self):
        message = Message.objects.create(sender=self.sender, receiver=self.receiver, book=self.book,
                                         kind='RECOMMEND', ornament_id=1, content='처음')
        page = self.login(self.sender)
        page.goto(self.path('rollingpaper:detail', message.pk))
        page.get_by_role('link', name='수정하기').click()
        page.get_by_label('메시지', exact=True).fill('고친 글')
        page.get_by_role('button', name='저장하기').click()
        expect(page.locator('.letter')).to_contain_text('고친 글')
        page.go_back()
        expect(page).to_have_url(self.path('rollingpaper:detail', message.pk))
        expect(page.locator('.letter')).to_contain_text('고친 글')

    def test_phone_back_after_review_skips_the_form(self):
        page = self.login(self.sender)
        page.goto(self.path('books:detail', self.book.pk))
        page.get_by_role('link', name='리뷰 쓰기').click()
        page.get_by_label('4점').click()
        page.get_by_label('리뷰', exact=True).fill('좋았다')
        page.get_by_role('button', name='리뷰 등록').click()
        expect(page.get_by_text('좋았다')).to_be_visible()
        page.go_back()
        expect(page).to_have_url(self.path('books:detail', self.book.pk))
        expect(page.get_by_text('좋았다')).to_be_visible()

    def test_double_click_sends_once(self):
        page = self.login(self.sender)
        self.write_message(page, '두 번 눌러도 하나')
        page.get_by_role('button', name='트리에 걸기').dblclick()
        expect(page.locator('.ornament')).to_have_count(1)
        self.assertEqual(Message.objects.count(), 1)

    def test_input_error_keeps_what_i_wrote(self):
        page = self.login(self.sender)
        self.write_message(page, '지워지면 안 되는 글')
        page.evaluate("document.querySelectorAll('[name=ornament]').forEach((el) => { el.value = '9999'; })")
        page.get_by_role('button', name='트리에 걸기').click()
        expect(page.locator('.errorlist')).to_be_visible()
        expect(page.get_by_label('메시지', exact=True)).to_have_value('지워지면 안 되는 글')
        self.assertFalse(Message.objects.exists())

    def test_lost_connection_lets_me_send_again(self):
        page = self.login(self.sender)
        self.write_message(page, '다시 보낸다')
        dialogs = []
        page.on('dialog', lambda dialog: (dialogs.append(dialog.type), dialog.accept()))
        page.context.set_offline(True)
        page.get_by_role('button', name='트리에 걸기').click()
        expect(page.get_by_role('button', name='트리에 걸기')).to_be_enabled()
        expect(page.get_by_label('메시지', exact=True)).to_have_value('다시 보낸다')
        self.assertEqual(dialogs, ['alert'])
        page.context.set_offline(False)
        page.get_by_role('button', name='트리에 걸기').click()
        expect(page).to_have_url(self.path('rollingpaper:tree', 'santa'))
        self.assertEqual(Message.objects.count(), 1)

    def test_can_send_when_ai_fails(self):
        self.llm.side_effect = quotes.LLMTimeout
        page = self.login(self.sender)
        self.open_write_page(page, self.receiver)
        page.get_by_role('button', name='AI 추천 문장 받기').click()
        expect(page.get_by_text('추천이 너무 오래 걸려요')).to_be_visible()
        self.choose_kind(page, '책 추천')
        page.get_by_label('메시지', exact=True).fill('직접 쓴 메시지')
        page.locator('.ornament-option:has(input)').first.click()
        page.get_by_role('button', name='트리에 걸기').click()
        expect(page).to_have_url(self.path('rollingpaper:tree', 'santa'))
        self.assertEqual(Message.objects.get().content, '직접 쓴 메시지')

    def test_others_message_shows_notice_instead_of_opening(self):
        elf = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        Message.objects.create(sender=self.sender, receiver=self.receiver, book=self.book,
                               ornament_id=1, content='비밀 이야기')
        page = self.login(elf)
        page.goto(self.path('rollingpaper:tree', 'santa'))
        page.locator('.ornament').click()
        expect(page.get_by_text('메시지는 트리 주인만 읽을 수 있어요')).to_be_visible()
        expect(page).to_have_url(self.path('rollingpaper:tree', 'santa'))
        expect(page.get_by_text('비밀 이야기')).to_have_count(0)
