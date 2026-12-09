# 验证记录

日期：2026-12-09。

本次交付为 Docker 部署源码，**没有附带已经构建好的镜像，也尚未在 Docker 引擎中完成 GUI 实机验收**。开发环境为 Windows，没有 Docker 命令和可用 WSL。以下记录区分本机静态/协议验证与必须在 Docker 主机执行的验收。

## 已执行

- 上游源码已通过 GitCode 拉取，检查版本为 `241485d1136dc054bcc6eeef58c542d5f751c61a`。
- 已查询官方 GitHub `v5.13.0` Release：amd64 deb 大小为 `324828490` 字节，发布资源 SHA-256 为 `34a00d3cb61f456a1f9e342849a0ef2705178f2415e5eef810cbf6f25cdd1bb1`。Dockerfile 使用同一摘要；构建时重新下载并校验完整安装包。
- 已读取该 deb 的 `control.tar.gz` 元数据，核对 `/opt/鸿鹄易学`、渲染页面、内置 `chrome.zip` 和 `ocr.zip` 的文件名。
- 所有 Bash 启动脚本已通过 `bash -n`。
- 所有 Python 文件已通过语法编译检查。
- Dockerfile 已通过 `dockerfile-parse` 解析；Compose 已通过 YAML 解析和官方 Compose JSON Schema 校验。
- `python -m unittest discover -s tests -v`：7 个测试通过。其中一个配置测试包含 11 组密码/分辨率用例，其余测试覆盖 RFB 挑战认证、拒绝无认证连接、截断报文、帧缓冲、编码约束和 WebSocket 的 RFB 转发解析。
- 已进行独立静态代码审查，未发现严重或阻断性问题；该结论不包含真实 Linux 会话或容器运行验证。

## Docker 主机上仍需执行

在复制 `.env.example` 到 `.env`、设置密码后执行：

```bash
docker compose up -d --build --wait --wait-timeout 300
python3 check-ports.py
docker compose exec honghu honghu-smoke-test
```

这一步还会检查 Ubuntu 包实际安装、应用二进制的动态库、密钥环服务、实际 Electron 主窗口、VNC 认证与画面、X11 键鼠事件和 noVNC WebSocket 代理。

最后进行交互和持久化验收：

1. 从浏览器 noVNC 和原生 VNC 客户端分别连接，输入配置的密码并进入应用。
2. 从应用中启动一个内置 Chrome 窗口，确认可以点击、输入，并加载内置扩展。
3. 在应用中修改一个普通设置并保存，执行 `docker compose restart` 后确认设置仍在，且没有密钥环密码弹窗。
4. 执行 `docker compose up -d --force-recreate --wait --wait-timeout 300`，再次确认设置和浏览器用户资料仍在。

这些真实容器验收项目前尚未执行；协议测试通过不能证明这些项目已经通过。
