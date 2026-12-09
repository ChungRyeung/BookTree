from django.db.models import F, Q
from django.shortcuts import get_object_or_404, render

from .models import Book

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
