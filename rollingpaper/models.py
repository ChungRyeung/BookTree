from django.conf import settings
from django.db import models


class Message(models.Model):
    class Kind(models.TextChoices):
        QUOTE = 'QUOTE', '문장 인용'
        RECOMMEND = 'RECOMMEND', '책 추천'

    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_messages')
    book = models.ForeignKey('books.Book', on_delete=models.PROTECT, related_name='messages')
    kind = models.CharField(max_length=10, choices=Kind.choices)
    quote = models.CharField(max_length=150, blank=True)
    content = models.TextField(max_length=300)
    ornament = models.ForeignKey('shop.Item', on_delete=models.PROTECT, related_name='+')
    reply_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        constraints = [
            models.CheckConstraint(condition=~models.Q(sender=models.F('receiver')), name='message_not_to_self'),
        ]
