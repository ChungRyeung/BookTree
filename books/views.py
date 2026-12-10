import time

from django.conf import settings

from django.contrib.auth.decorators import login_not_required
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from . import quotes
from .models import Book, QuoteLog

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
    return render(request, 'books/book_detail.html', context)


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

    excerpts = list(book.excerpts.all())
    if not excerpts:  # LLM을 안 부르니 횟수도 안 깎는다.
        return quote_error(422, 'NO_EXCERPT', '이 책은 아직 추천할 문장이 없어요',
                           quotes.remaining_quota(user))
    if not quotes.is_configured():  # 설정이 없을 때도 횟수는 그대로 둔다.
        return quote_error(502, 'LLM_ERROR', '지금은 추천을 쓸 수 없어요',
                           quotes.remaining_quota(user))

    remaining = quotes.use_quota(user)
    if remaining is None:
        return quote_error(429, 'DAILY_LIMIT', '오늘은 추천을 다 썼어요. 내일 다시 써 주세요', 0)

    started = time.monotonic()
    status, result = QuoteLog.Status.OK, []
    try:
        result = quotes.recommend(book, excerpts)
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
    return JsonResponse({'quotes': result, 'remaining': remaining})
