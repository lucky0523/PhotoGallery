from datetime import timedelta
from urllib.parse import urlencode

from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.http import url_has_allowed_host_and_scheme

from .models import VisitLog
from .permissions import staff_required

PAGE_SIZE = 50


def _safe_redirect_target(request, target):
    """校验 next 参数，避免开放重定向"""
    if target and url_has_allowed_host_and_scheme(
        target,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return target
    return None


def login_view(request):
    """后台登录：只允许 is_staff 账号进入"""
    next_url = request.POST.get('next') or request.GET.get('next') or ''
    error = ''

    if request.user.is_authenticated and request.user.is_staff:
        return redirect(_safe_redirect_target(request, next_url) or reverse('console:dashboard'))

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is None:
            error = '用户名或密码错误'
        elif not user.is_staff:
            error = '该账号无后台权限'
        else:
            login(request, user)
            return redirect(_safe_redirect_target(request, next_url) or reverse('console:dashboard'))

    return render(request, 'console/login.html', {'error': error, 'next': next_url})


def logout_view(request):
    """退出登录，仅接受 POST"""
    if request.method == 'POST':
        logout(request)
    return redirect('console:login')


@staff_required
def dashboard(request):
    """仪表盘：今日概览 + 近 7 天趋势 + Top 榜 + 最近记录"""
    today = timezone.localdate()
    today_qs = VisitLog.objects.filter(time__date=today)

    # 今日 PV / UV（按 ip 去重；GenericIPAddressField 不能用 '' 过滤，会转成 None）
    today_pv = today_qs.count()
    today_uv = today_qs.exclude(ip__isnull=True).order_by().values('ip').distinct().count()
    today_errors = today_qs.filter(status_code__gte=400).count()

    # 近 7 天每日 PV
    start_date = today - timedelta(days=6)
    daily_rows = (
        VisitLog.objects
        .filter(time__date__gte=start_date, time__date__lte=today)
        .values('time__date')
        .annotate(total=Count('id'))
    )
    daily_map = {row['time__date']: row['total'] for row in daily_rows}
    days = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        days.append({'label': day.strftime('%m-%d'), 'count': daily_map.get(day, 0)})
    max_count = max([d['count'] for d in days] or [0])
    for day in days:
        day['percent'] = max(2, round(day['count'] * 100 / max_count)) if max_count else 2

    top_paths = (
        VisitLog.objects.values('path')
        .annotate(total=Count('id'))
        .order_by('-total', 'path')[:5]
    )
    top_ips = (
        VisitLog.objects.exclude(ip__isnull=True).order_by()
        .values('ip')
        .annotate(total=Count('id'))
        .order_by('-total')[:5]
    )

    context = {
        'today_pv': today_pv,
        'today_uv': today_uv,
        'today_errors': today_errors,
        'total_pv': VisitLog.objects.count(),
        'days': days,
        'top_paths': top_paths,
        'top_ips': top_ips,
        'recent_logs': VisitLog.objects.all()[:10],
    }
    return render(request, 'console/dashboard.html', context)


@staff_required
def visits(request):
    """访问记录查询：支持路径 / IP / 状态码 / 是否管理员 / 起止日期筛选"""
    qs = VisitLog.objects.select_related('user')

    q = request.GET.get('q', '').strip()
    ip = request.GET.get('ip', '').strip()
    status = request.GET.get('status', '').strip()
    staff = request.GET.get('staff', '').strip()
    date_from = parse_date(request.GET.get('date_from', '').strip())
    date_to = parse_date(request.GET.get('date_to', '').strip())

    if q:
        qs = qs.filter(path__icontains=q)
    if ip:
        qs = qs.filter(ip__icontains=ip)
    if status.isdigit():
        qs = qs.filter(status_code=int(status))
    if staff == '1':
        qs = qs.filter(is_staff=True)
    elif staff == '0':
        qs = qs.filter(is_staff=False)
    if date_from:
        qs = qs.filter(time__date__gte=date_from)
    if date_to:
        qs = qs.filter(time__date__lte=date_to)

    paginator = Paginator(qs, PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get('page'))

    # 分页链接需要保留筛选条件，所以去掉 page 后重新拼查询串
    params = request.GET.copy()
    params.pop('page', None)
    querystring = urlencode({k: v for k, v in params.items() if v})

    context = {
        'page_obj': page_obj,
        'total': paginator.count,
        'querystring': querystring,
        'filters': {
            'q': q,
            'ip': ip,
            'status': status,
            'staff': staff,
            'date_from': request.GET.get('date_from', '').strip(),
            'date_to': request.GET.get('date_to', '').strip(),
        },
    }
    return render(request, 'console/visits.html', context)


@staff_required
def uploader_page(request):
    """上传图片：复用前台视图，模板已继承后台布局"""
    from PhotoGallery import views as gallery_views
    return gallery_views.uploader(request)


@staff_required
def editor_page(request):
    """编辑图片：复用前台视图，模板已继承后台布局"""
    from PhotoGallery import views as gallery_views
    return gallery_views.editor(request)