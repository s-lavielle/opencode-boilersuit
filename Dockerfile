FROM debian:bookworm-slim

ARG OPENCODE_VERSION=1.18.18

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
       git \
       bash \
       openssh-client \
    && rm -rf /var/lib/apt/lists/*

# Installation du binaire OpenCode 1.18.18 pour Linux x64/glibc.
RUN curl -fsSL \
    "https://github.com/anomalyco/opencode/releases/download/v${OPENCODE_VERSION}/opencode-linux-x64.tar.gz" \
    | tar -xz -C /usr/local/bin \
    && chmod +x /usr/local/bin/opencode

USER 1000:1000

WORKDIR /workspace

CMD ["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096"]
