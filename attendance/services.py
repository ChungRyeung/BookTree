from datetime import timedelta

from django.utils import timezone


def current_streak(user):
    """현재 연속 출석 일수 (database.md 3.5 Attendance)

    오늘 또는 어제 출석 기록의 streak를 쓰고, 둘 다 없으면 0이다.
    출석 기록 자체는 BE-10(출석 미들웨어)에서 만든다.
    """
    today = timezone.localdate()  # TIME_ZONE = Asia/Seoul
    latest = (
        user.attendances.filter(date__gte=today - timedelta(days=1))
        .order_by('-date')
        .first()
    )
    return latest.streak if latest else 0
