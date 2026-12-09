from django.conf import settings
from django.db import models


class Attendance(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='attendances')
    date = models.DateField()
    streak = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'date'], name='unique_attendance_per_day'),
        ]


class PointLog(models.Model):
    class Reason(models.TextChoices):
        DAILY = 'DAILY', '출석'
        STREAK7 = 'STREAK7', '연속 출석 7일'
        XMAS = 'XMAS', '크리스마스 출석'
        PURCHASE = 'PURCHASE', '아이템 구매'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='point_logs')
    amount = models.IntegerField()
    reason = models.CharField(max_length=10, choices=Reason.choices)
    date = models.DateField()
    item = models.ForeignKey('shop.Item', on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'reason', 'date'],
                condition=~models.Q(reason='PURCHASE'),
                name='unique_reward_per_day',
            ),
        ]
