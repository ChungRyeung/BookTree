from django.utils import timezone

from .services import check_in

SESSION_CHECKED = 'attendance_checked'  # 마지막으로 출석을 확인한 날짜
SESSION_NOTICE = 'attendance_notice'    # 내 트리(S04)에 한 번 띄울 출석 알림


class AttendanceMiddleware:
    """로그인한 요청에서 오늘 출석을 자동으로 찍는다 (FR-08, database.md 4.1).

    로그인할 때만 처리하면 로그인 상태로 다음 날 들어온 사람은 출석이 안 찍힌다.
    그래서 요청마다 보되, 세션에 확인한 날짜를 남겨서 DB는 하루 한 번만 본다.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated:
            today = timezone.localdate().isoformat()
            if request.session.get(SESSION_CHECKED) != today:
                notice = check_in(user)
                request.session[SESSION_CHECKED] = today
                if notice:
                    request.session[SESSION_NOTICE] = notice
                    # check_in은 DB에서만 포인트를 올린다. 이번 화면에도 오른 포인트가 보이게 다시 읽는다.
                    user.refresh_from_db(fields=['points'])
        return self.get_response(request)
