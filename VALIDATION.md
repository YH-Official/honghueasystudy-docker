# 验证记录

日期：2026-12-09。

已在 GitHub Actions 的 Ubuntu 24.04 runner 上构建完整 `linux/amd64` 镜像，并通过真实容器的桌面、VNC 键鼠和密钥环持久化验证。成功构建对应源码提交 `c186fee9a4c54da3ef73545b700a7a4a383aecfe`。

- [成功的构建与验证任务](https://github.com/YH-Official/honghueasystudy-docker/actions/runs/48262509655)
- 镜像：`ghcr.io/yh-official/honghueasystudy-docker:5.13.0`；另有 `latest`、`sha-c186fee9a4c5` 标签。
- 镜像 manifest 摘要：`sha256:199da7360f555e02753be343147fd91883930a5332731b93791dbfcb4daa746c`。
- [完整镜像归档下载](https://github.com/YH-Official/honghueasystudy-docker/actions/runs/48262509655/artifacts/16263188567)：包含 `docker save` 生成的 `tar.gz` 和 SHA-256 校验文件；Artifact 大小 `877094655` 字节，保留 7 天。

## 已执行

- 上游源码已通过 GitCode 拉取，检查版本为 `241485d1136dc054bcc6eeef58c542d5f751c61a`。
- 已查询官方 GitHub `v5.13.0` Release：amd64 deb 大小为 `324828490` 字节，发布资源 SHA-256 为 `34a00d3cb61f456a1f9e342849a0ef2705178f2415e5eef810cbf6f25cdd1bb1`。Dockerfile 使用同一摘要；构建时重新下载并校验完整安装包。
- 已读取该 deb 的 `control.tar.gz` 元数据，核对 `/opt/鸿鹄易学`、渲染页面、内置 `chrome.zip` 和 `ocr.zip` 的文件名。
- 所有 Bash 启动脚本已通过 `bash -n`。
- 所有 Python 文件已通过语法编译检查。
- Dockerfile 已通过 `dockerfile-parse` 解析；Compose 已通过 YAML 解析和官方 Compose JSON Schema 校验。
- `python -m unittest discover -s tests -v`：7 个测试通过。其中一个配置测试包含 11 组密码/分辨率用例，其余测试覆盖 RFB 挑战认证、拒绝无认证连接、截断报文、帧缓冲、编码约束和 WebSocket 的 RFB 转发解析。
- 已进行独立静态代码审查，未发现严重或阻断性问题；该结论不包含真实 Linux 会话或容器运行验证。

## 已通过的真实 Docker 验证

- Ubuntu 系统软件与应用动态库安装和检查、官方 deb 的完整 SHA-256 校验。
- 首次自动解压内置 Chrome，Electron 进程和 X11 窗口健康检查。
- 宿主机映射的 5900、6080 端口可达。
- RFB/VNC 密码认证、真实画面数据，以及发送到 X11 测试窗口的鼠标和键盘事件。
- noVNC HTTP 页面、WebSocket 升级和 RFB 转发。
- Chrome for Testing `137.0.7151.55` 二进制可执行。
- 使用应用的 D-Bus 会话写入密钥环条目；停止并删除容器，复用数据卷创建新容器后，原条目可读。
- 容器替换后再次通过 VNC 画面、键鼠和 noVNC WebSocket 验证。
- 完整镜像已导出为归档并上传；同一镜像已成功推送 GHCR 三个标签，注册表摘要已检查。

实测中修复了密钥环启动问题：将密码输入直接传给唯一的前台守护进程，避免另起进程和后台函数吞掉标准输入。当前流程不需要手工解锁弹窗。

## 在自己的 Docker 主机复现

在复制 `.env.example` 到 `.env`、设置密码后执行：

```bash
docker compose up -d --build --wait --wait-timeout 300
python3 check-ports.py
docker compose exec honghu honghu-smoke-test
```

这些命令可以在部署主机重新检查实际 Electron 主窗口、VNC 认证与画面、X11 键鼠事件和 noVNC WebSocket 代理。

以下人工业务操作未包含在 CI 验证中，可按需继续验收：

1. 从浏览器 noVNC 和原生 VNC 客户端分别连接，输入配置的密码并进入应用。
2. 从应用中启动一个内置 Chrome 窗口，确认可以点击、输入，并加载内置扩展。
3. 在应用中修改一个普通设置并保存，执行 `docker compose restart` 后确认设置仍在，且没有密钥环密码弹窗。
4. 执行 `docker compose up -d --force-recreate --wait --wait-timeout 300`，再次确认设置和浏览器用户资料仍在。

CI 没有使用真实学习平台账号，未验证业务登录、课程操作、OCR 识别或蓝牙硬件功能。
