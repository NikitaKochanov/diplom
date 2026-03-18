from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps


def client_required(view_func):
    """Декоратор для проверки, что пользователь является клиентом"""

    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('client_login')

        # Проверяем, есть ли у пользователя профиль клиента
        if not hasattr(request.user, 'client_profile'):
            messages.error(request, 'У вас нет доступа к этой странице.')
            return redirect('client_home')

        return view_func(request, *args, **kwargs)

    return _wrapped_view