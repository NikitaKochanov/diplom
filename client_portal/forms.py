from django import forms
from django.contrib.auth.forms import UserCreationForm, PasswordChangeForm
from django.contrib.auth.models import User
from .models import ConsultationRequest, ClientMessage, ClientProfile, ClientNote, FavoriteDocument
from hello.models import Client, Document


class ConsultationForm(forms.ModelForm):
    """Форма для заявки на консультацию"""
    class Meta:
        model = ConsultationRequest
        fields = ['full_name', 'phone', 'email', 'case_type', 'description', 'preferred_time']
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Иванов Иван Иванович'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+7 (999) 999-99-99'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'ivanov@mail.ru'}),
            'case_type': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Опишите вашу ситуацию...'}),
            'preferred_time': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Например: после 18:00'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['case_type'].widget.choices = [
            ('', 'Выберите тип дела'),
            ('civil', 'Гражданское дело'),
            ('criminal', 'Уголовное дело'),
            ('family', 'Семейное дело'),
            ('inheritance', 'Наследственное дело'),
            ('bankruptcy', 'Банкротство'),
            ('real_estate', 'Недвижимость'),
            ('other', 'Другое'),
        ]


class ClientRegistrationForm(UserCreationForm):
    """Форма регистрации клиента"""
    first_name = forms.CharField(
        label="Имя", max_length=30, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Имя'})
    )
    last_name = forms.CharField(
        label="Фамилия", max_length=30, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Фамилия'})
    )
    email = forms.EmailField(
        label="Email", required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'email@example.com'})
    )
    phone = forms.CharField(
        label="Телефон", max_length=20, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+7 (999) 999-99-99'})
    )
    username = forms.CharField(
        label="Логин", max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Придумайте логин'})
    )
    password1 = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Придумайте пароль'})
    )
    password2 = forms.CharField(
        label="Подтверждение пароля",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Повторите пароль'})
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('Пользователь с таким email уже существует')
        return email


class ClientLoginForm(forms.Form):
    """Форма входа"""
    username = forms.CharField(
        label="Логин или Email",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Введите логин или email'})
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Введите пароль'})
    )
    remember_me = forms.BooleanField(
        label="Запомнить меня", required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )


class ClientMessageForm(forms.ModelForm):
    """Форма отправки сообщения"""
    class Meta:
        model = ClientMessage
        fields = ['message', 'file', 'is_important']
        widgets = {
            'message': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 4,
                'placeholder': 'Введите ваше сообщение...', 'maxlength': 5000
            }),
            'file': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.doc,.docx,.jpg,.jpeg,.png,.txt'
            }),
            'is_important': forms.CheckboxInput(attrs={'class': 'form-check-input'})
        }

    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            if file.size > 10 * 1024 * 1024:  # 10 MB
                raise forms.ValidationError('Размер файла не должен превышать 10 МБ')
            ext = file.name.split('.')[-1].lower()
            valid_extensions = ['pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'txt']
            if ext not in valid_extensions:
                raise forms.ValidationError(f'Недопустимый формат файла. Разрешены: {", ".join(valid_extensions)}')
        return file


class ClientProfileForm(forms.ModelForm):
    """Форма редактирования профиля"""
    first_name = forms.CharField(
        label="Имя", max_length=30, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    last_name = forms.CharField(
        label="Фамилия", max_length=30, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    email = forms.EmailField(
        label="Email", required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )

    class Meta:
        model = ClientProfile
        fields = ['phone', 'alternative_phone', 'avatar', 'email_notifications', 'sms_notifications']
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+7 (999) 999-99-99'}),
            'alternative_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+7 (999) 999-99-99'}),
            'avatar': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'email_notifications': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'sms_notifications': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['first_name'].initial = self.user.first_name
            self.fields['last_name'].initial = self.user.last_name
            self.fields['email'].initial = self.user.email

    def save(self, commit=True):
        profile = super().save(commit=False)
        if self.user:
            self.user.first_name = self.cleaned_data['first_name']
            self.user.last_name = self.cleaned_data['last_name']
            self.user.email = self.cleaned_data['email']
            if commit:
                self.user.save()
        if commit:
            profile.save()
        return profile


class ClientNoteForm(forms.ModelForm):
    """Форма для заметок клиента"""
    class Meta:
        model = ClientNote
        fields = ['title', 'content', 'color', 'case', 'pinned']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Заголовок заметки'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Содержание заметки...'}),
            'color': forms.Select(attrs={'class': 'form-select'}),
            'case': forms.Select(attrs={'class': 'form-select'}),
            'pinned': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user and hasattr(user, 'client_profile'):
            self.fields['case'].queryset = user.client_profile.client.cases.all()
            self.fields['case'].empty_label = "Без дела"


class DocumentUploadForm(forms.ModelForm):
    """Форма загрузки документов клиентом"""
    class Meta:
        model = Document
        fields = ['title', 'document_type', 'file', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Название документа'}),
            'document_type': forms.Select(attrs={'class': 'form-select'}),
            'file': forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,.doc,.docx,.jpg,.jpeg,.png'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Краткое описание'}),
        }

    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            if file.size > 20 * 1024 * 1024:  # 20 MB
                raise forms.ValidationError('Размер файла не должен превышать 20 МБ')
        return file


class PasswordChangeCustomForm(PasswordChangeForm):
    """Кастомная форма смены пароля"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})


class ContactForm(forms.Form):
    """Форма обратной связи"""
    name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ваше имя'})
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Ваш email'})
    )
    phone = forms.CharField(
        max_length=20, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ваш телефон'})
    )
    message = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Ваше сообщение...'})
    )