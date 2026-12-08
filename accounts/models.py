from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    nickname = models.CharField(max_length=12)
    points = models.PositiveIntegerField(default=0)
    topper = models.ForeignKey(
        'shop.Item', on_delete=models.PROTECT, null=True, blank=True, related_name='+'
    )
    background = models.ForeignKey(
        'shop.Item', on_delete=models.SET_NULL, null=True, blank=True, related_name='+'
    )

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(points__gte=0), name='user_points_gte_0'),
        ]

    def __str__(self):
        return f'{self.nickname}({self.username})'
