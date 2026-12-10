from django import forms

from .models import Review


class ReviewForm(forms.ModelForm):
    """S15 리뷰 쓰기·수정 (FR-12, interface.md 4. 폼)

    별점 1~5, 내용 1~500자. 범위는 모델 CheckConstraint로 한 번 더 막는다.
    """
    rating = forms.TypedChoiceField(
        label='별점', coerce=int, widget=forms.RadioSelect,
        choices=[(n, '★' * n) for n in range(1, 6)],
    )

    class Meta:
        model = Review
        fields = ('rating', 'content')
        labels = {'content': '리뷰'}
        widgets = {'content': forms.Textarea(attrs={'rows': 5, 'maxlength': 500})}
