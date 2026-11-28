FROM docker:27-cli

ARG TARGETARCH

RUN apk add --no-cache python3 ca-certificates curl \
 && mkdir -p /usr/libexec/docker/cli-plugins \
 && case "$TARGETARCH" in \
      amd64|arm64) ;; \
      *) echo "unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac \
 && curl -fsSL -o /usr/libexec/docker/cli-plugins/docker-compose \
      "https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-${TARGETARCH}" \
 && chmod 755 /usr/libexec/docker/cli-plugins/docker-compose

WORKDIR /stack
COPY install.py /install.py
EXPOSE 8780
ENTRYPOINT ["python3", "/install.py"]
