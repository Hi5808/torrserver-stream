FROM debian:bookworm-slim

ARG TARGETARCH

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates curl \
      gstreamer1.0-tools \
      gstreamer1.0-plugins-base \
      gstreamer1.0-plugins-base-apps \
      gstreamer1.0-plugins-good \
      gstreamer1.0-plugins-bad \
      gstreamer1.0-plugins-ugly \
      gstreamer1.0-libav \
      ffmpeg \
 && case "$TARGETARCH" in \
      amd64|arm64) ;; \
      *) echo "unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac \
 && curl -fsSL -o /usr/local/bin/torrserver \
      "https://github.com/YouROK/TorrServer/releases/download/MatriX.152/TorrServer-gst-linux-${TARGETARCH}" \
 && chmod 755 /usr/local/bin/torrserver \
 && apt-get purge -y curl \
 && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/*

EXPOSE 8090
ENTRYPOINT ["/usr/local/bin/torrserver"]
CMD ["--path","/opt/ts/config","--logpath","/opt/ts/log","--port","8090","--torrentsdir","/opt/ts/torrents","--dontkill"]
