from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import User

from .models import Attendance, PointLog

# 지급 규칙 (FR-08, FR-09). 출석 캘린더 화면에도 이 표를 그대로 보여 준다.
DAILY_POINTS = 3
STREAK_DAYS, STREAK_POINTS = 7, 10
XMAS_POINTS = 25
RULES = [
    {'label': '매일 출석', 'points': DAILY_POINTS},
    {'label': f'{STREAK_DAYS}일 연속 출석', 'points': STREAK_POINTS},
    {'label': '크리스마스(12월 25일) 출석', 'points': XMAS_POINTS},
]


def current_streak(user):
    """현재 연속 출석 일수 (database.md 3.5 Attendance)

    오늘 또는 어제 출석 기록의 streak를 쓰고, 둘 다 없으면 0이다.
    """
    today = timezone.localdate()  # TIME_ZONE = Asia/Seoul
    latest = (
        user.attendances.filter(date__gte=today - timedelta(days=1))
        .order_by('-date')
        .first()
    )
    return latest.streak if latest else 0


def check_in(user, today=None):
    """오늘 출석을 기록하고 포인트를 준다 (database.md 4.1).

    처음 출석이면 {'points', 'streak', 'rewards'}를, 이미 했으면 None을 돌려준다.
    출석, 포인트 내역, 포인트 합계를 한 트랜잭션으로 묶어서 중간에 실패하면 다 되돌린다.
    """
    today = today or timezone.localdate()
    yesterday = Attendance.objects.filter(user=user, date=today - timedelta(days=1)).first()
    streak = yesterday.streak + 1 if yesterday else 1

    rewards = [(PointLog.Reason.DAILY, DAILY_POINTS)]
    if streak % STREAK_DAYS == 0:
        rewards.append((PointLog.Reason.STREAK7, STREAK_POINTS))
    if (today.month, today.day) == (12, 25):
        rewards.append((PointLog.Reason.XMAS, XMAS_POINTS))
    total = sum(points for _, points in rewards)

    try:
        with transaction.atomic():
            # 같은 날 두 번째면 UniqueConstraint(user, date)에 걸려서 여기서 끝난다.
            Attendance.objects.create(user=user, date=today, streak=streak)
            PointLog.objects.bulk_create(
                PointLog(user=user, amount=points, reason=reason, date=today) for reason, points in rewards
            )
            # 읽어서 더하지 않고 DB에서 바로 더한다. 다른 요청과 겹쳐도 안 꼬인다.
            User.objects.filter(pk=user.pk).update(points=F('points') + total)
    except IntegrityError:
        return None

    return {
        'points': total,
        'streak': streak,
        'rewards': [PointLog.Reason(reason).label for reason, _ in rewards],
    }
