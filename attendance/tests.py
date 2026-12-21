from datetime import date, timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User

from .models import Attendance, PointLog
from .services import check_in, current_streak

PASSWORD = 'pw-booktree-1'


class CheckInTests(TestCase):
    """출석 기록과 포인트 지급 (FR-08, FR-09, NFR-04, database.md 4.1)"""

    def setUp(self):
        self.user = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')

    def points(self):
        self.user.refresh_from_db()
        return self.user.points

    def test_first_check_in(self):
        notice = check_in(self.user, date(2026, 12, 1))
        self.assertEqual((notice['points'], notice['streak']), (3, 1))
        self.assertEqual(self.points(), 3)
        self.assertEqual(PointLog.objects.get().reason, 'DAILY')

    def test_same_day_only_once(self):
        check_in(self.user, date(2026, 12, 1))
        self.assertIsNone(check_in(self.user, date(2026, 12, 1)))
        self.assertEqual(self.points(), 3)
        self.assertEqual(Attendance.objects.count(), 1)

    def test_streak_and_seventh_day_bonus(self):
        start = date(2026, 12, 1)
        for i in range(7):
            notice = check_in(self.user, start + timedelta(days=i))
        self.assertEqual(notice['streak'], 7)
        self.assertEqual(notice['points'], 13)  # 3 + 10
        self.assertEqual(self.points(), 7 * 3 + 10)
        self.assertEqual(check_in(self.user, start + timedelta(days=7))['points'], 3)  # 8일째는 보너스 없음

    def test_fourteenth_day_bonus_again(self):
        start = date(2026, 11, 1)
        for i in range(14):
            notice = check_in(self.user, start + timedelta(days=i))
        self.assertEqual((notice['streak'], notice['points']), (14, 13))

    def test_gap_resets_streak(self):
        check_in(self.user, date(2026, 12, 1))
        check_in(self.user, date(2026, 12, 2))
        notice = check_in(self.user, date(2026, 12, 4))
        self.assertEqual(notice['streak'], 1)

    def test_christmas_bonus(self):
        notice = check_in(self.user, date(2026, 12, 25))
        self.assertEqual(notice['points'], 28)
        self.assertIn('크리스마스 출석', notice['rewards'])

    def test_christmas_on_seventh_day(self):
        for i in range(7):
            notice = check_in(self.user, date(2026, 12, 19) + timedelta(days=i))
        self.assertEqual(notice['points'], 3 + 10 + 25)

    def test_current_streak(self):
        today = timezone.localdate()
        self.assertEqual(current_streak(self.user), 0)
        check_in(self.user, today - timedelta(days=2))
        check_in(self.user, today - timedelta(days=1))
        self.assertEqual(current_streak(self.user), 2)  # 오늘 아직 안 와도 어제까지는 이어진다
        check_in(self.user, today)
        self.assertEqual(current_streak(self.user), 3)


class AttendanceMiddlewareTests(TestCase):
    """로그인 요청마다 자동 출석 (FR-08)"""

    def setUp(self):
        self.user = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')

    def test_logged_in_request_checks_in_once(self):
        self.client.force_login(self.user)
        self.client.get(reverse('books:list'))
        self.client.get(reverse('books:list'))
        self.assertEqual(Attendance.objects.filter(user=self.user).count(), 1)
        self.user.refresh_from_db()
        self.assertEqual(self.user.points, 3)

    def test_session_skips_db_after_first_check(self):
        self.client.force_login(self.user)
        self.client.get(reverse('books:list'))
        with patch('attendance.middleware.check_in') as mock:
            self.client.get(reverse('books:list'))
        mock.assert_not_called()

    def test_next_day_in_same_session(self):
        """로그인을 유지한 채 다음 날 들어와도 출석이 찍힌다."""
        self.client.force_login(self.user)
        today = timezone.localdate()
        with patch('django.utils.timezone.localdate', return_value=today):
            self.client.get(reverse('books:list'))
        with patch('django.utils.timezone.localdate', return_value=today + timedelta(days=1)):
            self.client.get(reverse('books:list'))
        self.assertEqual(Attendance.objects.filter(user=self.user).count(), 2)

    def test_guest_not_checked_in(self):
        self.client.get(reverse('home'))
        self.assertFalse(Attendance.objects.exists())

    def test_notice_shown_once_on_my_tree(self):
        self.client.force_login(self.user)
        self.client.get(reverse('books:list'))  # 다른 화면에 먼저 가도
        res = self.client.get(reverse('home'))   # 내 트리에서 한 번 뜬다
        self.assertEqual(res.context['attendance_notice']['points'], 3)
        self.assertContains(res, '오늘 출석했어요')
        res = self.client.get(reverse('home'))
        self.assertIsNone(res.context['attendance_notice'])

    def test_first_page_shows_points_after_check_in(self):
        """출석한 그 화면에서도 오른 포인트가 보인다."""
        self.client.force_login(self.user)
        res = self.client.get(reverse('home'))
        self.assertEqual(res.context['user'].points, 3)
        self.assertContains(res, '<a class="points" href="/shop/">3P</a>', html=True)


class AttendanceCalendarTests(TestCase):
    """S16 출석 체크 (FR-08, FR-09, interface.md 3.4)"""

    def setUp(self):
        self.user = User.objects.create_user('elf', password=PASSWORD, nickname='엘프')
        self.client.force_login(self.user)
        self.url = reverse('attendance:calendar')

    def days(self, res):
        return {d['date']: d for week in res.context['weeks'] for d in week}

    def test_this_month_with_today_checked(self):
        res = self.client.get(self.url)
        today = timezone.localdate()
        self.assertEqual((res.context['year'], res.context['month']), (today.year, today.month))
        day = self.days(res)[today]
        self.assertTrue(day['attended'] and day['is_today'])
        self.assertEqual(res.context['streak'], 1)
        self.assertEqual(res.context['days_to_bonus'], 6)
        self.assertEqual(len(res.context['rules']), 3)

    def test_other_month(self):
        Attendance.objects.create(user=self.user, date=date(2026, 12, 25), streak=1)
        res = self.client.get(self.url, {'ym': '2026-12'})
        days = self.days(res)
        self.assertTrue(days[date(2026, 12, 25)]['attended'])
        self.assertTrue(days[date(2026, 12, 25)]['is_xmas'])
        self.assertEqual(res.context['weeks'][0][0]['date'].weekday(), 6)  # 일요일 시작
        self.assertEqual((res.context['prev_ym'], res.context['next_ym']), ('2026-11', '2027-01'))

    def test_bad_ym_falls_back(self):
        res = self.client.get(self.url, {'ym': 'abc'})
        self.assertEqual(res.context['month'], timezone.localdate().month)

    def test_only_my_attendance(self):
        other = User.objects.create_user('santa', password=PASSWORD, nickname='산타')
        Attendance.objects.create(user=other, date=date(2026, 12, 3), streak=1)
        res = self.client.get(self.url, {'ym': '2026-12'})
        self.assertFalse(self.days(res)[date(2026, 12, 3)]['attended'])

    def test_tab_is_my(self):
        self.assertEqual(self.client.get(self.url).context['active_tab'], 'my')
