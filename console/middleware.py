import logging
import time

from django.conf import settings

from .models import VisitLog

logger = logging.getLogger('[PhotoGallery.console.middleware] ')


class VisitLogMiddleware:
    """记录每一次请求的访问日志。

    位置要求：必须放在 AuthenticationMiddleware 之后，否则 request.user 不可用。
    写库过程中出现的任何异常都会被吞掉，绝不影响正常请求。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        response = self.get_response(request)
        duration_ms = int((time.perf_counter() - start) * 1000)
        self._record(request, response, duration_ms)
        return response

    @staticmethod
    def _skip(path):
        """静态资源与 favicon 不记录"""
        prefixes = [settings.STATIC_URL or '/static/', settings.MEDIA_URL or '/media/', '/favicon']
        return any(path.startswith(prefix) for prefix in prefixes)

    @staticmethod
    def _client_ip(request):
        """优先取 X-Forwarded-For 的第一段，取不到则返回 None"""
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
        if forwarded:
            ip = forwarded.split(',')[0].strip()
            return ip or None
        return request.META.get('REMOTE_ADDR') or None

    def _record(self, request, response, duration_ms):
        try:
            if self._skip(request.path):
                return

            user = getattr(request, 'user', None)
            is_authenticated = bool(user is not None and user.is_authenticated)
            VisitLog.objects.create(
                path=request.path[:255],
                method=request.method[:10],
                status_code=getattr(response, 'status_code', 0),
                duration_ms=duration_ms,
                ip=self._client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')[:300],
                referer=request.META.get('HTTP_REFERER', '')[:300],
                user=user if is_authenticated else None,
                is_staff=bool(is_authenticated and user.is_staff),
            )
        except Exception as exc:  # 访问日志失败不影响业务
            logger.warning('记录访问日志失败: %s', exc)