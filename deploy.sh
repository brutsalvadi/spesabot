#!/usr/bin/env bash
#
# Deploy del bot SpesaBot su user@yourserver
#
# Uso:
#   ./deploy.sh          # Sincronizza codice e riavvia il bot
#   ./deploy.sh --setup  # Setup iniziale (installa uv, service systemd, .env)
#

set -euo pipefail

REMOTE="user@yourserver"
REMOTE_DIR="/home/user/src/spesabot"
LOCAL_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE_NAME="spesabot"

# Prefisso PATH per SSH non-interattiva (uv si installa in ~/.local/bin)
REMOTE_PATH="export PATH=\$HOME/.local/bin:\$PATH"

# Colori
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}==>${NC} $1"; }
warn() { echo -e "${YELLOW}==>${NC} $1"; }

# ─── Setup iniziale (una tantum) ─────────────────────────────────────────────
setup() {
    log "Setup iniziale su ${REMOTE}..."

    # Crea directory
    ssh "$REMOTE" "mkdir -p ${REMOTE_DIR}"

    # Installa uv se non presente
    log "Verifico uv..."
    ssh "$REMOTE" "${REMOTE_PATH} && command -v uv >/dev/null 2>&1 || { echo 'Installo uv...'; curl -LsSf https://astral.sh/uv/install.sh | sh; }"

    # Sincronizza codice
    do_sync

    # Crea .env se non esiste
    ssh "$REMOTE" "test -f ${REMOTE_DIR}/.env || { echo 'TELEGRAM_BOT_TOKEN=INSERISCI_IL_TOKEN_QUI' > ${REMOTE_DIR}/.env; echo 'Creato .env - MODIFICA IL TOKEN!'; }"

    # Installa dipendenze
    log "Installo dipendenze Python..."
    ssh "$REMOTE" "${REMOTE_PATH} && cd ${REMOTE_DIR} && uv sync"

    # Installa service systemd
    log "Installo service systemd..."
    ssh "$REMOTE" "sudo cp ${REMOTE_DIR}/deploy/${SERVICE_NAME}.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable ${SERVICE_NAME}"

    log "Setup completato!"
    warn "Ricordati di:"
    warn "  1. Editare il token: ssh ${REMOTE} 'nano ${REMOTE_DIR}/.env'"
    warn "  2. Avviare il bot: ssh ${REMOTE} 'sudo systemctl start ${SERVICE_NAME}'"
    warn ""
    warn "Poi usa semplicemente: ./deploy.sh"
}

# ─── Sincronizzazione file ───────────────────────────────────────────────────
do_sync() {
    log "Sincronizzo codice..."
    rsync -avz --delete \
        --exclude '.venv/' \
        --exclude 'venv/' \
        --exclude '__pycache__/' \
        --exclude '.env' \
        --exclude '*.db' \
        --exclude '.git/' \
        --exclude '*.pyc' \
        --exclude '*.egg-info/' \
        "${LOCAL_DIR}/" "${REMOTE}:${REMOTE_DIR}/"
}

# ─── Deploy standard ─────────────────────────────────────────────────────────
deploy() {
    do_sync

    log "Riavvio il bot..."
    ssh "$REMOTE" "${REMOTE_PATH} && cd ${REMOTE_DIR} && uv sync --quiet && sudo systemctl restart ${SERVICE_NAME}"

    # Aspetta un attimo e verifica lo stato
    sleep 2
    log "Stato del servizio:"
    ssh "$REMOTE" "sudo systemctl status ${SERVICE_NAME} --no-pager -l" || true

    log "Deploy completato!"
}

# ─── Main ─────────────────────────────────────────────────────────────────────
case "${1:-}" in
    --setup)
        setup
        ;;
    *)
        deploy
        ;;
esac
