# 鸿鹄易学桌面端 Docker 部署

在 Ubuntu 24.04 容器里运行上游 **鸿鹄易学 5.13.0 Linux x64** 桌面程序，并提供可以实际操作鼠标和键盘的 VNC 桌面：

- `6080`：noVNC 浏览器入口，默认在 `http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=remote`。
- `5900`：原生 RFB/VNC 端口，可供 TigerVNC、RealVNC 等客户端连接。
- 桌面分辨率默认 `1440x900`，可通过环境变量调整。
- 配置和密钥环、Chrome 用户资料、OCR、扩展、日志及下载保存在 Docker 命名卷中。
- 使用公开 Linux x64 官方 deb；SHA-256 在下载和提取前校验。不需要克隆或编译上游源代码。

## 系统要求

- Docker Engine 与 Docker Compose v2。
- x86-64/amd64 宿主机。请勿设置 `platform: linux/arm64`：上游 Linux ARM64 安装包没有内置 Chrome，不能满足这个项目的桌面浏览器要求。
- 首次构建需能访问 Ubuntu 软件源和 GitHub Releases，约下载 310 MB 的上游 deb；镜像实际大小以构建输出为准。
- 至少 2 GB 可用共享内存和额外 4 GB Docker 卷空间。

## GitHub Actions 构建完整镜像

仓库的 `Build, test and publish Docker image` 工作流在推送 `main` 时自动运行，也可以在 **Actions → Run workflow** 手动触发。它构建 `linux/amd64` 镜像，然后启动真实容器检查 Electron 窗口、VNC 画面与键鼠、noVNC 连接和容器替换后的密钥环数据。验证通过后：

- 镜像推送至 `ghcr.io/yh-official/honghueasystudy-docker:5.13.0`，另有 `latest` 和 `sha-<提交号>` 标签。
- Actions 运行页面的 **Artifacts** 提供 `honghueasystudy-docker-5.13.0-linux-amd64`，其中包含完整镜像 `tar.gz` 和 SHA-256 文件，保留 7 天。
- GHCR 使用工作流自带的 `GITHUB_TOKEN`，不需要手工配置发布凭据。手动触发时的 `publish` 选项仅控制额外推送 Docker Hub，需要先设置 `DOCKERHUB_USERNAME` 变量和 `DOCKERHUB_TOKEN` 密钥。

仓库与镜像为私有时，先使用有 `read:packages` 权限的 GitHub token 登录 GHCR，再拉取镜像：

```bash
docker login ghcr.io -u YH-Official
docker pull ghcr.io/yh-official/honghueasystudy-docker:5.13.0
docker tag ghcr.io/yh-official/honghueasystudy-docker:5.13.0 honghueasystudy-vnc:5.13.0
```

或者从 Artifacts 下载并解压外层 ZIP，在文件所在目录导入完整镜像：

```bash
sha256sum -c honghueasystudy-docker-5.13.0-linux-amd64.tar.gz.sha256
docker load -i honghueasystudy-docker-5.13.0-linux-amd64.tar.gz
```

随后复制 `.env.example` 为 `.env`、设置密码，执行 `docker compose up -d --no-build --wait --wait-timeout 300` 即可启动。

## 构建并启动

```bash
cp .env.example .env
```

打开 `.env`，把 `VNC_PASSWORD` 改为 **6–8 个可打印的 ASCII 字符**。传统 VNC 密码认证最多支持 8 字节。共享机器上应将 `.env` 设为当前用户私有，不要把密码提交到版本控制。

```bash
docker compose up -d --build --wait --wait-timeout 300
docker compose logs -f honghu
```

显示 `noVNC:6080` 后访问：

```text
http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=remote
```

首次启动时，启动脚本会先把内置 Chrome 解压到持久化数据卷，再打开应用。进入主窗口后，可以点击 VNC 工具栏中的全屏按钮，也可在“设置 → 浏览器路径”中调整浏览器。

启动脚本会在应用正常退出时重新打开主窗口。需要完全停止应用时，使用 `docker compose stop`。

## 更换映射端口和绑定地址

在 `.env` 中单独调整宿主机端口：

```dotenv
NOVNC_PORT=16080
VNC_PORT=15900
```

重新创建容器后，从本机的 `http://127.0.0.1:16080/vnc.html` 和 VNC `127.0.0.1:15900` 连接。

```bash
docker compose up -d --force-recreate --wait --wait-timeout 300
```

Compose 默认只绑定宿主机回环地址，局域网外无法连接。在受信任且已配置防火墙的私有网络中，需要从另一台机器连接时，将 `BIND_ADDRESS` 改成容器宿主机的局域网 IP。标准 VNC 只有传统 DES 密码认证，也没有传输加密；不要将两个端口直接开放到公网上。通过 VPN 或 SSH 隧道远程访问。

不使用 Compose 时，在设置并导出 `VNC_PASSWORD` 后，也可以显式指定端口：

```bash
docker build --platform linux/amd64 -t honghueasystudy-vnc:5.13.0 .
docker run -d --name honghu --platform linux/amd64 --restart unless-stopped \
  --shm-size=2g --stop-timeout=20 \
  -p 127.0.0.1:16080:6080 -p 127.0.0.1:15900:5900 \
  -e VNC_PASSWORD -v honghu-data:/home/honghu \
  honghueasystudy-vnc:5.13.0
```

这里的 `16080`、`15900` 是宿主机端口，`6080`、`5900` 是容器端口。

## 检查连接和操作

在 Docker 所在主机运行：

```bash
python3 check-ports.py --host 127.0.0.1 --vnc-port 5900 --web-port 6080
docker compose exec honghu honghu-smoke-test
docker compose ps
docker inspect --format '{{.State.Health.Status}}' "$(docker compose ps -q honghu)"
```

`check-ports.py` 检查宿主机映射后的网页和 VNC 协议入口。容器内的 `honghu-smoke-test` 验证真实窗口与 X11 会话、VNC 密码认证、收到的屏幕像素、远程鼠标/键盘事件和 noVNC WebSocket 转发。键盘验收期间会暂时将 X11 焦点切到一个隔离的测试窗口，验收后恢复先前焦点和指针位置。

仓库中还提供配置与协议测试，可在安装 Python、Bash 和 PyCryptodome 的开发环境运行：

```bash
python3 -m unittest discover -s tests -v
```

这组测试验证配置拒绝行为和协议探针本身，不代替容器实机验收。已执行与尚未执行的验证见 [VALIDATION.md](VALIDATION.md)。

也可以用 VNC 客户端连接 `127.0.0.1:5900`，输入密码并尝试操作桌面。应用最小窗口尺寸为 `900x560`；分辨率请设置为不小于 `1000x600`。

## 配置说明

| 变量 | 默认值 | 用途 |
| --- | --- | --- |
| `VNC_PASSWORD` | 必须设置 | 6–8 个 ASCII 字符；仅用于 VNC 认证 |
| `NOVNC_PORT` | `6080` | 宿主机上的浏览器访问端口 |
| `VNC_PORT` | `5900` | 宿主机上的 RFB/VNC 客户端端口 |
| `BIND_ADDRESS` | `127.0.0.1` | 宿主机绑定地址，默认只允许本机访问 |
| `SCREEN_SIZE` | `1440x900` | 虚拟桌面分辨率；宽 800–7680，高 600–4320 |
| `TZ` | `Asia/Shanghai` | 容器时区 |
| `APP_VERSION` | `5.13.0` | 上游 Linux amd64 发布版本 |
| `APP_SHA256` | `34a00d3c…` | 必须与所选官方包匹配的 SHA-256 |
| `APP_DOWNLOAD_BASE` | 官方 GitHub Releases | 可在有镜像/代理的环境替换下载根路径，版本文件名不变 |

> 升级版本时，请一并更新 `APP_VERSION` 和官方 `.deb` 的完整 `APP_SHA256`，再重新构建。镜像仅支持 Linux amd64。

## 数据与生命周期

应用配置和密钥环位于整个持久化 `/home/honghu` 下；更换镜像不丢设置或 AES 密钥。第一次初始化后，可以停止和重新启动容器：

```bash
docker compose stop
docker compose start
```

普通删除会保留数据卷。**`docker compose down --volumes` 会永久删除应用配置、浏览器登录状态、OCR/Chrome 缓存和加密密钥；只有明确希望彻底清理数据时才使用。**

## 故障排查

```bash
docker compose ps
docker compose logs --tail=200 honghu
docker compose exec honghu python3 /usr/local/lib/honghu/healthcheck.py
docker compose exec honghu honghu-smoke-test
```

- **浏览器提示“无法连接”**：检查容器启动日志、映射端口、浏览器控制台的 WebSocket 错误和主机防火墙；默认网页只监听本机。
- **VNC 提示密码错误**：确认网页和 VNC 客户端使用相同的 6–8 字符密码，然后重建容器以刷新认证文件。
- **健康状态为 `unhealthy`**：先读容器日志。健康检查会分别确认 Xvfb、Electron 窗口、VNC 端口和 noVNC HTML。
- **没有中文输入**：单击输入框并按 `Ctrl+Space`，在拼音和英文之间切换。镜像预装 IBus 拼音和思源 CJK 字体。
- **窗口超出画面**：使用 noVNC 的缩放设置或调整 `SCREEN_SIZE`，再运行 `docker compose up -d --force-recreate`。
- **首次下载失败**：检查镜像构建主机能否访问 GitHub Releases；如果修改下载源，请同时核对发布版本和 SHA-256。
- **需要清空浏览器与应用登录状态**：先停止容器，再备份并清理 `honghu-data` 命名卷；不要只删除密钥而保留加密配置文件。

## 运行方式与边界

容器使用普通 UID `10001`、tini、Xvfb、Openbox 与 tint2；没有宿主机 X11、特权模式、FUSE 或 GPU 依赖。采用软件图形渲染，应用自动化和内置 Chrome 均以有头模式显示在这个 X11 桌面。禁用应用与 Chrome 的 Linux 沙箱，是因为这两个独立 GUI 进程本身在非特权容器里运行；应依靠宿主机的 Docker 隔离、默认 seccomp 和容器网络策略。

中文支持由 IBus 拼音、思源 CJK 与 Emoji 字体提供。GNOME Secret Service 在每次会话中解锁，解锁密钥保存在同一持久卷的私有目录，使应用 AES 密钥在容器更换后仍可读取。自动登录启动不需要图形界面连接宿主机的 keyring。

蓝牙信标发射需要宿主机的 BlueZ 和硬件权限；普通容器没有此权限，所以这里不启用 BLE 广播。远程控制和自动化其余能力按上游应用行为工作。

## 项目与许可

桌面程序、内置浏览器和资源来自 [鸿鹄易学官方仓库](https://gitcode.com/honghutech/honghueasystudy)。上游项目采用 MIT 许可证；其 Electron/Chromium、Chrome、OCR、字体和 Ubuntu 系统组件继续适用各自随附许可。部署文件另见 [上游许可证](https://gitcode.com/honghutech/honghueasystudy/blob/main/LICENSE)。
