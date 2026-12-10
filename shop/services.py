"""아이템 구매 (FR-10, NFR-04, database.md 4.2)"""
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from accounts.models import User
from attendance.models import PointLog

from .models import Item, UserItem


class PurchaseError(Exception):
    message = '구매하지 못했어요'


class AlreadyOwned(PurchaseError):
    message = '이미 가지고 있는 아이템이에요'


class NotEnoughPoints(PurchaseError):
    message = '포인트가 모자라요'


def usable_items(user, **filters):
    """쓸 수 있는 아이템 = 기본 아이템 + 내가 산 아이템"""
    return (
        Item.objects.filter(**filters)
        .filter(Q(is_default=True) | Q(useritem__user=user))
        .distinct()
        .order_by('pk')
    )


def purchase(user, item):
    """포인트 차감, 보유 아이템, 포인트 내역을 한 트랜잭션으로 (database.md 4.2).

    "포인트가 가격 이상일 때만 깎기"를 UPDATE 한 번으로 해서
    두 번 눌러도 잔액보다 많이 쓸 수 없다.
    """
    if UserItem.objects.filter(user=user, item=item).exists():
        raise AlreadyOwned
    try:
        with transaction.atomic():
            updated = (
                User.objects.filter(pk=user.pk, points__gte=item.price)
                .update(points=F('points') - item.price)
            )
            if not updated:
                raise NotEnoughPoints
            # 동시에 같은 아이템을 사면 여기서 UniqueConstraint에 걸리고 위 차감까지 되돌아간다.
            UserItem.objects.create(user=user, item=item)
            PointLog.objects.create(
                user=user, amount=-item.price, reason=PointLog.Reason.PURCHASE,
                date=timezone.localdate(), item=item,
            )
    except IntegrityError:
        raise AlreadyOwned
