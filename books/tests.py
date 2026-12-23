import io
import json
import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.core.management import CommandError, call_command
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from django.urls import reverse
from PIL import Image

from accounts.models import User
from rollingpaper.models import Message
from shop.models import Item

from . import covers, quotes
from .models import Book, Excerpt, QuoteLog, QuoteUsage, Review


class BookTestBase(TestCase):
    fixtures = ['items']  # 메시지에 기본 오너먼트가 필요하다

    def setUp(self):
        self.me = User.objects.create_user('me', password='pw-booktree-1', nickname='나')
        self.friend = User.objects.create_user('friend', password='pw-booktree-1', nickname='친구')
        self.ornament = Item.objects.get(pk=1)
        self.client.force_login(self.me)

    def make_book(self, title, author='작가'):
        return Book.objects.create(title=title, author=author, publisher='출판사')

    def gift(self, book, times=1):
        for _ in range(times):
            Message.objects.create(sender=self.me, receiver=self.friend, book=book,
                                   kind='RECOMMEND', content='추천해요', ornament=self.ornament)

    def review(self, book, user, rating):
        return Review.objects.create(book=book, user=user, rating=rating, content='좋아요')


class BookListTests(BookTestBase):
    """S13 책장 (FR-02, FR-13)"""

    def titles(self, response, key='books'):
        return [b.title for b in response.context[key]]

    def test_default_sort_is_popular(self):
        a, b = self.make_book('가'), self.make_book('나')
        self.gift(b, 2)
        self.gift(a, 1)
        response = self.client.get(reverse('books:list'))
        self.assertEqual(response.context['sort'], 'popular')
        self.assertEqual(self.titles(response), ['나', '가'])

    def test_rating_sort_puts_unreviewed_last(self):
        a, b, c = self.make_book('가'), self.make_book('나'), self.make_book('다')
        self.review(b, self.me, 3)
        self.review(c, self.me, 5)
        response = self.client.get(reverse('books:list'), {'sort': 'rating'})
        self.assertEqual(self.titles(response), ['다', '나', '가'])

    def test_new_sort(self):
        self.make_book('먼저')
        self.make_book('나중')
        response = self.client.get(reverse('books:list'), {'sort': 'new'})
        self.assertEqual(self.titles(response), ['나중', '먼저'])

    def test_unknown_sort_falls_back_to_popular(self):
        response = self.client.get(reverse('books:list'), {'sort': 'hack'})
        self.assertEqual(response.context['sort'], 'popular')

    def test_search_by_title_or_author(self):
        self.make_book('어린 왕자', '생텍쥐페리')
        self.make_book('데미안', '헤세')
        self.assertEqual(self.titles(self.client.get(reverse('books:list'), {'q': '왕자'})), ['어린 왕자'])
        self.assertEqual(self.titles(self.client.get(reverse('books:list'), {'q': '헤세'})), ['데미안'])

    def test_top5_ties_sorted_by_title(self):
        for title in ['마', '라', '다', '나', '가', '바']:
            self.gift(self.make_book(title), 1)
        response = self.client.get(reverse('books:list'))
        self.assertEqual(self.titles(response, 'top5'), ['가', '나', '다', '라', '마'])

    def test_deleted_message_is_not_counted(self):
        book = self.make_book('가')
        self.gift(book, 2)
        Message.objects.filter(book=book).first().delete()
        self.assertEqual(Book.objects.with_stats().get(pk=book.pk).gift_count, 1)


class BookDetailTests(BookTestBase):
    """S14 도서 상세 (FR-02, FR-12, FR-13)"""

    def test_stats_are_correct_with_reviews_and_messages(self):
        # 리뷰와 메시지를 같이 JOIN해도 평균과 개수가 부풀지 않는지 확인
        book = self.make_book('가')
        self.review(book, self.me, 4)
        self.review(book, self.friend, 5)
        self.gift(book, 3)
        b = self.client.get(reverse('books:detail', args=[book.pk])).context['book']
        self.assertEqual((b.avg_rating, b.review_count, b.gift_count), (4.5, 2, 3))

    def test_my_review_is_separated(self):
        book = self.make_book('가')
        mine = self.review(book, self.me, 5)
        other = self.review(book, self.friend, 3)
        response = self.client.get(reverse('books:detail', args=[book.pk]))
        self.assertEqual(response.context['my_review'], mine)
        self.assertEqual(list(response.context['reviews']), [other])

    def test_no_review_message(self):
        book = self.make_book('가')
        self.assertContains(self.client.get(reverse('books:detail', args=[book.pk])), '첫 리뷰를 남겨 주세요')

    def test_missing_book_is_404(self):
        self.assertEqual(self.client.get(reverse('books:detail', args=[999])).status_code, 404)

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('books:list')).status_code, 302)


class LoadExcerptsTests(TestCase):
    """발췌문 모델과 load_excerpts 명령 (CR-001)"""

    def setUp(self):
        self.book = Book.objects.create(title='데미안', author='헤르만 헤세', publisher='민음사')
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)

    def load(self, data):
        path = Path(self.tmpdir.name) / 'excerpts.json'
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        out = StringIO()
        call_command('load_excerpts', str(path), stdout=out)
        return out.getvalue()

    def entry(self, excerpts, title='데미안', author='헤르만 헤세'):
        return {'title': title, 'author': author, 'excerpts': excerpts}

    def contents(self):
        return list(self.book.excerpts.values_list('content', flat=True))

    def test_loads_in_order(self):
        self.load([self.entry(['하나', '둘', '셋'])])
        self.assertEqual(self.contents(), ['하나', '둘', '셋'])
        self.assertEqual(list(self.book.excerpts.values_list('order', flat=True)), [1, 2, 3])

    def test_reload_replaces(self):
        self.load([self.entry(['하나', '둘', '셋', '넷'])])
        self.load([self.entry(['가', '나', '다'])])
        self.assertEqual(self.contents(), ['가', '나', '다'])

    def test_unknown_book_skipped(self):
        out = self.load([self.entry(['하나'], title='없는 책')])
        self.assertIn('등록된 책이 없어서', out)
        self.assertFalse(Excerpt.objects.exists())

    def test_too_long_excerpt_not_saved(self):
        out = self.load([self.entry(['짧은 글', '가' * 601, '또 짧은 글', '셋째'])])
        self.assertIn('저장하지 않았어요', out)
        self.assertEqual(self.contents(), ['짧은 글', '또 짧은 글', '셋째'])

    def test_warns_on_count_but_saves(self):
        out = self.load([self.entry(['하나'])])
        self.assertIn('권장 3~5개', out)
        self.assertEqual(self.contents(), ['하나'])

    def test_bad_file(self):
        with self.assertRaises(CommandError):
            call_command('load_excerpts', str(Path(self.tmpdir.name) / 'none.json'), stdout=StringIO())

    def test_example_file_matches_fixture(self):
        """저장소에 올린 예시 파일이 실제로 불러와지는지"""
        call_command('loaddata', 'books', verbosity=0)
        out = StringIO()
        call_command('load_excerpts', 'data/excerpts.example.json', stdout=out)
        self.assertIn('도서 1권, 발췌문 3개', out.getvalue())

    def test_public_domain_file_loads_cleanly(self):
        """저작권 만료 작품 발췌문이 fixture 도서와 맞고, 경고 없이(도서당 3~5개, 600자 이내) 불러와지는지"""
        call_command('loaddata', 'books', verbosity=0)
        out = StringIO()
        call_command('load_excerpts', 'data/excerpts_public_domain.json', stdout=out)
        self.assertEqual(out.getvalue().strip(), '도서 9권, 발췌문 38개를 불러왔어요.')
        # 불러온 원문에 그대로 있는 문장이어야 추천 검증을 통과한다.
        book = Book.objects.get(title='하늘과 바람과 별과 시')
        candidates = [{'text': '오늘 밤에도 별이 바람에 스치운다.', 'reason': ''}, {'text': '지어낸 문장', 'reason': ''}]
        self.assertEqual([q['text'] for q in quotes.verify_quotes(candidates, book.excerpts.all())],
                         ['오늘 밤에도 별이 바람에 스치운다.'])

    def test_unique_order_per_book(self):
        Excerpt.objects.create(book=self.book, order=1, content='하나')
        with self.assertRaises(IntegrityError):
            Excerpt.objects.create(book=self.book, order=1, content='둘')


LLM_ON = {'LLM_BASE_URL': 'https://llm.test', 'LLM_API_KEY': 'test-key', 'QUOTE_DAILY_LIMIT': 20}


def llm_reply(*quotes_):
    """call_llm이 돌려줄 가짜 응답 텍스트"""
    return json.dumps({'quotes': [{'text': t, 'reason': '이유'} for t in quotes_]}, ensure_ascii=False)


@override_settings(**LLM_ON)
class QuoteRecommendTests(TestCase):
    """AI 인용 추천 API (CR-001, interface.md 3.6). LLM은 mock으로 바꾼다."""

    def setUp(self):
        self.user = User.objects.create_user('elf', password='pw-booktree-1', nickname='엘프')
        self.book = Book.objects.create(title='데미안', author='헤르만 헤세', publisher='민음사')
        Excerpt.objects.create(book=self.book, order=1, content='첫 번째 발췌문이다.\n둘째 줄도 있다.')
        Excerpt.objects.create(book=self.book, order=2, content='두 번째 발췌문이다.')
        self.url = reverse('books:quotes', args=[self.book.pk])
        self.client.force_login(self.user)

    def post(self, reply=None, side_effect=None):
        with patch('books.quotes.call_llm', return_value=reply, side_effect=side_effect) as mock:
            res = self.client.post(self.url)
        self.mock = mock
        return res

    def usage(self):
        u = QuoteUsage.objects.filter(user=self.user).first()
        return u.count if u else 0

    def test_success(self):
        res = self.post(llm_reply('첫 번째 발췌문이다.', '두 번째 발췌문이다.'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual([q['text'] for q in res.json()['quotes']], ['첫 번째 발췌문이다.', '두 번째 발췌문이다.'])
        self.assertEqual(res.json()['remaining'], 19)
        self.assertEqual(res.json()['source'], 'book')
        log = QuoteLog.objects.get()
        self.assertEqual((log.status, log.result_count), ('OK', 2))

    def test_made_up_and_rewritten_quotes_are_dropped(self):
        res = self.post(llm_reply('발췌문에 없는 문장', '두 번째 발췌문이었다.', '두 번째 발췌문이다.'))
        self.assertEqual([q['text'] for q in res.json()['quotes']], ['두 번째 발췌문이다.'])

    def test_quote_mark_differences_do_not_break_matching(self):
        """원문의 " 를 “ ”로, ` 를 '로 바꿔 써도 같은 문장으로 보고, 원문 표기대로 돌려준다."""
        Excerpt.objects.create(book=self.book, order=3, content='"난 감자 안 먹는다. 너나 먹어라."')
        Excerpt.objects.create(book=self.book, order=4, content="그때에 내 말이 `잊었노라'")
        res = self.post(llm_reply('“난 감자 안 먹는다. 너나 먹어라.”', "그때에 내 말이 '잊었노라'", '“고쳐 쓴 감자 문장”'))
        self.assertEqual([q['text'] for q in res.json()['quotes']],
                         ['"난 감자 안 먹는다. 너나 먹어라."', "그때에 내 말이 `잊었노라'"])

    def test_extra_outer_quote_marks_are_ignored(self):
        """원문에 없는 따옴표로 감싸 와도 원문 표기(따옴표 없이)로 돌려준다."""
        res = self.post(llm_reply('“두 번째 발췌문이다.”'))
        self.assertEqual([q['text'] for q in res.json()['quotes']], ['두 번째 발췌문이다.'])

    def test_same_quote_with_different_marks_counted_once(self):
        Excerpt.objects.create(book=self.book, order=3, content='"너나 먹어라."')
        res = self.post(llm_reply('"너나 먹어라."', '“너나 먹어라.”'))
        self.assertEqual(len(res.json()['quotes']), 1)

    def test_line_breaks_do_not_break_matching(self):
        res = self.post(llm_reply('첫 번째 발췌문이다. 둘째 줄도 있다.'))
        self.assertEqual(len(res.json()['quotes']), 1)

    def test_long_duplicate_and_extra_quotes_filtered(self):
        Excerpt.objects.create(book=self.book, order=3, content='가' * 200)
        res = self.post(llm_reply('가' * 151, '두 번째 발췌문이다.', '두 번째 발췌문이다.',
                                  '첫 번째 발췌문이다.', '둘째 줄도 있다.', '가' * 10))
        texts = [q['text'] for q in res.json()['quotes']]
        self.assertEqual(texts, ['두 번째 발췌문이다.', '첫 번째 발췌문이다.', '둘째 줄도 있다.'])

    def test_fenced_json_is_accepted(self):
        res = self.post('```json\n' + llm_reply('두 번째 발췌문이다.') + '\n```')
        self.assertEqual(res.status_code, 200)

    def test_prompt_contains_excerpts(self):
        self.post(llm_reply())
        prompt = self.mock.call_args.args[1]
        self.assertIn('[2] 두 번째 발췌문이다.', prompt)
        self.assertEqual(self.mock.call_args.kwargs['timeout'], 10)

    def test_timeout(self):
        res = self.post(side_effect=quotes.LLMTimeout)
        self.assertEqual((res.status_code, res.json()['error']['code']), (504, 'TIMEOUT'))
        self.assertEqual(self.usage(), 1)  # 실패해도 횟수는 돌려주지 않는다 (CR-001 가정 2)

    def test_llm_error_and_bad_json(self):
        res = self.post(side_effect=quotes.LLMError)
        self.assertEqual((res.status_code, res.json()['error']['code']), (502, 'LLM_ERROR'))
        res = self.post('그냥 문장')
        self.assertEqual(res.status_code, 502)
        self.assertEqual(QuoteLog.objects.filter(status='BAD_RESPONSE').count(), 1)

    def post_no_excerpt(self, reply, description='겨울밤 친구를 그리워하는 이야기'):
        """발췌문이 없는 책: AI가 책 정보로 새 문장을 쓴다."""
        book = Book.objects.create(title='빈 책', author='누군가', publisher='어딘가', description=description)
        with patch('books.quotes.call_llm', return_value=reply) as mock:
            res = self.client.post(reverse('books:quotes', args=[book.pk]))
        self.mock = mock
        return res

    def test_no_excerpt_generates_new_quotes(self):
        res = self.post_no_excerpt(llm_reply('멀리 있어도 마음은 닿는다.', '눈 오는 밤엔 네가 생각나.'))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['source'], 'ai')
        # 원문 대조 없이 그대로 통과한다
        self.assertEqual([q['text'] for q in res.json()['quotes']],
                         ['멀리 있어도 마음은 닿는다.', '눈 오는 밤엔 네가 생각나.'])
        self.assertEqual(self.usage(), 1)
        system, prompt = self.mock.call_args.args
        self.assertIs(system, quotes.GENERATE_PROMPT)
        self.assertIn('빈 책 / 누군가', prompt)
        self.assertIn('소개: 겨울밤 친구를 그리워하는 이야기', prompt)
        self.assertNotIn('발췌문', prompt)

    def test_generated_quotes_are_cleaned(self):
        res = self.post_no_excerpt(llm_reply('가' * 151, '같은 문장', '같은 문장', '둘', '셋', '넷'))
        self.assertEqual([q['text'] for q in res.json()['quotes']], ['같은 문장', '둘', '셋'])

    def test_generate_prompt_trims_or_skips_description(self):
        self.post_no_excerpt(llm_reply('문장'), description='나' * 500)
        self.assertIn('소개: ' + '나' * quotes.MAX_DESCRIPTION,self.mock.call_args.args[1])
        self.assertNotIn('나' * (quotes.MAX_DESCRIPTION + 1), self.mock.call_args.args[1])
        self.post_no_excerpt(llm_reply('문장'), description='')
        self.assertNotIn('소개', self.mock.call_args.args[1])

    def test_daily_limit(self):
        for _ in range(20):
            self.assertEqual(self.post(llm_reply()).status_code, 200)
        res = self.post(llm_reply())
        self.assertEqual((res.status_code, res.json()['error']['code']), (429, 'DAILY_LIMIT'))
        self.assertEqual(res.json()['remaining'], 0)
        self.assertEqual(self.usage(), 20)
        self.mock.assert_not_called()

    def test_quota_resets_next_day(self):
        QuoteUsage.objects.create(user=self.user, date=timezone.localdate() - timedelta(days=1), count=20)
        self.assertEqual(self.post(llm_reply()).json()['remaining'], 19)

    def test_quota_is_per_user(self):
        QuoteUsage.objects.create(user=self.user, date=timezone.localdate(), count=20)
        other = User.objects.create_user('santa', password='pw-booktree-1', nickname='산타')
        self.client.force_login(other)
        self.assertEqual(self.post(llm_reply()).status_code, 200)

    def test_db_blocks_over_limit(self):
        with self.assertRaises(IntegrityError):
            QuoteUsage.objects.create(user=self.user, date=timezone.localdate(), count=21)

    def test_login_required_json(self):
        self.client.logout()
        res = self.post(llm_reply())
        self.assertEqual((res.status_code, res.json()['error']['code']), (401, 'LOGIN_REQUIRED'))

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url).status_code, 403)

    def test_missing_book(self):
        res = self.client.post(reverse('books:quotes', args=[9999]))
        self.assertEqual((res.status_code, res.json()['error']['code']), (404, 'BOOK_NOT_FOUND'))

    @override_settings(LLM_BASE_URL='', LLM_API_KEY='')
    def test_not_configured_keeps_quota(self):
        res = self.client.post(self.url)
        self.assertEqual(res.status_code, 502)
        self.assertEqual(self.usage(), 0)


class ReviewTests(TestCase):
    """S15 리뷰 쓰기·수정·삭제 (FR-12, NFR-03, NFR-04)"""

    def setUp(self):
        self.me = User.objects.create_user('elf', password='pw-booktree-1', nickname='엘프')
        self.other = User.objects.create_user('santa', password='pw-booktree-1', nickname='산타')
        self.book = Book.objects.create(title='데미안', author='헤르만 헤세', publisher='민음사')
        self.client.force_login(self.me)

    def create(self, **data):
        return self.client.post(reverse('books:review_create', args=[self.book.pk]),
                                {'rating': 4, 'content': '좋았다', **data})

    def test_create(self):
        res = self.create()
        self.assertRedirects(res, reverse('books:detail', args=[self.book.pk]))
        review = Review.objects.get()
        self.assertEqual((review.user, review.rating, review.content), (self.me, 4, '좋았다'))

    def test_back_after_review_goes_to_list_not_form(self):
        self.create()
        detail = reverse('books:detail', args=[self.book.pk])
        back = f'href="{reverse("books:list")}" aria-label="뒤로 가기"'
        for path in (reverse('books:review_create', args=[self.book.pk]),
                     reverse('books:review_update', args=[Review.objects.get().pk]), detail):
            with self.subTest(path):
                self.assertContains(self.client.get(detail, headers={'referer': 'http://testserver' + path}), back)
        self.assertNotContains(self.client.get(detail, headers={'referer': 'http://testserver/books/'}), back)

    def test_detail_shows_stats_and_my_review_first(self):
        Review.objects.create(user=self.other, book=self.book, rating=2, content='별로')
        self.create(rating=4)
        res = self.client.get(reverse('books:detail', args=[self.book.pk]))
        self.assertEqual(res.context['book'].review_count, 2)
        self.assertEqual(res.context['book'].avg_rating, 3)
        self.assertEqual(res.context['my_review'].user, self.me)
        self.assertNotContains(res, reverse('books:review_create', args=[self.book.pk]))

    def test_second_review_goes_to_edit(self):
        self.create()
        mine = Review.objects.get()
        res = self.client.get(reverse('books:review_create', args=[self.book.pk]))
        self.assertRedirects(res, reverse('books:review_update', args=[mine.pk]))
        self.create(content='또 씀')
        self.assertEqual(Review.objects.count(), 1)

    def test_validation(self):
        for bad in ({'rating': 0}, {'rating': 6}, {'content': ''}, {'content': '   '}, {'content': '가' * 501}):
            res = self.create(**bad)
            self.assertEqual(res.status_code, 200, bad)
        self.assertFalse(Review.objects.exists())
        self.create(content='가' * 500)
        self.assertEqual(Review.objects.count(), 1)

    def test_update(self):
        self.create()
        review = Review.objects.get()
        res = self.client.post(reverse('books:review_update', args=[review.pk]), {'rating': 5, 'content': '다시 보니 최고'})
        self.assertRedirects(res, reverse('books:detail', args=[self.book.pk]))
        review.refresh_from_db()
        self.assertEqual((review.rating, review.content), (5, '다시 보니 최고'))

    def test_delete_only_by_post(self):
        self.create()
        review = Review.objects.get()
        url = reverse('books:review_delete', args=[review.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), reverse('books:detail', args=[self.book.pk]))
        self.assertFalse(Review.objects.exists())

    def test_others_cannot_edit_or_delete(self):
        review = Review.objects.create(user=self.other, book=self.book, rating=3, content='남의 리뷰')
        self.assertEqual(self.client.get(reverse('books:review_update', args=[review.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('books:review_update', args=[review.pk]),
                                          {'rating': 1, 'content': '바꿈'}).status_code, 403)
        self.assertEqual(self.client.post(reverse('books:review_delete', args=[review.pk])).status_code, 403)
        review.refresh_from_db()
        self.assertEqual(review.content, '남의 리뷰')

    def test_missing_book_or_review_404(self):
        self.assertEqual(self.client.get(reverse('books:review_create', args=[9999])).status_code, 404)
        self.assertEqual(self.client.get(reverse('books:review_update', args=[9999])).status_code, 404)

    def test_login_required(self):
        self.client.logout()
        url = reverse('books:review_create', args=[self.book.pk])
        self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")

    def test_book_with_review_cannot_be_deleted(self):
        self.create()
        with self.assertRaises(ProtectedError):
            self.book.delete()


@override_settings(**LLM_ON)
class CallLLMTests(TestCase):
    """GMS를 거친 Messages API 호출 (CR-001-3). 실제 네트워크 호출은 하지 않는다."""

    def fake_response(self, text='{"quotes": []}', stop_reason='end_turn'):
        block = type('Block', (), {'type': 'text', 'text': text})()
        return type('Response', (), {'content': [block], 'stop_reason': stop_reason})()

    def call(self, model='claude-haiku-5-5', **response):
        with patch('books.quotes.get_client') as get_client:
            client = get_client.return_value
            client.messages.create.return_value = self.fake_response(**response)
            client.beta.messages.create.return_value = self.fake_response(**response)
            text = quotes.call_llm('system', 'prompt', model=model, timeout=10)
        return text, client

    def test_client_sends_key_as_x_api_key_only(self):
        client = quotes.get_client(10)
        self.assertEqual(client.default_headers['x-api-key'], 'test-key')
        self.assertNotIn('Authorization', {k for k, v in client.default_headers.items() if isinstance(v, str)})
        self.assertEqual(client.max_retries, 0)

    def test_haiku_request(self):
        text, client = self.call('claude-haiku-5-5')
        self.assertEqual(text, '{"quotes": []}')
        kwargs = client.messages.create.call_args.kwargs
        self.assertEqual(kwargs['thinking'], {'type': 'disabled'})
        self.assertEqual(kwargs['output_config']['effort'], 'low')
        self.assertEqual(kwargs['output_config']['format']['type'], 'json_schema')
        self.assertEqual(kwargs['system'], 'system')

    def test_sonnet_uses_between_tools_and_fallback(self):
        _, client = self.call('claude-sonnet-5-5')
        kwargs = client.beta.messages.create.call_args.kwargs
        self.assertEqual(kwargs['thinking'], {'type': 'between_tools'})
        self.assertEqual(kwargs['fallbacks'], 'default')
        client.messages.create.assert_not_called()

    def test_other_model_has_no_thinking_param(self):
        _, client = self.call('claude-sonnet-5')
        self.assertNotIn('thinking', client.messages.create.call_args.kwargs)

    def test_refusal_and_cut_off(self):
        with self.assertRaises(quotes.LLMError):
            self.call(stop_reason='refusal')
        with self.assertRaises(quotes.BadResponse):
            self.call(stop_reason='max_tokens')

    def test_errors_are_mapped(self):
        import anthropic
        import httpx2
        request = httpx2.Request('POST', 'https://llm.test/v1/messages')
        cases = [
            (anthropic.APITimeoutError(request=request), quotes.LLMTimeout),
            (anthropic.APIConnectionError(request=request), quotes.LLMError),
        ]
        for error, expected in cases:
            with patch('books.quotes.get_client') as get_client:
                get_client.return_value.messages.create.side_effect = error
                with self.assertRaises(expected):
                    quotes.call_llm('s', 'p', model='claude-haiku-5-5', timeout=10)


@override_settings(NL_API_KEY='nl-key')
class FetchCoversTests(TestCase):
    """fetch_covers 명령과 표지 표시. 국립중앙도서관 API는 covers.get_json을 바꿔 끼워 흉내 낸다."""

    def setUp(self):
        self.book = Book.objects.create(title='어린 왕자', author='앙투안 드 생텍쥐페리', publisher='열린책들')

    @staticmethod
    def nl_doc(title='어린 왕자', author='지은이: 앙투안 드 생텍쥐페리 ; 옮긴이: 황현산', publisher='열린책들',
               isbn='9788932917245', cover='https://nl.example/cover.jpg'):
        return {'TITLE': title, 'AUTHOR': author, 'PUBLISHER': publisher, 'EA_ISBN': isbn, 'TITLE_URL': cover}

    def run_cmd(self, responses, *args):
        """responses: 호출 순서대로 돌려줄 JSON(또는 예외). 실제 요청 (url, params) 목록도 돌려준다."""
        calls = []
        replies = iter(responses)

        def fake_get_json(url, params):
            calls.append((url, params))
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply
            return reply

        out = StringIO()
        with patch('books.covers.get_json', side_effect=fake_get_json), \
                patch('books.covers.cover_ok', side_effect=lambda url: 'placeholder' not in url), \
                patch('books.covers.make_thumb') as self.make_thumb, \
                patch('books.management.commands.fetch_covers.PAUSE', 0):
            call_command('fetch_covers', *args, stdout=out)
        self.book.refresh_from_db()
        return calls, out.getvalue()

    def test_title_search_saves_isbn_and_cover(self):
        """ISBN이 없으면 제목으로 찾고, 제목·저자가 맞는 결과의 ISBN과 표지를 저장한다."""
        calls, _ = self.run_cmd([{'docs': [self.nl_doc()]}])
        self.assertEqual(self.book.isbn, '9788932917245')
        self.assertEqual(self.book.cover_url, 'https://nl.example/cover.jpg')
        self.assertEqual((calls[0][1]['title'], calls[0][1]['publisher']), ('어린 왕자', '열린책들'))
        self.assertEqual(len(calls), 1)  # 출판사로 바로 찾았으니 다시 찾지 않는다

    def test_falls_back_to_title_only_search(self):
        """제목+출판사로 맞는 결과가 없으면 제목만으로 다시 찾는다."""
        calls, _ = self.run_cmd([{'docs': []}, {'docs': [self.nl_doc(publisher='다른출판사')]}])
        self.assertNotIn('publisher', calls[1][1])
        self.assertEqual(self.book.cover_url, 'https://nl.example/cover.jpg')

    def test_prefers_paper_book_with_cover_and_saves_https(self):
        """'(주)열린책들'도 같은 출판사로 보고, 표지 있는 종이책을 고른다. http 표지는 https로 저장한다."""
        ebook = dict(self.nl_doc(publisher='(주)열린책들', isbn='9780000000002', cover='http://nl.example/e.jpg'), EBOOK_YN='Y')
        no_cover = self.nl_doc(isbn='9780000000003', cover='')
        paper = dict(self.nl_doc(publisher='(주)열린책들', cover='http://nl.example/p.jpg'), EBOOK_YN='N')
        self.run_cmd([{'docs': [ebook, no_cover, paper]}])
        self.assertEqual(self.book.cover_url, 'https://nl.example/p.jpg')
        self.assertEqual(self.book.isbn, '9788932917245')

    def test_prefers_same_publisher(self):
        other = self.nl_doc(publisher='다른출판사', isbn='9780000000001', cover='https://nl.example/other.jpg')
        self.run_cmd([{'docs': [other, self.nl_doc()]}])
        self.assertEqual(self.book.isbn, '9788932917245')

    def test_no_matching_title_or_author_is_skipped(self):
        """비슷한 책만 나오면 추측하지 않고 건너뛴다."""
        docs = [self.nl_doc(title='작은 왕자의 철학'),
                self.nl_doc(author='지은이: 다른 사람')]
        _, out = self.run_cmd([{'docs': docs}, {'docs': docs}])
        self.assertEqual((self.book.isbn, self.book.cover_url), ('', ''))
        self.assertIn('건너뛰었어요', out)

    def test_borrows_cover_from_other_edition(self):
        """등록된 판에 표지가 없으면 같은 책 다른 판의 표지를 쓰고, ISBN은 등록된 판 것을 둔다."""
        other = self.nl_doc(publisher='다른출판사', isbn='9780000000004', cover='https://nl.example/other.jpg')
        calls, out = self.run_cmd([{'docs': [self.nl_doc(cover='')]}, {'docs': [self.nl_doc(cover=''), other]}])
        self.assertEqual((self.book.isbn, self.book.cover_url), ('9788932917245', 'https://nl.example/other.jpg'))
        self.assertNotIn('publisher', calls[1][1])
        self.assertIn('다른 판(다른출판사)', out)

    def test_placeholder_cover_is_treated_as_missing(self):
        """'이미지 없음' 그림이면 표지가 없는 것으로 보고 다른 판의 진짜 표지를 쓴다."""
        same = self.nl_doc(cover='https://nl.example/placeholder.jpg')
        other = self.nl_doc(publisher='다른출판사', isbn='9780000000005', cover='https://nl.example/real.jpg')
        self.run_cmd([{'docs': [same]}, {'docs': [same, other]}])
        self.assertEqual((self.book.isbn, self.book.cover_url), ('9788932917245', 'https://nl.example/real.jpg'))

    def test_force_clears_old_cover_when_none_found(self):
        self.book.cover_url = 'https://nl.example/placeholder.jpg'
        self.book.save()
        self.run_cmd([{'docs': [self.nl_doc(cover='')]}, {'docs': []}], '--force')
        self.assertEqual(self.book.cover_url, '')

    def test_result_without_cover_still_saves_isbn(self):
        """어느 판에도 표지가 없으면 ISBN만 저장하고, 표지 주소는 비워 둔다."""
        _, out = self.run_cmd([{'docs': [self.nl_doc(cover='')]}, {'docs': [self.nl_doc(cover='')]}])
        self.assertEqual((self.book.isbn, self.book.cover_url), ('9788932917245', ''))
        self.assertIn('표지 없음', out)

    def test_existing_isbn_uses_isbn_lookup(self):
        self.book.isbn = '9788932917245'
        self.book.save()
        calls, _ = self.run_cmd([{'docs': [self.nl_doc(title='어린왕자 (양장)')]}])
        self.assertEqual(calls[0][1]['isbn'], '9788932917245')
        self.assertNotIn('title', calls[0][1])
        self.assertEqual(self.book.cover_url, 'https://nl.example/cover.jpg')

    def test_dry_run_saves_nothing(self):
        self.run_cmd([{'docs': [self.nl_doc()]}], '--dry-run')
        self.assertEqual((self.book.isbn, self.book.cover_url), ('', ''))

    def test_skips_books_with_cover_url_unless_force(self):
        self.book.cover_url = 'https://old.example/c.jpg'
        self.book.save()
        calls, _ = self.run_cmd([])
        self.assertEqual(calls, [])
        self.run_cmd([{'docs': [self.nl_doc()]}], '--force')
        self.assertEqual(self.book.cover_url, 'https://nl.example/cover.jpg')

    def test_api_error_on_one_book_does_not_stop_others(self):
        Book.objects.create(title='데미안', author='헤르만 헤세', publisher='민음사')
        demian = self.nl_doc(title='데미안', author='헤르만 헤세 지음', publisher='민음사',
                             isbn='9788937460449', cover='https://nl.example/demian.jpg')
        # 어린 왕자: 요청 실패 → 건너뜀. 데미안: 정상으로 찾음.
        _, out = self.run_cmd([covers.CoverApiError('시간 초과'), {'docs': [demian]}])
        self.assertIn('시간 초과', out)
        self.assertEqual(Book.objects.get(title='데미안').cover_url, 'https://nl.example/demian.jpg')

    def test_isbn_already_used_by_other_book_is_not_saved(self):
        Book.objects.create(title='어린 왕자', author='앙투안 드 생텍쥐페리', publisher='다른출판사',
                            isbn='9788932917245', cover_url='https://x.example/c.jpg')
        _, out = self.run_cmd([{'docs': [self.nl_doc()]}])
        self.assertEqual(self.book.isbn, '')
        self.assertEqual(self.book.cover_url, 'https://nl.example/cover.jpg')
        self.assertIn('이미 다른 책', out)

    @override_settings(NL_API_KEY='')
    def test_no_keys_is_an_error(self):
        with self.assertRaises(CommandError):
            call_command('fetch_covers', stdout=StringIO())

    def test_bad_key_response_is_reported(self):
        _, out = self.run_cmd([{'RESULT': 'ERROR', 'ERR_MESSAGE': '인증키 오류'}])
        self.assertIn('인증키 오류', out)
        self.assertEqual(self.book.cover_url, '')

    def test_isbn13_parsing(self):
        self.assertEqual(covers.isbn13('978-89-329-1724-5'), '9788932917245')
        self.assertEqual(covers.isbn13('8932917248 9788932917245'), '9788932917245')
        self.assertEqual(covers.isbn13('8932917248'), '')

    def test_isbn_unique_only_when_filled(self):
        Book.objects.create(title='a', author='b', publisher='c')  # 빈 ISBN은 여러 권 가능
        Book.objects.create(title='d', author='e', publisher='f', isbn='9788932917245')
        with self.assertRaises(IntegrityError):
            Book.objects.create(title='g', author='h', publisher='i', isbn='9788932917245')

    def test_cover_url_is_shown_on_book_page(self):
        self.book.cover_url = 'https://nl.example/cover.jpg'
        self.book.save()
        user = User.objects.create_user(username='reader', password='pw-12345678', nickname='독자')
        self.client.force_login(user)
        res = self.client.get(reverse('books:detail', args=[self.book.pk]))
        self.assertContains(res, 'src="https://nl.example/cover.jpg"')

    def test_makes_thumbnail_only_when_saving_a_cover(self):
        self.run_cmd([{'docs': [self.nl_doc()]}], '--dry-run')
        self.make_thumb.assert_not_called()
        self.run_cmd([{'docs': [self.nl_doc()]}])
        self.make_thumb.assert_called_once()


class ThumbnailTests(TestCase):
    """작은 표지. 내려받기는 covers.download를 바꿔 끼운다."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings = override_settings(MEDIA_ROOT=tmp.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.media = Path(tmp.name)
        self.book = Book.objects.create(title='모모', author='미하엘 엔데', publisher='비룡소',
                                        cover_url='https://nl.example/a.jpg')

    @staticmethod
    def image(size=(1600, 2400), mode='RGB', fmt='JPEG'):
        out = io.BytesIO()
        Image.new(mode, size).save(out, fmt)
        return out.getvalue()

    def run_cmd(self, *args, data=None, error=None):
        out = StringIO()
        with patch('books.covers.download', return_value=data or self.image(), side_effect=error) as self.download:
            call_command('make_thumbnails', *args, stdout=out)
        self.book.refresh_from_db()
        return out.getvalue()

    def files(self):
        return [p for p in self.media.rglob('*') if p.is_file()]

    def test_shrinks_and_is_used_on_page(self):
        self.assertEqual(self.book.cover_src, 'https://nl.example/a.jpg')
        self.run_cmd()
        with Image.open(self.book.thumb.path) as image:
            self.assertEqual((image.format, image.size), ('JPEG', (400, 600)))
        self.client.force_login(User.objects.create_user('reader', password='pw-12345678', nickname='독자'))
        res = self.client.get(reverse('books:detail', args=[self.book.pk]))
        self.assertContains(res, f'src="{self.book.thumb.url}"')
        self.assertNotContains(res, 'nl.example')

    def test_small_transparent_png_is_not_enlarged_and_gets_white_background(self):
        self.run_cmd(data=self.image((120, 172), 'RGBA', 'PNG'))
        with Image.open(self.book.thumb.path) as image:
            self.assertEqual(image.size, (120, 172))
            self.assertGreater(min(image.getpixel((5, 5))), 250)

    def test_second_run_skips_and_force_remakes(self):
        self.run_cmd()
        self.run_cmd()
        self.download.assert_not_called()
        self.run_cmd('--force')
        self.download.assert_called_once()
        self.assertEqual(len(self.files()), 1)

    def test_changed_cover_uses_original_until_remade(self):
        self.run_cmd()
        self.book.cover_url = 'https://nl.example/b.jpg'
        self.book.save()
        self.assertEqual(self.book.cover_src, 'https://nl.example/b.jpg')
        self.run_cmd()
        self.assertEqual(self.book.cover_src, self.book.thumb.url)
        self.assertEqual(len(self.files()), 1)  # 예전 파일은 지운다

    def test_removed_cover_shows_blank_cover(self):
        self.run_cmd()
        self.book.cover_url = ''
        self.assertEqual(self.book.cover_src, '')

    def test_uploaded_cover_is_preferred(self):
        self.book.cover.save('mine.png', ContentFile(self.image((800, 1200), fmt='PNG')))
        self.run_cmd()
        self.download.assert_not_called()
        self.assertEqual(self.book.cover_src, self.book.thumb.url)

    def test_failure_keeps_original(self):
        other = Book.objects.create(title='a', author='b', publisher='c', cover_url='https://nl.example/c.jpg')
        out = self.run_cmd(error=[covers.ThumbnailError('내려받기 실패'), b'not an image'])
        self.assertIn('실패 2권', out)
        self.assertEqual(self.book.cover_src, 'https://nl.example/a.jpg')
        self.assertFalse(other.thumb)
