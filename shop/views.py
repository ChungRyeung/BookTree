from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import DecorateForm
from .models import Item, UserItem
from .services import PurchaseError, purchase

CATEGORIES = {
    'all': {},
    'ornament': {'kind': Item.Kind.ORNAMENT},
    'decoration': {'kind': Item.Kind.DECORATION},
}


def item_status(item, user, owned_ids):
    """판매 중 / 보유 / 적용 중 (interface.md 3.5)"""
    if item.pk in (user.topper_id, user.background_id):
        return 'APPLIED'
    if item.pk in owned_ids:
        return 'OWNED'
    return 'ON_SALE'


def item_list(request):
    """S17 상점 (FR-10, interface.md 3.5). 기본 아이템은 팔지 않으니 뺀다."""
    category = request.GET.get('category', 'all')
    if category not in CATEGORIES:
        category = 'all'
    items = list(Item.objects.filter(is_default=False, **CATEGORIES[category]).order_by('kind', 'price', 'pk'))
    owned_ids = set(UserItem.objects.filter(user=request.user).values_list('item_id', flat=True))
    for item in items:
        item.status = item_status(item, request.user, owned_ids)

    return render(request, 'shop/item_list.html', {
        'items': items, 'category': category, 'points': request.user.points,
    })


def item_buy(request, item_id):
    """S18 구매 확인 (FR-10, database.md 4.2)

    GET은 확인 화면, POST일 때만 산다. 실패하면 같은 화면에 이유를 보여 준다.
    """
    item = get_object_or_404(Item, pk=item_id, is_default=False)
    error = None
    if request.method == 'POST':
        try:
            purchase(request.user, item)
        except PurchaseError as e:
            error = e.message
            request.user.refresh_from_db(fields=['points'])  # 화면에 지금 포인트를 보여 주려고
        else:
            messages.success(request, f'{item.name}을(를) 샀어요')
            return redirect('shop:list')

    points = request.user.points
    return render(request, 'shop/item_buy.html', {
        'item': item,
        'points': points,
        'after_points': points - item.price,
        'shortage': max(item.price - points, 0),
        'owned': UserItem.objects.filter(user=request.user, item=item).exists(),
        'error': error,
    })


def decorate(request):
    """S19 꾸미기 (FR-11, interface.md 3.5)

    미리보기는 화면에서 JS로 하고, 저장 버튼을 눌렀을 때만 POST로 바꾼다.
    토퍼·배경이 User에 칸 하나씩이라 같은 분류는 하나만 적용된다.
    """
    user = request.user
    if request.method == 'POST':
        form = DecorateForm(request.POST, user=user)
        if form.is_valid():
            user.topper = form.cleaned_data['topper']
            user.background = form.cleaned_data['background']
            user.save(update_fields=['topper', 'background'])
            messages.success(request, '트리를 꾸몄어요')
            return redirect('home')
    else:
        form = DecorateForm(user=user, initial={'topper': user.topper_id, 'background': user.background_id})

    return render(request, 'shop/decorate.html', {
        'form': form,
        'toppers': form.fields['topper'].queryset,
        'backgrounds': form.fields['background'].queryset,
        'topper': user.topper,
        'background': user.background,
        'tree_owner': user,
    })
