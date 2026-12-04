FROM debian:trixie-slim

ENV DEBIAN_FRONTEND=noninteractive

# Déclaration globale des arguments par défaut
ARG USER_NAME=hrdx
ARG USER_UID=1000
ARG USER_GID=100

# Installation des paquets de base, Python, Rust, Node et des libs Wayland / Mesa.
# libxkbcommon0 + xkb-data : sans eux, winit panique (XKBNotFound) à la création du
# clavier Wayland, donc l'exemple `winit` ne peut pas ouvrir de fenêtre.
RUN apt-get update && apt-get install -y \
    bash \
    python3 \
    python3-pip \
    python3-venv \
    curl \
    build-essential \
    git \
    git-lfs \
    libwayland-client0 \
    libxkbcommon0 \
    xkb-data \
    libgl1-mesa-dri \
    libx11-6 \
    udev \
    dbus \
    nodejs \
    npm \
    ripgrep \
    fd-find \
    jq \
    file \
    unzip \
    tree \
    procps \
    pkg-config \
    libxml2-utils \
    librsvg2-bin \
    libfontconfig1 \
    shellcheck \
    sudo \
    ca-certificates \
    docker-cli \
    docker-compose \
    && rm -rf /var/lib/apt/lists/*

# uv : gestionnaire Python du projet (interpréteur, venv, dépendances).
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /usr/local/bin/

# Cache et interpréteurs uv dans ~/.local (volume persistant), copie plutôt que
# hardlink (le cache et /workspace ne sont pas sur le même système de fichiers).
ENV UV_CACHE_DIR=/home/${USER_NAME}/.local/cache/uv \
    UV_PYTHON_INSTALL_DIR=/home/${USER_NAME}/.local/share/uv/python \
    UV_LINK_MODE=copy

# Création de l'utilisateur miroir avec son propre /home
RUN groupadd -g ${USER_GID} opencode-group 2>/dev/null || true && \
    useradd -m -u ${USER_UID} -g ${USER_GID} -s /bin/bash ${USER_NAME} && \
    echo "${USER_NAME} ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers

# Préparation de l'environnement Python
RUN python3 -m venv /opt/venv && \
    chown -R ${USER_UID}:${USER_GID} /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Installation de Claude Code (en root), puis copie du binaire réel hors de /root
# pour qu'il soit dans le PATH et accessible à l'utilisateur non-root.
RUN curl -fsSL https://claude.ai/install.sh | bash && \
    cp -L /root/.local/bin/claude /usr/local/bin/claude && \
    chmod 755 /usr/local/bin/claude

# Pas d'auto-update dans le conteneur : on met à jour en rebuildant l'image.
ENV DISABLE_AUTOUPDATER=1

# Passage sur l'utilisateur miroir pour les installations
USER ${USER_NAME}
WORKDIR /home/${USER_NAME}

# Dossiers montés en volume : créés ici pour appartenir à l'utilisateur
# (Docker reprend ces permissions au premier montage d'un volume vide).
RUN mkdir -p /home/${USER_NAME}/.claude /home/${USER_NAME}/.local /home/${USER_NAME}/.cargo

# Configuration de Git LFS pour l'utilisateur miroir (filtres globaux).
RUN git lfs install

# Installation de markitdown-mcp
RUN pip install --no-cache-dir markitdown-mcp

WORKDIR /workspace

CMD ["bash"]
