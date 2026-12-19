from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponseForbidden


def staff_required(view_func):
    """后台视图保护：未登录跳转登录页（带 next），已登录但非 staff 返回 403"""

    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        user = getattr(request, 'user', None)
        if user is None or not user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not user.is_staff:
            return HttpResponseForbidden('该账号无后台权限')
        return view_func(request, *args, **kwargs)

    return _wrapped_view