# PhotoGallery

个人照片相册站点。上传原图后自动解析 EXIF（机型、镜头参数、拍摄时间、GPS），按年份归档并生成展示图与缩略图，配合百度地图完成定位与逆地理编码；站内自带管理后台和全站访问日志。

## 功能

**前台相册**

- 首页按年份归档导航，缩略图墙 → 大图查看
- 照片详情展示 EXIF 信息、拍摄地点（国家 / 省 / 市 / 区）与地图位置

**上传（`/uploader`）**

- 支持一次选中多张图片进入缓冲区，再「全部添加」入库
- 自动读取 EXIF：机型宣传名、快门、ISO、光圈、等效焦距、尺寸、GPS
- 数码照片按 `raw_digital/<拍摄年份>/厂商.机型.时间.格式` 归档；胶片照片走 `raw_films/`
- 自动生成 `show`（长边 2400px）与 `thumbnail`（500px）两种派生图

**编辑（`/editor`）**

- 修改元数据、胶片机型、展示顺序、经纬度
- 「选取地址」弹窗内置百度地图（BMapGL），可切换普通 / 卫星 / 混合模式选点
- 选点后同步显示经纬度与行政区（复用与入库相同的逆地理编码接口）

**管理后台（`/console/`）**

- 仪表盘：今日 PV / UV、错误数、总访问量、近 7 天趋势、热门路径与 IP
- 访问记录：按路径、IP、状态码、是否管理员、日期区间筛选，分页浏览
- 内嵌 uploader 与 editor 页面，一处完成全部维护操作
- 仅 `is_staff` 用户可访问；Django 自带 admin 已移除

## 技术栈

| 层次 | 选型 |
|---|---|
| Web 框架 | Django 6.0.2（SQLite） |
| 图片处理 | Pillow、pillow-heif、ExifRead |
| 地图 | 百度地图 JSAPI WebGL（BMapGL） |
| 逆地理编码 | BigDataCloud Reverse Geocode |
| 访问统计 | 自建 `VisitLog` 中间件 + django-request |
| 运行 | pyuwsgi + Caddy（HTTPS、媒体文件直出） |
| 打包 | Docker 多阶段构建 |

## 目录结构

```
PhotoGallery/
├── PhotoGallery/                # 项目配置
│   ├── settings.py              # 配置（含 PRODUCTION 分支）
│   ├── urls.py                  # 路由
│   ├── views.py                 # 前台视图与接口
│   └── common/                  # Static 常量、utils（EXIF/URL/逆地理编码）
├── PhotoInfo/                   # 照片模型与解析逻辑
│   ├── models.py                # PhotoInfo + resolving* 系列方法
│   └── migrations/
├── console/                     # 自建管理后台
│   ├── models.py                # VisitLog
│   ├── middleware.py            # 访问日志中间件
│   ├── apps.py                  # post_migrate 自动创建管理员
│   ├── permissions.py           # staff_required
│   └── views.py / urls.py
├── templates/                   # gallery / uploader / editor / console
├── static/                      # 站点静态资源
├── data/                        # 运行数据（git 忽略）
│   ├── db.sqlite3
│   └── dynamic/
│       ├── uploaded/            # 上传缓冲区
│       └── photos/
│           ├── raw_digital/<年>/  # 数码原图
│           ├── raw_films/         # 胶片原图
│           ├── show/              # 展示图 2400px
│           └── thumbnail/         # 缩略图 500px
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh                # 迁移后启动 pyuwsgi
├── Caddyfile                    # 线上反代与 HTTPS
└── requirements.txt
```

## 路由一览

| 路径 | 说明 | 权限 |
|---|---|---|
| `/` | 相册首页 | 公开 |
| `/query_list`、`/query_image` | 相册数据接口 | 公开（需 AJAX 头 / 同源 Referer） |
| `/uploader`、`/editor`、`/reset` | 上传、编辑、重置 | staff |
| `/action`、`/geocode` | 元数据修改、经纬度反查行政区 | staff |
| `/posi_picker` | 独立选点页 | 公开页面，接口同上 |
| `/console/` | 管理后台（仪表盘 / 访问记录 / 内嵌页面） | staff |

## 本地开发

```bash
python -m venv venv
# Linux / macOS
./venv/bin/pip install -r requirements.txt
# Windows：pyuwsgi 依赖 os.uname()，无法安装，改用下面这行
# .\venv\Scripts\python -m pip install Django==6.0.2 ExifRead Pillow pillow-heif django-request Requests

python manage.py migrate
python manage.py runserver
```

访问 `http://127.0.0.1:8000/`。VS Code / Trae 已内置 `.vscode/launch.json`，按 `F5` 选择 `Django: runserver` 即可断点调试。

### 创建后台账号

管理员由 `migrate` 的 `post_migrate` 信号按环境变量创建（账号已存在时不覆盖密码）：

```bash
ADMIN_USERNAME=huoyi ADMIN_PASSWORD='你的强密码' python manage.py migrate
```

也可以随时手动设置：

```bash
python manage.py changepassword huoyi
```

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PRODUCTION` | `false` | `true` 时关闭 DEBUG，开启 HTTPS 跳转与安全 Cookie |
| `ADMIN_USERNAME` | 空 | 配合 `ADMIN_PASSWORD`，在 `migrate` 时创建管理员 |
| `ADMIN_PASSWORD` | 空 | 仅创建时生效，不会覆盖已有账号密码 |
| `DJANGO_SETTINGS_MODULE` | `PhotoGallery.settings` | 容器内显式指定 |

## 部署（Docker + Caddy）

镜像采用两阶段构建（`python:3.13-slim`），运行阶段仅保留必要动态库，以非 root 用户 `appuser` 启动，入口脚本会先执行 `migrate` 再拉起 pyuwsgi。

```bash
# 在服务器上构建并推送（注意架构需与运行主机一致，Oracle ARM 实例为 linux/arm64）
docker login -u <用户名>
docker build -t <用户名>/photo-gallery:v2.0.0 .
docker push <用户名>/photo-gallery:v2.0.0
```

`docker-compose.yml`：

```yaml
services:
  web:
    image: <用户名>/photo-gallery:v2.0.0
    container_name: photo-gallery
    restart: unless-stopped
    ports:
      - "127.0.0.1:8000:8000"     # 只绑本机，外部经 Caddy 走 443
    volumes:
      - ./data:/app/data
    environment:
      - DJANGO_SETTINGS_MODULE=PhotoGallery.settings
      - PRODUCTION=true
      - ADMIN_USERNAME=huoyi
      - ADMIN_PASSWORD=你的强密码
```

启动与检查：

```bash
docker compose pull && docker compose up -d
docker logs --tail 30 photo-gallery
curl -I https://huoyi.dynv6.net/
```

Caddy 负责 HTTPS 终结，并直接从 `data/dynamic` 直出 `/media/*` 请求，其余流量反代到 `localhost:8000`。

## 常见问题

| 现象 | 原因与处理 |
|---|---|
| 缩略图 404（仅 Windows） | `MEDIA_RELATIVE_PATH` 用 `os.path.join` 产生反斜杠，`path_to_url` 中已统一替换，若回退请检查该处 |
| 照片地址为空 | BigDataCloud 必须用 `/data/reverse-geocode`（服务端接口），`*-client` 是浏览器端接口，服务端调用会 403/402 |
| 普通地图灰白网格 | 百度地图 AK 需在控制台勾选「JavaScript API GL / jsapi 底图」服务 |
| `pull` 报 no matching manifest | 镜像架构与主机不符，ARM 主机需推 `linux/arm64` 镜像 |
| `/query_list` 返回 403 | 该接口要求 AJAX 头或同源 Referer，直接浏览器访问属预期行为 |
| SSH 连接超时 | 云安全列表未放通 22 端口，或实例防火墙 / fail2ban 拦截（超时=丢包，拒绝=服务未监听） |

## 已知事项

- `SECRET_KEY` 目前硬编码在 [settings.py](PhotoGallery/settings.py) 中，公开部署前应改为环境变量注入
- CSRF 中间件处于注释状态，后台登录表单未做 CSRF 校验
- [Caddyfile](Caddyfile) 中 `X-Frame-Options DENY` 与后台 iframe 内嵌（`X_FRAME_OPTIONS = SAMEORIGIN`）冲突，线上需改为 `SAMEORIGIN`
- `VisitLog` 每次请求写一行，长期运行建议增加定时清理（例如保留 90 天）