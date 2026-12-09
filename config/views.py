from django.contrib.auth.decorators import login_not_required
from django.core.paginator import Paginator
from django.shortcuts import render

from rollingpaper.views import ORNAMENTS_PER_PAGE


@login_not_required
def home(request):
    """S01 시작 / S04 내 트리 (interface.md 3.1)"""
    if not request.user.is_authenticated:
        return render(request, 'accounts/start.html')  # S01

    me = request.user
    # 친구 트리와 똑같이 오래된 순, 한 화면 8개 (FR-04).
    ornaments = me.received_messages.select_related('ornament').order_by('created_at')
    page_obj = Paginator(ornaments, ORNAMENTS_PER_PAGE).get_page(request.GET.get('page'))
    context = {
        'tree_owner': me,
        'page_obj': page_obj,
        'received_count': page_obj.paginator.count,
        'topper': me.topper,
        'background': me.background,
    }
    return render(request, 'rollingpaper/my_tree.html', context)  # S04
