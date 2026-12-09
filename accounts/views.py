from django.contrib.auth import login
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect, render

from attendance.services import current_streak

from .forms import SignUpForm


@login_not_required
def signup(request):
    """S03 회원가입 (FR-01, interface.md 3.1)"""
    # 이미 로그인한 사용자는 S01~S03 대신 홈으로 보낸다.
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # 가입 후 자동 로그인
            return redirect('home')  # → 내 트리(S04)
    else:
        form = SignUpForm()
    # 실패하면 같은 화면을 폼 오류와 함께 다시 보여 준다.
    return render(request, 'accounts/signup.html', {'form': form})


def mypage(request):
    """S12 마이페이지 (FR-06, interface.md 3.1)

    로그인 필수는 LoginRequiredMiddleware가 처리하므로 데코레이터가 없다.
    """
    user = request.user
    tab = request.GET.get('tab', 'received')
    if tab not in ('received', 'sent'):
        tab = 'received'

    received = user.received_messages.select_related('sender', 'book', 'ornament')
    sent = user.sent_messages.select_related('receiver', 'book', 'ornament')
    message_list = (received if tab == 'received' else sent).order_by('-created_at')  # 최신순

    context = {
        'profile': user,
        'received_count': received.count(),
        'sent_count': sent.count(),
        'streak': current_streak(user),
        'tab': tab,
        'message_list': message_list,
    }
    return render(request, 'accounts/mypage.html', context)
