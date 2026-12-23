from urllib.parse import urlsplit

from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse


def came_from(request, *paths):
    """바로 앞 화면이 paths 중 하나인지.

    저장하고 상세로 돌아왔을 때 쓴다. 그때 브라우저의 이전 화면은 방금 저장한 폼이라서,
    뒤로 가기가 폼으로 돌아가지 않게 갈 곳을 따로 정해 준다.
    """
    return urlsplit(request.META.get('HTTP_REFERER', '')).path in paths


def redirect_after_save(request, name, *args):
    """저장한 뒤 갈 화면으로 보낸다.

    save_form.js가 보낸 요청에는 주소만 알려 준다. 그러면 화면에서 방문 기록의 폼을 그 주소로 바꿔 끼워서,
    휴대폰의 뒤로 가기를 눌러도 저장한 폼이 다시 나오지 않는다. JS가 꺼져 있으면 평소처럼 이동한다.
    """
    url = reverse(name, args=args)
    if request.headers.get('X-Requested-With') == 'save-form':
        return JsonResponse({'url': url})
    return redirect(url)
