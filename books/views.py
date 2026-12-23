import time

from django.conf import settings

from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from config.navigation import came_from, redirect_after_save

from . import quotes
from .forms import ReviewForm
from .models import Book, QuoteLog, Review

# 책장 정렬 방식 (FR-02). 동률이면 제목 가나다순.
SORT_ORDERS = {
    'popular': ['-gift_count', 'title'],                            # 많이 고른 순 (기본)
    'rating': [F('avg_rating').desc(nulls_last=True), 'title'],     # 리뷰 없는 책은 맨 뒤
    'new': ['-created_at', '-pk'],                                  # 최신 등록순 (같은 시각이면 나중에 넣은 책 먼저)
}


def book_list(request):
    """S13 책장 (FR-02, FR-13, interface.md 3.3)"""
    sort = request.GET.get('sort', 'popular')
    if sort not in SORT_ORDERS:
        sort = 'popular'
    q = request.GET.get('q', '').strip()

    books = Book.objects.with_stats()
    # 상위 5권은 검색어와 상관없이 전체 도서 기준이다.
    top5 = books.order_by('-gift_count', 'title')[:5]

    if q:  # 제목 또는 저자로 검색
        books = books.filter(Q(title__icontains=q) | Q(author__icontains=q))

    context = {
        'top5': top5,
        'books': books.order_by(*SORT_ORDERS[sort]),
        'sort': sort,
        'q': q,
    }
    return render(request, 'books/book_list.html', context)


@never_cache  # 리뷰를 쓴 뒤 뒤로 와도 예전 화면이 보이지 않게
def book_detail(request, pk):
    """S14 도서 상세 (FR-02, FR-12, FR-13, interface.md 3.3)"""
    book = get_object_or_404(Book.objects.with_stats(), pk=pk)
    reviews = book.reviews.select_related('user')  # Review.Meta.ordering = 최신순

    # 내 리뷰는 맨 위에 따로 보여 주고 목록에서는 뺀다 (FR-12).
    my_review = reviews.filter(user=request.user).first()
    if my_review:
        reviews = reviews.exclude(pk=my_review.pk)

    context = {
        'book': book,
        'my_review': my_review,
        'reviews': reviews,
    }
    # 리뷰를 쓰거나 고치거나(폼) 지운(이 화면) 뒤에는 책장으로 돌아간다.
    done_from = [reverse('books:review_create', args=[pk]), request.path]
    if my_review:
        done_from.append(reverse('books:review_update', args=[my_review.pk]))
    if came_from(request, *done_from):
        context['back_url'] = reverse('books:list')
    return render(request, 'books/book_detail.html', context)


def review_create(request, pk):
    """S15 리뷰 쓰기 (FR-12, interface.md 3.3)

    한 책에 리뷰는 하나라서, 이미 썼으면 수정 화면으로 보낸다.
    """
    book = get_object_or_404(Book, pk=pk)
    mine = Review.objects.filter(user=request.user, book=book).first()
    if mine:
        return redirect('books:review_update', pk=mine.pk)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.user, review.book = request.user, book
            try:
                review.save()
            except IntegrityError:
                # 두 번 눌러서 거의 동시에 들어온 경우. 먼저 저장된 리뷰를 고치게 한다.
                mine = Review.objects.get(user=request.user, book=book)
                return redirect('books:review_update', pk=mine.pk)
            messages.success(request, '리뷰를 남겼어요')
            return redirect_after_save(request, 'books:detail', book.pk)
    else:
        form = ReviewForm()
    return render(request, 'books/review_form.html', {'form': form, 'book': book})


def get_own_review_or_403(request, pk):
    """리뷰 수정·삭제는 쓴 사람만 (NFR-03)."""
    review = get_object_or_404(Review.objects.select_related('book'), pk=pk)
    if review.user != request.user:
        raise PermissionDenied('내가 쓴 리뷰만 고칠 수 있어요.')
    return review


def review_update(request, pk):
    """리뷰 수정 (FR-12). S15 화면을 같이 쓴다."""
    review = get_own_review_or_403(request, pk)
    if request.method == 'POST':
        form = ReviewForm(request.POST, instance=review)
        if form.is_valid():
            form.save()
            messages.success(request, '리뷰를 고쳤어요')
            return redirect_after_save(request, 'books:detail', review.book_id)
    else:
        form = ReviewForm(instance=review)
    return render(request, 'books/review_form.html', {'form': form, 'book': review.book, 'is_edit': True})


@require_POST
def review_delete(request, pk):
    """리뷰 삭제 (FR-12). 확인은 화면에서 JS confirm()으로 한다."""
    review = get_own_review_or_403(request, pk)
    book_id = review.book_id
    review.delete()
    messages.success(request, '리뷰를 지웠어요')
    return redirect('books:detail', pk=book_id)


def quote_error(status, code, message, remaining=None):
    body = {'error': {'code': code, 'message': message}}
    if remaining is not None:
        body['remaining'] = remaining
    return JsonResponse(body, status=status)


@login_not_required  # 로그인 화면 redirect 대신 401 JSON을 주려고 직접 확인한다.
@require_POST        # 부를 때마다 횟수가 깎이는 요청이라 POST + CSRF (NFR-09)
def quote_recommend(request, pk):
    """AI 인용 문장 추천 API (CR-001, FR-15, interface.md 3.6)

    S08에서 JS로 부른다. 어떤 오류가 나도 메시지 작성은 그대로 할 수 있다.
    """
    user = request.user
    if not user.is_authenticated:
        return quote_error(401, 'LOGIN_REQUIRED', '로그인이 필요해요')

    book = Book.objects.filter(pk=pk).first()
    if book is None:
        return quote_error(404, 'BOOK_NOT_FOUND', '책을 찾을 수 없어요')

    excerpts = list(book.excerpts.all())  # 비어 있으면 AI가 책 정보로 새 문장을 쓴다.
    if not quotes.is_configured():  # 설정이 없을 때도 횟수는 그대로 둔다.
        return quote_error(502, 'LLM_ERROR', '지금은 추천을 쓸 수 없어요',
                           quotes.remaining_quota(user))

    remaining = quotes.use_quota(user)
    if remaining is None:
        return quote_error(429, 'DAILY_LIMIT', '오늘은 추천을 다 썼어요. 내일 다시 써 주세요', 0)

    started = time.monotonic()
    status, result, source = QuoteLog.Status.OK, [], None
    try:
        result, source = quotes.recommend(book, excerpts)
    except quotes.LLMTimeout:
        status = QuoteLog.Status.TIMEOUT
    except quotes.BadResponse:
        status = QuoteLog.Status.BAD_RESPONSE
    except (quotes.LLMError, quotes.LLMNotConfigured):
        status = QuoteLog.Status.LLM_ERROR

    QuoteLog.objects.create(
        user=user, book=book, status=status, result_count=len(result),
        model=settings.QUOTE_MODEL[:50], elapsed_ms=int((time.monotonic() - started) * 1000),
    )

    if status == QuoteLog.Status.TIMEOUT:
        return quote_error(504, 'TIMEOUT', '추천이 너무 오래 걸려요. 잠시 후 다시 시도해 주세요', remaining)
    if status != QuoteLog.Status.OK:
        return quote_error(502, 'LLM_ERROR', '추천을 불러오지 못했어요. 잠시 후 다시 시도해 주세요', remaining)
    return JsonResponse({'quotes': result, 'source': source, 'remaining': remaining})
