"""모든 템플릿에 넘기는 값 (interface.md 2.3)"""

# 하단 탭: 내 트리(tree) · 친구 찾기(search) · 책장(books) · 상점(shop) · 마이(my)
# URL 이름으로 어느 탭에 속하는지 정한다. 앱 단위로 먼저 보고, 예외만 따로 적었다.
TAB_BY_NAMESPACE = {
    'rollingpaper': 'search',  # 친구 찾기 → 친구 트리 → 책 뽑기 → 메시지 쓰기
    'books': 'books',
    'shop': 'shop',
    'attendance': 'my',        # 출석 체크는 마이페이지에서 들어간다
}
TAB_BY_VIEW = {
    'home': 'tree',
    'accounts:mypage': 'my',
    'shop:decorate': 'tree',   # 꾸미기는 내 트리에서 들어간다
}


def active_tab(request):
    """하단 탭의 현재 위치.

    뷰마다 넘기면 빠뜨리기 쉬워서 여기서 한 번에 정한다.
    메시지 상세처럼 보는 사람에 따라 달라지는 화면은 뷰에서 active_tab을 넘기면
    그 값이 우선한다(뷰의 context가 context processor 값을 덮어쓴다).
    """
    match = getattr(request, 'resolver_match', None)
    if match is None:  # 404 화면 등
        return {'active_tab': None}
    tab = TAB_BY_VIEW.get(match.view_name) or TAB_BY_NAMESPACE.get(match.namespace)
    return {'active_tab': tab}


def attendance_notice(request):
    """오늘 처음 출석했을 때 내 트리(S04) 위에 한 번 띄울 알림 (FR-08, interface.md 2.3)

    AttendanceMiddleware가 세션에 넣어 둔 걸 내 트리를 그릴 때 꺼내고 지운다.
    다른 화면에서는 건드리지 않아서, 로그인 직후 다른 화면에 먼저 가도 알림이 남아 있다.
    """
    match = getattr(request, 'resolver_match', None)
    if match is None or match.view_name != 'home' or not hasattr(request, 'session'):
        return {}
    return {'attendance_notice': request.session.pop('attendance_notice', None)}
