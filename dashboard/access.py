from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse


LOGIN_URL = '/dashboard/login/'


def is_dashboard_user(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def dashboard_user_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), LOGIN_URL)
        if not is_dashboard_user(request.user):
            if request.path.startswith('/dashboard/api/'):
                return JsonResponse({'detail': 'Forbidden'}, status=403)
            raise PermissionDenied()
        return view_func(request, *args, **kwargs)

    return _wrapped_view
