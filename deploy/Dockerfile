FROM ubuntu:26.04

LABEL org.opencontainers.image.title="AI Daily Brief"

ARG USER_UID=1000
ARG USER_GID=1000
ARG CODEX_VERSION=0.179.0

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Europe/Zurich
ENV LANG=C.UTF-8

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl git openssh-client bash util-linux \
    python3 python3-venv ripgrep unzip xz-utils tzdata bubblewrap \
    && rm -rf /var/lib/apt/lists/*

# Only replace the base image's default Ubuntu account.
RUN if id ubuntu >/dev/null 2>&1; then userdel ubuntu; fi \
    && if ! getent group "${USER_GID}" >/dev/null; then groupadd -g "${USER_GID}" developer; fi \
    && useradd -m -u "${USER_UID}" -g "${USER_GID}" -s /bin/bash developer \
    && mkdir -p /workspace /opt/tools \
    && chown developer:"${USER_GID}" /workspace /opt/tools

USER developer
ENV HOME=/opt/tools
ENV PATH="/opt/tools/venv/bin:/opt/tools/.local/bin:${PATH}"

# Match automation/requirements.txt without putting the project in the build context.
RUN python3 -m venv /opt/tools/venv \
    && /opt/tools/venv/bin/pip install --no-cache-dir jsonschema==4.19.2

RUN curl -fsSL https://chatgpt.com/codex/install.sh -o /tmp/install-codex.sh \
    && CODEX_NON_INTERACTIVE=1 sh /tmp/install-codex.sh --release "${CODEX_VERSION}" \
    && rm /tmp/install-codex.sh \
    && codex --version

ENV HOME=/home/developer
ENV CODEX_HOME=/home/developer/.codex
ENV BRIEF_STATE_DIR=/home/developer/runs

WORKDIR /workspace
# Compose supplies the read-only launcher and run mode.
CMD ["bash"]
