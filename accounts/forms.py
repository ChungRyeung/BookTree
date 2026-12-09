from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.validators import MinLengthValidator
from django.db import transaction

from shop.models import Item

from .models import User


class SignUpForm(UserCreationForm):
    """S03 회원가입 폼 (FR-01, interface.md 4. 폼 목록)

    - 아이디 고유: User.username의 unique 제약을 UserCreationForm이 검사한다.
    - 비밀번호: settings.AUTH_PASSWORD_VALIDATORS(Django 기본 검증)를 따른다.
    """

    nickname = forms.CharField(
        label='닉네임',
        max_length=12,
        validators=[MinLengthValidator(2)],  # 닉네임 2~12자, 중복 허용
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'nickname')
        labels = {'username': '아이디'}  # SRS 용어에 맞춘다

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        # 가입할 때 기본 토퍼가 적용된 상태로 시작한다 (FR-11, database.md 3.1).
        # 기본 토퍼는 fixture(items.json)로 미리 넣어 둔다 (BE-03).
        user.topper = Item.objects.filter(
            is_default=True, kind=Item.Kind.DECORATION, slot=Item.Slot.TOPPER
        ).first()
        if commit:
            user.save()
        return user
