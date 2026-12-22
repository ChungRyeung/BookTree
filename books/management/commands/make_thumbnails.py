"""화면에 쓸 작은 표지 만들기

    python manage.py make_thumbnails          # 작은 표지가 없거나 원본이 바뀐 책만
    python manage.py make_thumbnails --force  # 전부 다시 만들기

원본 표지가 3MB까지 나가서 책장이 느리다. media/covers/thumbs/에 줄인 JPEG를 둔다.
fetch_covers로 찾은 표지는 그때 바로 만들어지므로, admin에서 표지를 올리거나 주소를 바꿨을 때 돌린다.
한 권이 실패해도 나머지는 계속 만든다. 실패한 책은 원본으로 보인다.
"""
from django.core.management.base import BaseCommand

from books import covers
from books.models import Book


class Command(BaseCommand):
    help = '도서 표지를 화면용으로 작게 줄여 둔다.'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='이미 있는 작은 표지도 다시 만든다')

    def handle(self, *args, force, **options):
        made = failed = before = after = 0
        for book in Book.objects.order_by('pk'):
            if not book.cover_source or (book.has_fresh_thumb and not force):
                continue
            try:
                original, small = covers.make_thumb(book)
            except covers.ThumbnailError as e:
                failed += 1
                self.stdout.write(self.style.WARNING(f'"{book.title}": {e}'))
                continue
            made += 1
            before += original
            after += small
            self.stdout.write(f'  {book.title}: {original // 1024}KB → {small // 1024}KB')
        self.stdout.write(self.style.SUCCESS(
            f'만듦 {made}권, 실패 {failed}권 ({before // 1024}KB → {after // 1024}KB)'))
