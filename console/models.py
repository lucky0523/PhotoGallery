from django.conf import settings
from django.db import models
from django.utils import timezone


class VisitLog(models.Model):
    """全站访问日志（由 VisitLogMiddleware 写入）"""

    time = models.DateTimeField('访问时间', default=timezone.now, db_index=True)
    path = models.CharField('请求路径', max_length=255, db_index=True)
    method = models.CharField('请求方法', max_length=10)
    status_code = models.PositiveSmallIntegerField('状态码')
    duration_ms = models.PositiveIntegerField('耗时(毫秒)', default=0)

    ip = models.GenericIPAddressField('IP', null=True, blank=True, db_index=True)
    user_agent = models.CharField('User-Agent', max_length=300, blank=True, default='')
    referer = models.CharField('Referer', max_length=300, blank=True, default='')

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name='用户',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='visit_logs',
    )
    is_staff = models.BooleanField('是否管理员', default=False)

    class Meta:
        ordering = ['-time']
        verbose_name = '访问记录'
        verbose_name_plural = '访问记录'

    def __str__(self):
        return f'{self.time:%Y-%m-%d %H:%M:%S} {self.method} {self.path} {self.status_code}'