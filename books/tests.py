from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from rollingpaper.models import Message
from shop.models import Item

from .models import Book, Review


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
