from django import forms
from .models import CourseMaterial
class CourseMaterialForm(forms.ModelForm):
    class Meta:
        model = CourseMaterial
        fields = [
            'course',
            'title',
            'description',
            'pdf_file',
            'video_file',
            'video_url',
        ]