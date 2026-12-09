from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import BooleanField, Count, ExpressionWrapper, Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import User
from books.models import Book

from .forms import MessageForm

ORNAMENTS_PER_PAGE = 8  # 한 화면에 오너먼트 8개 (FR-04)


def get_friend_or_403(request, username):
    """다른 사람 트리에서만 할 수 있는 동작(책 뽑기, 작성)에 쓴다.

    본인 트리에는 오너먼트를 달 수 없다 (FR-04).
    """
    friend = get_object_or_404(User, username=username)
    if friend == request.user:
        raise PermissionDenied('내 트리에는 오너먼트를 달 수 없어요.')
    return friend


def user_search(request):
    """S05 친구 찾기 (FR-04, interface.md 3.2)"""
    q = request.GET.get('q', '').strip()
    results = User.objects.none()
    if q:  # 검색어가 없으면 검색창만 보여 준다.
        results = (
            User.objects.exclude(pk=request.user.pk)  # 본인 제외
            .filter(Q(nickname__icontains=q) | Q(username__icontains=q))
            .annotate(received_count=Count('received_messages'))
            .order_by('nickname', 'username')
        )
    return render(request, 'rollingpaper/user_search.html', {'q': q, 'results': results})


def tree_detail(request, username):
    """S06 친구 트리 (FR-04, interface.md 3.2)"""
    owner = get_object_or_404(User, username=username)
    if owner == request.user:
        return redirect('home')  # 내 트리는 홈(S04)에서 본다.

    ornaments = (
        owner.received_messages.select_related('ornament')
        # 내가 단 오너먼트만 눌러서 상세로 갈 수 있게 표시해 둔다 (FR-05).
        .annotate(is_mine=ExpressionWrapper(Q(sender=request.user), output_field=BooleanField()))
        .order_by('created_at')  # 오래된 메시지부터 건다.
    )
    page_obj = Paginator(ornaments, ORNAMENTS_PER_PAGE).get_page(request.GET.get('page'))

    context = {
        'tree_owner': owner,
        'page_obj': page_obj,
        'received_count': page_obj.paginator.count,
        'topper': owner.topper,
        'background': owner.background,
    }
    return render(request, 'rollingpaper/tree_detail.html', context)


def draw_book(request, username):
    """S07 랜덤 도서 뽑기 (FR-03, FR-13, interface.md 3.2)

    "다른 책 뽑기"는 이 URL을 다시 GET 하면 된다. 횟수 제한은 없다.
    """
    friend = get_friend_or_403(request, username)
    book = Book.objects.with_stats().order_by('?').first()  # 도서가 없으면 None
    return render(request, 'rollingpaper/draw_book.html', {'tree_owner': friend, 'book': book})


def message_create(request, username, book_id):
    """S08 메시지 작성 (FR-04, interface.md 3.2)

    book_id가 URL에 들어 있어서 새로 고침해도 책이 바뀌지 않는다 (FR-03).
    """
    friend = get_friend_or_403(request, username)
    book = get_object_or_404(Book, pk=book_id)

    if request.method == 'POST':
        form = MessageForm(request.POST, user=request.user)
        if form.is_valid():
            message = form.save(commit=False)
            message.sender = request.user
            message.receiver = friend
            message.book = book
            message.save()
            messages.success(request, '오너먼트를 걸었어요')
            return redirect('rollingpaper:tree', username=friend.username)
    else:
        form = MessageForm(user=request.user)

    return render(request, 'rollingpaper/message_form.html', {
        'form': form, 'tree_owner': friend, 'book': book,
    })
