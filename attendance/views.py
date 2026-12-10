import calendar
from datetime import date

from django.shortcuts import render
from django.utils import timezone

from .services import RULES, STREAK_DAYS, current_streak


def parse_ym(value, today):
    """?ym=YYYY-MM. 형식이 틀리면 이번 달."""
    try:
        year, month = (int(v) for v in value.split('-'))
        return date(year, month, 1)
    except (AttributeError, ValueError):
        return today.replace(day=1)


def attendance_calendar(request):
    """S16 출석 체크 (FR-08, FR-09, interface.md 3.4)

    보여 주기만 한다. 출석 기록은 AttendanceMiddleware가 한다.
    """
    today = timezone.localdate()
    first = parse_ym(request.GET.get('ym'), today)
    attended = set(
        request.user.attendances.filter(date__year=first.year, date__month=first.month)
        .values_list('date', flat=True)
    )

    # 일요일부터 시작하는 달력. 앞뒤 달 날짜는 in_month=False.
    weeks = [
        [
            {
                'date': d,
                'in_month': d.month == first.month,
                'attended': d in attended,
                'is_today': d == today,
                'is_xmas': (d.month, d.day) == (12, 25),
            }
            for d in week
        ]
        for week in calendar.Calendar(firstweekday=calendar.SUNDAY).monthdatescalendar(first.year, first.month)
    ]

    prev_month = (first.replace(day=1) - date.resolution).replace(day=1)
    next_month = (first.replace(day=28) + date.resolution * 4).replace(day=1)
    streak = current_streak(request.user)
    context = {
        'year': first.year,
        'month': first.month,
        'weeks': weeks,
        'prev_ym': prev_month.strftime('%Y-%m'),
        'next_ym': next_month.strftime('%Y-%m'),
        'streak': streak,
        'days_to_bonus': STREAK_DAYS - streak % STREAK_DAYS,
        'rules': RULES,
    }
    return render(request, 'attendance/calendar.html', context)
