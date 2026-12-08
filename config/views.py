from django.contrib.auth.decorators import login_not_required
from django.shortcuts import render


@login_not_required
def home(request):
    if request.user.is_authenticated:
        return render(request, 'rollingpaper/my_tree.html')  # S04
    return render(request, 'accounts/start.html')  # S01
