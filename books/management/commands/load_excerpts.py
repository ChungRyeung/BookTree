"""발췌문 불러오기 (CR-001, database.md 6장)

    python manage.py load_excerpts data/excerpts.json

파일 형식
    [{"title": "...", "author": "...", "excerpts": ["...", "..."]}, ...]

- 책은 제목 + 저자로 찾는다. 없으면 건너뛰고 경고.
- 600자가 넘는 발췌문은 저장하지 않고 경고.
- 도서당 3~5개가 아니면 저장은 하되 경고.
- 다시 불러오면 그 책의 발췌문을 파일 내용으로 바꾼다.
"""
import json

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from books.models import Book, Excerpt

MIN_PER_BOOK, MAX_PER_BOOK = 3, 5


class Command(BaseCommand):
    help = '발췌문 JSON 파일을 불러온다.'

    def add_arguments(self, parser):
        parser.add_argument('path', help='발췌문 JSON 파일 경로')

    def handle(self, *args, path, **options):
        try:
            with open(path, encoding='utf-8') as f:
                entries = json.load(f)
        except FileNotFoundError:
            raise CommandError(f'파일이 없어요: {path}')
        except json.JSONDecodeError as e:
            raise CommandError(f'JSON 형식이 잘못됐어요: {e}')

        if not isinstance(entries, list):
            raise CommandError('파일 맨 바깥은 목록([...])이어야 해요.')

        saved_books = saved_excerpts = 0
        # 중간에 오류가 나면 전부 되돌린다.
        with transaction.atomic():
            for entry in entries:
                count = self.load_book(entry)
                if count is not None:
                    saved_books += 1
                    saved_excerpts += count

        self.stdout.write(self.style.SUCCESS(f'도서 {saved_books}권, 발췌문 {saved_excerpts}개를 불러왔어요.'))

    def load_book(self, entry):
        title, author = entry.get('title', ''), entry.get('author', '')
        book = Book.objects.filter(title=title, author=author).first()
        if book is None:
            self.warn(f'"{title}" / {author}: 등록된 책이 없어서 건너뛰었어요.')
            return None

        contents = []
        for i, text in enumerate(entry.get('excerpts', []), start=1):
            text = (text or '').strip()
            if not text:
                continue
            if len(text) > Excerpt.MAX_LENGTH:
                self.warn(f'"{title}" {i}번째: {len(text)}자라서 저장하지 않았어요 (최대 {Excerpt.MAX_LENGTH}자).')
                continue
            contents.append(text)

        if not MIN_PER_BOOK <= len(contents) <= MAX_PER_BOOK:
            self.warn(f'"{title}": 발췌문이 {len(contents)}개예요 (권장 {MIN_PER_BOOK}~{MAX_PER_BOOK}개).')

        # 파일 내용으로 통째로 바꾼다. 개수가 줄어도 예전 발췌문이 남지 않게.
        book.excerpts.all().delete()
        Excerpt.objects.bulk_create(
            Excerpt(book=book, order=order, content=text) for order, text in enumerate(contents, start=1)
        )
        return len(contents)

    def warn(self, message):
        self.stdout.write(self.style.WARNING(message))
