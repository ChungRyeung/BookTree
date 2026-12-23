from urllib.parse import urlsplit


def came_from(request, *paths):
    """바로 앞 화면이 paths 중 하나인지.

    저장하고 상세로 돌아왔을 때 쓴다. 그때 브라우저의 이전 화면은 방금 저장한 폼이라서,
    뒤로 가기가 폼으로 돌아가지 않게 갈 곳을 따로 정해 준다.
    """
    return urlsplit(request.META.get('HTTP_REFERER', '')).path in paths
