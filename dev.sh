#!/usr/bin/env bash

set -euo pipefail

IMAGE_NAME="opencode-debian-runner"
CONTAINER_NAME="opencode-live-instance"
VOLUME_TARGET_NAME="opencode-rust-target-volume"
VOLUME_SESSIONS_NAME="opencode-sessions-volume"
VOLUME_CARGO_NAME="opencode-cargo-volume"
VOLUME_CLAUDE_NAME="opencode-claude-config-volume"
NETWORK_NAME="opencode-net"
DOCKERFILE_PATH="Dockerfile"

# Ports des serveurs de dev lancés dans le conteneur (uvicorn, Vite),
# exposés uniquement sur localhost de l'hôte.
BACKEND_DEV_PORT=8000
FRONTEND_DEV_PORT=5173

USER_UID=$(id -u)
USER_GID=$(id -g)
USER_NAME="hrdx"

# 1. Vérifier si le Dockerfile existe
if [ ! -f "$DOCKERFILE_PATH" ]; then
    echo "❌ Erreur : Le fichier '$DOCKERFILE_PATH' est introuvable dans le dossier actuel."
    exit 1
fi

# 2. Vérifier si l'image existe ou si le Dockerfile a été modifié
NEED_BUILD=false
if ! docker image inspect "${IMAGE_NAME}" >/dev/null 2>&1; then
    echo "📦 L'image Docker n'existe pas encore."
    NEED_BUILD=true
else
    DOCKERFILE_DATE=$(stat -c %Y "$DOCKERFILE_PATH" 2>/dev/null || stat -f %m "$DOCKERFILE_PATH")
    CREATED=$(docker inspect -f '{{.Created}}' "${IMAGE_NAME}")
    IMAGE_DATE=$(date -d "$CREATED" +%s 2>/dev/null \
        || date -j -u -f "%Y-%m-%dT%H:%M:%S" "${CREATED%%.*}" +%s 2>/dev/null \
        || echo 0)

    if [ "$DOCKERFILE_DATE" -gt "$IMAGE_DATE" ]; then
        echo "🔄 Le fichier Dockerfile a été modifié. Rebuilding de l'image..."
        NEED_BUILD=true
    fi
fi

# 3. Lancer le build si nécessaire avec les arguments UID/GID
if [ "$NEED_BUILD" = true ]; then
    echo "🔨 Construction de l'image Docker avec l'utilisateur ${USER_NAME} (${USER_UID}:${USER_GID})..."
    docker build \
        -f "$DOCKERFILE_PATH" \
        --build-arg USER_NAME="${USER_NAME}" \
        --build-arg USER_UID="${USER_UID}" \
        --build-arg USER_GID="${USER_GID}" \
        -t "${IMAGE_NAME}" .
fi

# 4. Créer les volumes s'ils n'existent pas
for VOL in "${VOLUME_TARGET_NAME}" "${VOLUME_CARGO_NAME}" "${VOLUME_SESSIONS_NAME}" "${VOLUME_CLAUDE_NAME}"; do
    if ! docker volume inspect "${VOL}" >/dev/null 2>&1; then
        docker volume create "${VOL}" >/dev/null
    fi
done

# 5. Créer le réseau Docker s'il n'existe pas
if ! docker network inspect "${NETWORK_NAME}" >/dev/null 2>&1; then
    docker network create "${NETWORK_NAME}" >/dev/null
fi

# 6. Récupérer le chemin du socket Wayland
WAYLAND_SOCKET_PATH="${XDG_RUNTIME_DIR}/${WAYLAND_DISPLAY}"
CONTAINER_RUNTIME_DIR="/run/user/${USER_UID}"

echo "🚀 Lancement de Claude Code sous l'utilisateur ${USER_NAME}..."

# 7. Lancement propre avec l'utilisateur miroir
docker run --rm -it \
    --name "${CONTAINER_NAME}" \
    --device /dev/kfd \
    --device /dev/dri \
    --group-add video \
    --group-add "$(getent group render | cut -d: -f3)" \
    --user "${USER_UID}:${USER_GID}" \
    --memory="2g" \
    --cpus="2.0" \
    --net "${NETWORK_NAME}" \
    -p "127.0.0.1:${BACKEND_DEV_PORT}:${BACKEND_DEV_PORT}" \
    -p "127.0.0.1:${FRONTEND_DEV_PORT}:${FRONTEND_DEV_PORT}" \
    -e WAYLAND_DISPLAY="${WAYLAND_DISPLAY}" \
    -e XDG_RUNTIME_DIR="${CONTAINER_RUNTIME_DIR}" \
    -e CARGO_TARGET_DIR="/target" \
    -e CLAUDE_CONFIG_DIR="/home/${USER_NAME}/.claude" \
    -v "${WAYLAND_SOCKET_PATH}:${CONTAINER_RUNTIME_DIR}/${WAYLAND_DISPLAY}" \
    -v "$(pwd):/workspace:z" \
    -v "${VOLUME_TARGET_NAME}:/target" \
    -v "${VOLUME_CARGO_NAME}:/home/${USER_NAME}/.cargo" \
    -v "${VOLUME_SESSIONS_NAME}:/home/${USER_NAME}/.local" \
    -v "${VOLUME_CLAUDE_NAME}:/home/${USER_NAME}/.claude" \
    -w /workspace \
    "${IMAGE_NAME}" \
    claude
