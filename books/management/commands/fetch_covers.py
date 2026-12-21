"""국립중앙도서관 API로 ISBN과 표지 주소 채우기

    python manage.py fetch_covers             # 표지 주소가 없는 책만 찾아서 저장
    python manage.py fetch_covers --dry-run   # 찾기만 하고 저장하지 않기
    python manage.py fetch_covers --force     # 이미 표지 주소가 있는 책도 다시 찾기

키는 .env의 NL_API_KEY에 둔다 (국립중앙도서관 ISBN 서지정보 API).

- ISBN이 있는 책은 ISBN으로 찾는다. 없으면 제목으로 찾아 제목·저자가 맞는 결과만 쓰고,
  그때 찾은 ISBN도 같이 저장한다. 맞는 결과가 없으면 추측하지 않고 건너뛴다.
- 표지가 없는 결과라도 ISBN은 저장해 둔다.
- 직접 올린 표지(cover)가 있는 책은 건드리지 않는다.
- 한 권이 실패해도 나머지는 계속 찾는다.
"""
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from books import covers
from books.models import Book

PAUSE = 0.2  # 초. API에 몰아서 요청하지 않게 책 사이에 쉰다.


class Command(BaseCommand):
    help = '국립중앙도서관 API로 도서의 ISBN과 표지 주소를 채운다.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='저장하지 않고 결과만 보여 준다')
        parser.add_argument('--force', action='store_true', help='이미 표지 주소가 있는 책도 다시 찾는다')

    def handle(self, *args, dry_run, force, **options):
        self.key = getattr(settings, 'NL_API_KEY', '')
        if not self.key:
            raise CommandError('.env에 NL_API_KEY를 넣어 주세요.')

        books = Book.objects.order_by('pk')
        if not force:
            books = books.filter(cover_url='')
        books = books.exclude(cover__isnull=False, cover__gt='')  # 직접 올린 표지는 그대로 둔다

        found = skipped = 0
        for i, book in enumerate(books):
            if i:
                time.sleep(PAUSE)
            hit = self.find(book)
            if hit is None:
                skipped += 1
                continue
            found += 1
            isbn = book.isbn or hit.isbn
            self.stdout.write(f'  {book.title}: ISBN {isbn or "-"}, 표지 {"있음" if hit.cover_url else "없음"}')
            if dry_run:
                continue
            fields = []
            if hit.cover_url:
                book.cover_url = hit.cover_url
                fields.append('cover_url')
            if isbn and not book.isbn:
                if Book.objects.filter(isbn=isbn).exclude(pk=book.pk).exists():
                    self.warn(f'"{book.title}": ISBN {isbn}을 이미 다른 책이 쓰고 있어서 ISBN은 저장하지 않았어요.')
                else:
                    book.isbn = isbn
                    fields.append('isbn')
            if fields:
                book.save(update_fields=fields)

        note = ' (dry-run: 저장 안 함)' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(f'찾음 {found}권, 건너뜀 {skipped}권{note}'))

    def find(self, book):
        """이 책에 해당하는 검색 결과(Candidate). 못 찾으면 경고하고 None."""
        try:
            if book.isbn:
                results = covers.nl_search(self.key, isbn=book.isbn)
                # ISBN으로 찾은 결과는 같은 책이다. 표지가 있는 것을 먼저 쓴다.
                hit = next((c for c in results if c.cover_url), results[0] if results else None)
            else:
                hit = covers.pick(book, covers.nl_search(self.key, title=book.title))
        except covers.CoverApiError as e:
            self.warn(f'"{book.title}" / {book.author}: {e}. 건너뛰었어요.')
            return None
        if hit is None:
            self.warn(f'"{book.title}" / {book.author}: 제목·저자가 맞는 결과가 없어요. 건너뛰었어요.')
        return hit

    def warn(self, message):
        self.stdout.write(self.style.WARNING(message))
