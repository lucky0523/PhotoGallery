import os

from django.apps import AppConfig
from django.contrib.auth import get_user_model
from django.db.models.signals import post_migrate


def create_admin_account(sender, **kwargs):
    """按环境变量创建/补全后台管理员。

    执行时机：每次 migrate（含自动化部署）结束后由 post_migrate 触发。
    幂等性：账号已存在时不覆盖密码，只补齐 is_staff / is_superuser。
    """
    username = os.environ.get('ADMIN_USERNAME')
    password = os.environ.get('ADMIN_PASSWORD')
    if not username or not password:
        return

    try:
        User = get_user_model()
        user, created = User.objects.get_or_create(username=username)
        if created:
            user.set_password(password)
            user.is_staff = True
            user.is_superuser = True
            user.save()
        else:
            changed = []
            if not user.is_staff:
                user.is_staff = True
                changed.append('is_staff')
            if not user.is_superuser:
                user.is_superuser = True
                changed.append('is_superuser')
            if changed:
                user.save(update_fields=changed)
    except Exception:  # 数据库尚未就绪时静默跳过，不中断迁移
        pass


class ConsoleConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'console'
    verbose_name = '管理后台'

    def ready(self):
        post_migrate.connect(
            create_admin_account,
            sender=self,
            dispatch_uid='console.create_admin_account',
        )