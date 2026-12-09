from django.conf import settings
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
    cover = models.ImageField(upload_to='covers/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = BookQuerySet.as_manager()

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
