from django import forms
from django.db.models import Q

from shop.models import Item

from .models import Message


class MessageForm(forms.ModelForm):
    """S08 메시지 작성·수정 폼 (FR-04, FR-05, FR-11, interface.md 4. 폼 목록)

    - 인용 최대 150자, 메시지 1~300자: 모델 필드의 max_length가 폼 검증으로 이어진다.
    - 도서는 URL로 고정되므로 폼에 넣지 않는다 (수정할 때도 못 바꾼다).
    """

    class Meta:
        model = Message
        fields = ('kind', 'quote', 'content', 'ornament')
        labels = {'kind': '메시지 형식', 'quote': '인용 문장', 'content': '메시지', 'ornament': '오너먼트'}
        widgets = {
            'kind': forms.RadioSelect,
            'ornament': forms.RadioSelect,
            'content': forms.Textarea(attrs={'rows': 5}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # 고를 수 있는 오너먼트 = 기본 5종 + 내가 산 오너먼트 (database.md 5. 주요 조회)
        self.fields['ornament'].queryset = (
            Item.objects.filter(kind=Item.Kind.ORNAMENT)
            .filter(Q(is_default=True) | Q(useritem__user=user))
            .distinct()
            .order_by('pk')
        )
        self.fields['ornament'].empty_label = None

    def clean(self):
        cleaned = super().clean()
        # 책 추천이면 인용 문장은 쓰지 않는다 (FR-04).
        if cleaned.get('kind') == Message.Kind.RECOMMEND:
            cleaned['quote'] = ''
        return cleaned
