from django import forms

from .models import Item
from .services import usable_items


class DecorateForm(forms.Form):
    """S19 꾸미기 (FR-11, interface.md 4. 폼)

    고를 수 있는 건 기본 + 내가 산 장식뿐이고, 토퍼 칸에는 토퍼만, 배경 칸에는 배경만.
    선택지 밖의 값(남의 아이템, 안 산 아이템, 다른 분류)은 폼 검증에서 걸린다.
    """
    topper = forms.ModelChoiceField(queryset=Item.objects.none(), label='토퍼', empty_label=None,
                                    widget=forms.RadioSelect)
    background = forms.ModelChoiceField(queryset=Item.objects.none(), label='배경', required=False,
                                        empty_label='배경 없음', widget=forms.RadioSelect)

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['topper'].queryset = usable_items(user, kind=Item.Kind.DECORATION, slot=Item.Slot.TOPPER)
        self.fields['background'].queryset = usable_items(user, kind=Item.Kind.DECORATION, slot=Item.Slot.BACKGROUND)
