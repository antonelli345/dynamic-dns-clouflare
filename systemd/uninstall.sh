#!/usr/bin/env bash
# Para o serviço e remove tudo o que o install.sh instalou, além do último IP salvo.
# Uso, na raiz do repositório: sudo ./systemd/uninstall.sh
#
# Mantém o projeto e o .env. Não altera o DNS nem revoga o token na Cloudflare.
set -euo pipefail

NAME=cloudflare-ddns
APP_DIR=/opt/$NAME
ENV_LINK=/etc/$NAME.env
UNIT=/etc/systemd/system/$NAME.service
SYSTEMD_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)

die() { echo "ERRO: $*" >&2; exit 1; }

# --- Verificações ---
[[ $# -eq 0 ]] || die "este script não aceita opções; uso: sudo $0"
[[ $EUID -eq 0 ]] || die "rode com sudo"
[[ -d /run/systemd/system ]] || die "este sistema não foi iniciado com systemd"
# Evita apagar um repositório clonado na pasta de instalação.
case "$SYSTEMD_DIR/" in
    "$(readlink -m -- "$APP_DIR")"/*)
        die "este script está em $APP_DIR, que seria apagada; mova o repositório antes" ;;
esac
[[ ! -e $APP_DIR/.git ]] || die "$APP_DIR é um repositório git; mova-o antes de continuar"

# --- Remoção ---
# Só apaga os arquivos depois de confirmar que o serviço parou.
systemctl stop "$NAME" 2>/dev/null || true
case "$(systemctl show -p ActiveState --value "$NAME")" in
    inactive | failed) ;;
    *) die "não foi possível parar o serviço; nada foi removido" ;;
esac
systemctl disable "$NAME" 2>/dev/null || true
rm -f "$UNIT"
systemctl daemon-reload
systemctl reset-failed "$NAME" 2>/dev/null || true
rm -rf "$APP_DIR"
# Apaga só o link, nunca o .env do projeto.
[[ ! -L $ENV_LINK ]] || rm -f "$ENV_LINK"
# Com DynamicUser, /var/lib/NOME é um link para /var/lib/private/NOME.
rm -rf "/var/lib/$NAME" "/var/lib/private/$NAME"

echo "Serviço removido. O projeto e o .env foram mantidos."
echo "Se não for mais usar o token, apague-o no painel da Cloudflare."
