from django.conf import settings
from django.db import models
from django.db.models import Q


class Item(models.Model):
    class Kind(models.TextChoices):
        ORNAMENT = 'ORNAMENT', '오너먼트'
        DECORATION = 'DECORATION', '트리 장식'

    class Slot(models.TextChoices):
        TOPPER = 'TOPPER', '토퍼'
        BACKGROUND = 'BACKGROUND', '배경'

    name = models.CharField(max_length=50)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    slot = models.CharField(max_length=12, choices=Slot.choices, null=True, blank=True)
    price = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to='items/', blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(is_default=True) | Q(price__gte=20, price__lte=60),
                name='item_price_20_60',
            ),
            models.CheckConstraint(
                condition=Q(kind='ORNAMENT', slot__isnull=True) | Q(kind='DECORATION', slot__isnull=False),
                name='item_slot_matches_kind',
            ),
        ]

    def __str__(self):
        return self.name


class UserItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='owned_items')
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'item'], name='unique_user_item'),
        ]
