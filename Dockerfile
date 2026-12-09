# syntax=docker/dockerfile:1
FROM ubuntu:24.04 AS application
ARG TARGETARCH
ARG APP_VERSION=5.13.0
ARG APP_SHA256=34a00d3cb61f456a1f9e342849a0ef2705178f2415e5eef810cbf6f25cdd1bb1
ARG APP_DOWNLOAD_BASE=https://github.com/HONGHUTECHNOLOGY/honghueasystudy/releases/download
RUN test "$TARGETARCH" = amd64 || { echo 'This image requires --platform linux/amd64 (bundled Chrome).' >&2; exit 1; }
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
RUN curl --fail --location --retry 5 --retry-all-errors \
      "${APP_DOWNLOAD_BASE}/v${APP_VERSION}/honghueasystudy-${APP_VERSION}-setup-linux-amd64.deb" \
      --output /tmp/application.deb \
    && printf '%s  /tmp/application.deb\n' "$APP_SHA256" | sha256sum --check --strict \
    && dpkg-deb --extract /tmp/application.deb /unpacked \
    && mv '/unpacked/opt/鸿鹄易学' /application \
    && test -x '/application/鸿鹄易学' \
    && test -f /application/resources/app/public/index.html \
    && test -f /application/resources/bin/chrome/chrome.zip \
    && test -f /application/resources/bin/ocr/ocr.zip \
    && rm /tmp/application.deb

FROM ubuntu:24.04
ARG APP_VERSION=5.13.0
LABEL org.opencontainers.image.title="Honghu EasyStudy Ubuntu VNC" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.source="https://gitcode.com/honghutech/honghueasystudy" \
      org.opencontainers.image.licenses="MIT"
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates tzdata locales tini dbus dbus-x11 gnome-keyring libsecret-tools libglib2.0-bin unzip \
      xvfb x11vnc x11-utils x11-xserver-utils xdotool openbox tint2 \
      novnc websockify python3 python3-pycryptodome \
      fonts-noto-cjk fonts-noto-color-emoji ibus ibus-libpinyin \
      libgtk-3-0t64 libnotify4 libnss3 libxss1 libxtst6 libatspi2.0-0t64 \
      libuuid1 libsecret-1-0 libasound2t64 libgbm1 libdrm2 libx11-xcb1 \
      libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libxkbcommon0 libxshmfence1 \
      libgl1 libgl1-mesa-dri libegl1 libopengl0 libgomp1 xdg-utils util-linux \
    && locale-gen zh_CN.UTF-8 en_US.UTF-8 \
    && useradd --uid 10001 --create-home --shell /bin/bash honghu \
    && mkdir -p /home/honghu/.config /home/honghu/.local/share /home/honghu/Downloads \
    && install -d -m 1777 /tmp/.X11-unix \
    && chown -R honghu:honghu /home/honghu \
    && ln -sf /usr/share/novnc/vnc.html /usr/share/novnc/index.html \
    && rm -rf /var/lib/apt/lists/*
COPY --from=application /application /opt/honghu
COPY runtime/ /usr/local/lib/honghu/
RUN chmod 755 /usr/local/lib/honghu/*.sh /usr/local/lib/honghu/*.py \
    && ln -s /usr/local/lib/honghu/app.sh /usr/local/bin/honghu-app \
    && ln -s /usr/local/lib/honghu/smoke-test.py /usr/local/bin/honghu-smoke-test \
    && ldd '/opt/honghu/鸿鹄易学' > /tmp/honghu-libraries \
    && ! grep 'not found' /tmp/honghu-libraries \
    && rm /tmp/honghu-libraries
ENV HOME=/home/honghu \
    LANG=zh_CN.UTF-8 \
    LANGUAGE=zh_CN:zh \
    LC_ALL=zh_CN.UTF-8 \
    TZ=Asia/Shanghai \
    DISPLAY=:0 \
    XDG_RUNTIME_DIR=/tmp/honghu-runtime \
    GTK_IM_MODULE=ibus \
    QT_IM_MODULE=ibus \
    XMODIFIERS=@im=ibus \
    LIBGL_ALWAYS_SOFTWARE=1 \
    SCREEN_SIZE=1440x900
USER honghu
WORKDIR /opt/honghu/resources/app
EXPOSE 5900 6080
VOLUME ["/home/honghu"]
HEALTHCHECK --interval=30s --timeout=15s --start-period=180s --retries=3 \
    CMD ["python3", "/usr/local/lib/honghu/healthcheck.py"]
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/usr/local/lib/honghu/entrypoint.sh"]
