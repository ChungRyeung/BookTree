from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Avg, Count


class BookQuerySet(models.QuerySet):
    def with_stats(self):
        """평균 별점, 리뷰 수, 선물된 횟수를 붙인다 (database.md 5. 주요 조회)

        값을 컬럼으로 저장하지 않고 조회할 때마다 계산한다.
        gift_count는 남아 있는 메시지만 세므로 삭제된 메시지는 빠진다 (FR-13).
        """
        return self.annotate(
            avg_rating=Avg('reviews__rating'),
            review_count=Count('reviews', distinct=True),
            gift_count=Count('messages', distinct=True),
        )


class Book(models.Model):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=100)
    publisher = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    # ISBN-13. 모르면 비워 두고, fetch_covers 명령이 제목·저자로 찾아 채운다.
    isbn = models.CharField(
        max_length=13, blank=True, default='',
        validators=[RegexValidator(r'^\d{13}$', 'ISBN은 숫자 13자리로 적어 주세요.')],
    )
    cover = models.ImageField(upload_to='covers/', blank=True, null=True)  # 직접 올린 표지 (우선)
    # 국립중앙도서관 API가 주는 표지 주소. 이미지는 내려받지 않고 주소만 둔다.
    cover_url = models.URLField(max_length=500, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = BookQuerySet.as_manager()

    class Meta:
        constraints = [
            # 빈 값은 여러 권이 가질 수 있고, 채워진 ISBN만 겹치지 않게 한다.
            models.UniqueConstraint(fields=['isbn'], condition=~models.Q(isbn=''), name='unique_book_isbn'),
        ]

    def __str__(self):
        return self.title


class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name='reviews')
    rating = models.PositiveSmallIntegerField()
    content = models.TextField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['user', 'book'], name='unique_review_per_book'),
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name='review_rating_1_5'),
        ]


class Excerpt(models.Model):
    """도서 발췌문 (CR-001, database.md 3.2)

    AI 인용 추천에서 LLM에 넘기는 원문이다. 실제 내용은 저작권 때문에
    저장소에 올리지 않고 load_excerpts 명령으로 로컬에서 불러온다.
    """
    MAX_LENGTH = 600

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='excerpts')
    order = models.PositiveSmallIntegerField()  # 책 안에서 순서 (1부터)
    content = models.CharField(max_length=MAX_LENGTH)

    class Meta:
        ordering = ['book', 'order']
        constraints = [
            # 같은 파일을 다시 불러오면 order 기준으로 덮어쓴다.
            models.UniqueConstraint(fields=['book', 'order'], name='unique_excerpt_order'),
        ]

    def __str__(self):
        return f'{self.book.title} #{self.order}'


class QuoteUsage(models.Model):
    """AI 인용 추천 하루 사용 횟수 (CR-001, database.md 3.2, 4.4)

    QuoteLog 행 수로 세면 동시에 온 요청이 같이 통과할 수 있어서
    횟수만 따로 들고 조건부 UPDATE로 올린다.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='quote_usages')
    date = models.DateField()  # 한국 시간 기준
    count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'date'], name='unique_quote_usage_per_day'),
            models.CheckConstraint(condition=models.Q(count__lte=20), name='quote_usage_max_20'),
        ]


class QuoteLog(models.Model):
    """AI 인용 추천 기록 (CR-001, database.md 3.2)

    추천 문장 내용은 저장하지 않는다. 발췌문 원문이 기록에 쌓이지 않게.
    """
    class Status(models.TextChoices):
        OK = 'OK', '성공'
        TIMEOUT = 'TIMEOUT', '시간 초과'
        LLM_ERROR = 'LLM_ERROR', 'LLM 호출 실패'
        BAD_RESPONSE = 'BAD_RESPONSE', '응답 형식 오류'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='quote_logs')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='quote_logs')
    status = models.CharField(max_length=12, choices=Status.choices)
    result_count = models.PositiveSmallIntegerField(default=0)
    model = models.CharField(max_length=50)
    elapsed_ms = models.PositiveIntegerField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
