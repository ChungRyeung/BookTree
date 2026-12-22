"""국립중앙도서관 API로 ISBN과 표지 주소 채우기

    python manage.py fetch_covers             # 표지 주소가 없는 책만 찾아서 저장
    python manage.py fetch_covers --dry-run   # 찾기만 하고 저장하지 않기
    python manage.py fetch_covers --force     # 이미 표지 주소가 있는 책도 다시 찾기

키는 .env의 NL_API_KEY에 둔다 (국립중앙도서관 ISBN 서지정보 API).

- ISBN이 있는 책은 ISBN으로 찾는다. 없으면 제목+출판사(없으면 제목만)로 찾아 제목·저자가 맞는 결과만 쓰고,
  그때 찾은 ISBN도 같이 저장한다. 맞는 결과가 없으면 추측하지 않고 건너뛴다.
- 그 판에 표지가 없으면 같은 책(제목·저자가 같은) 다른 판의 표지를 쓴다. ISBN은 등록된 판 것을 둔다.
- 어느 판에도 표지가 없으면 ISBN만 저장한다. '이미지 없음' 그림은 표지가 없는 것으로 본다.
- 표지를 새로 찾으면 화면에 쓸 작은 표지도 만든다. 실패하면 원본 주소로 보여 준다.
- 직접 올린 표지(cover)가 있는 책은 건드리지 않는다.
- 한 권이 실패해도 나머지는 계속 찾는다.
"""
import time
from dataclasses import replace

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from books import covers
from books.models import Book

PAUSE = 0.2  # 초. API에 몰아서 요청하지 않게 책 사이에 쉰다.
MAX_COVER_CHECKS = 15  # 한 번 고를 때 표지 이미지를 확인해 보는 최대 횟수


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
            cover_note = ('없음' if not hit.cover_url else
                          f'다른 판({hit.cover_from})' if hit.cover_from else '있음')
            self.stdout.write(f'  {book.title}: ISBN {isbn or "-"}, 표지 {cover_note}')
            if dry_run:
                continue
            fields = []
            if hit.cover_url != book.cover_url:
                # --force로 다시 찾았는데 표지가 없으면 예전 주소('이미지 없음' 그림일 수 있다)도 지운다.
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
            if book.cover_url and not book.has_fresh_thumb:
                try:
                    covers.make_thumb(book)
                except covers.ThumbnailError as e:
                    self.warn(f'"{book.title}": 작은 표지를 못 만들었어요. {e}')

        note = ' (dry-run: 저장 안 함)' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(f'찾음 {found}권, 건너뜀 {skipped}권{note}'))

    def find(self, book):
        """이 책에 해당하는 검색 결과(Candidate). 못 찾으면 경고하고 None."""
        try:
            if book.isbn:
                results = self.checked(covers.nl_search(self.key, isbn=book.isbn))
                # ISBN으로 찾은 결과는 같은 책이다. 표지가 있는 것을 먼저 쓴다.
                hit = next((c for c in results if c.cover_url), results[0] if results else None)
            else:
                # 출판사까지 넣어 찾으면 같은 판이 바로 나온다. 없으면 제목만으로 다시 찾는다.
                hit = self.choose(book, covers.nl_search(self.key, title=book.title, publisher=book.publisher))
                if hit is None:
                    hit = self.choose(book, covers.nl_search(self.key, title=book.title))
        except covers.CoverApiError as e:
            self.warn(f'"{book.title}" / {book.author}: {e}. 건너뛰었어요.')
            return None
        if hit is None:
            self.warn(f'"{book.title}" / {book.author}: 제목·저자가 맞는 결과가 없어요. 건너뛰었어요.')
            return None
        if not hit.cover_url:
            hit = self.borrow_cover(book, hit)
        return hit

    def borrow_cover(self, book, hit):
        """같은 책의 다른 판 중 표지가 있는 것을 찾아 표지만 빌려 온다. 실패해도 hit은 그대로 쓴다."""
        try:
            others = covers.nl_search(self.key, title=book.title)
        except covers.CoverApiError:
            return hit
        other = self.choose(book, [c for c in others if c.cover_url], drop_bad=True)
        if other is None or not other.cover_url:
            return hit
        return replace(hit, cover_url=other.cover_url, cover_from=other.publisher)

    def choose(self, book, candidates, drop_bad=False):
        """covers.pick으로 고르되, 고른 결과의 표지가 '이미지 없음' 그림이면 다시 고른다.

        drop_bad=False: 그 결과의 표지만 지우고 다시 고른다 (ISBN은 쓸 수 있다).
        drop_bad=True: 그 결과를 빼고 다시 고른다 (표지를 빌려 올 판을 고를 때).
        """
        candidates = list(candidates)
        for _ in range(MAX_COVER_CHECKS):
            hit = covers.pick(book, candidates)
            if hit is None or not hit.cover_url or covers.cover_ok(hit.cover_url):
                return hit
            if drop_bad:
                candidates = [c for c in candidates if c is not hit]
            else:
                candidates = [replace(c, cover_url='') if c is hit else c for c in candidates]
        return None if drop_bad else covers.pick(book, [replace(c, cover_url='') for c in candidates])

    def checked(self, candidates):
        """표지가 '이미지 없음' 그림인 결과는 표지가 없는 것으로 바꾼다."""
        return [c if not c.cover_url or covers.cover_ok(c.cover_url) else replace(c, cover_url='') for c in candidates]

    def warn(self, message):
        self.stdout.write(self.style.WARNING(message))
