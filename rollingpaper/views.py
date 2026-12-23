from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import BooleanField, Count, ExpressionWrapper, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache

from accounts.models import User
from books.models import Book
from config.navigation import came_from, redirect_after_save

from .forms import MessageForm
from .models import Message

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
    """S05 친구 찾기 (FR-04, interface.md 3.2)

    ?book=<id>가 있으면 그 책으로 보낼 친구를 고르는 화면이 된다. 책 정보(S14)에서 들어온다.
    """
    q = request.GET.get('q', '').strip()
    results = User.objects.none()
    if q:  # 검색어가 없으면 검색창만 보여 준다.
        results = (
            User.objects.exclude(pk=request.user.pk)  # 본인 제외
            .filter(Q(nickname__icontains=q) | Q(username__icontains=q))
            .annotate(received_count=Count('received_messages'))
            .order_by('nickname', 'username')
        )
    book_id = request.GET.get('book', '')
    # 없는 책이거나 숫자가 아니면 평소의 친구 찾기로 보여 준다.
    book = Book.objects.filter(pk=book_id).first() if book_id.isdecimal() else None
    return render(request, 'rollingpaper/user_search.html', {'q': q, 'results': results, 'book': book})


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
        'my_count': owner.received_messages.filter(sender=request.user).count(),
        'topper': owner.topper,
        'background': owner.background,
    }
    return render(request, 'rollingpaper/tree_detail.html', context)


def get_reply_target(request, friend):
    """?reply_to=<id>가 답장할 수 있는 메시지인지 본다 (FR-14).

    내가 받은 메시지이고 보낸 사람이 지금 쓰려는 트리의 주인이어야 한다.
    아니면 None을 돌려줘서 그냥 일반 메시지로 진행된다. 주소를 고쳐서
    남의 메시지에 답장을 연결하거나, 다른 사람 트리에 답장을 다는 걸 막는다.
    """
    reply_id = request.GET.get('reply_to') or request.POST.get('reply_to')
    if not reply_id or not str(reply_id).isdigit():
        return None
    return Message.objects.filter(pk=reply_id, receiver=request.user, sender=friend).first()


def draw_book(request, username):
    """S07 랜덤 도서 뽑기 (FR-03, FR-13, interface.md 3.2)

    "다른 책 뽑기"는 이 URL을 다시 GET 하면 된다. 횟수 제한은 없다.
    """
    friend = get_friend_or_403(request, username)
    book = Book.objects.with_stats().order_by('?').first()  # 도서가 없으면 None
    return render(request, 'rollingpaper/draw_book.html', {
        'tree_owner': friend, 'book': book, 'reply_to': get_reply_target(request, friend),
    })


def message_create(request, username, book_id):
    """S08 메시지 작성 (FR-04, interface.md 3.2)

    book_id가 URL에 들어 있어서 새로 고침해도 책이 바뀌지 않는다 (FR-03).
    """
    friend = get_friend_or_403(request, username)
    book = get_object_or_404(Book, pk=book_id)
    reply_to = get_reply_target(request, friend)

    if request.method == 'POST':
        form = MessageForm(request.POST, user=request.user)
        if form.is_valid():
            message = form.save(commit=False)
            message.sender = request.user
            message.receiver = friend
            message.book = book
            message.reply_to = reply_to
            message.save()
            messages.success(request, '오너먼트를 걸었어요')
            return redirect_after_save(request, 'rollingpaper:tree', friend.username)
    else:
        form = MessageForm(user=request.user)

    return render(request, 'rollingpaper/message_form.html', {
        'form': form, 'tree_owner': friend, 'book': book, 'reply_to': reply_to,
    })


def get_own_message_or_403(request, pk):
    """수정·삭제는 작성자만 할 수 있다 (FR-05, NFR-03)."""
    message = get_object_or_404(Message, pk=pk)
    if message.sender != request.user:
        raise PermissionDenied('내가 쓴 메시지만 고칠 수 있어요.')
    return message


@never_cache  # 수정한 뒤 뒤로 와도 고치기 전 글이 보이지 않게
def message_detail(request, pk):
    """S09 내가 쓴 메시지 / S11 받은 메시지 (FR-05, FR-06, interface.md 3.2)

    같은 URL이지만 보는 사람에 따라 화면이 달라진다.
    """
    message = get_object_or_404(
        Message.objects.select_related('sender', 'receiver', 'book', 'ornament', 'reply_to'), pk=pk
    )
    if request.user == message.sender:
        template = 'rollingpaper/message_detail_sender.html'  # S09
    elif request.user == message.receiver:
        template = 'rollingpaper/message_detail_owner.html'  # S11
    else:
        # 남의 메시지 내용은 트리 주인과 작성자만 볼 수 있다 (FR-06).
        return render(request, 'rollingpaper/message_forbidden.html', status=403)
    # 받은 메시지는 내 트리에서, 쓴 메시지는 친구 트리에서 들어온다.
    tab = 'search' if request.user == message.sender else 'tree'
    context = {'message': message, 'active_tab': tab}
    if request.user == message.receiver:
        # 이 메시지에 내가 이미 답장했는지 (S11 버튼 문구용)
        context['my_replies'] = message.replies.filter(sender=request.user)
    if came_from(request, reverse('rollingpaper:update', args=[message.pk])):
        context['back_url'] = reverse('rollingpaper:tree', args=[message.receiver.username])
    return render(request, template, context)


def message_update(request, pk):
    """S08 화면 재사용, 메시지 수정 (FR-05)

    도서는 폼에 없어서 바꿀 수 없다.
    """
    message = get_own_message_or_403(request, pk)
    if request.method == 'POST':
        form = MessageForm(request.POST, instance=message, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, '메시지를 고쳤어요')
            return redirect_after_save(request, 'rollingpaper:detail', message.pk)
    else:
        form = MessageForm(instance=message, user=request.user)

    return render(request, 'rollingpaper/message_form.html', {
        'form': form, 'tree_owner': message.receiver, 'book': message.book, 'is_edit': True,
    })


def message_delete(request, pk):
    """S10 삭제 확인 (FR-05)

    GET은 확인 화면만, 실제 삭제는 POST로만 한다.
    """
    message = get_own_message_or_403(request, pk)
    if request.method == 'POST':
        receiver = message.receiver
        message.delete()
        messages.success(request, '오너먼트를 떼었어요')
        return redirect('rollingpaper:tree', username=receiver.username)
    return render(request, 'rollingpaper/message_delete.html', {'message': message})
