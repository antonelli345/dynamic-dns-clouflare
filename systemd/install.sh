#!/usr/bin/env bash
# Instala ou atualiza o serviço no Linux com systemd.
# Uso, na raiz do repositório: sudo ./systemd/install.sh
#
# Usa o .env da raiz do projeto, sem copiá-lo. Rode de novo para atualizar o
# código ou se mudar o repositório de lugar.
#   /opt/cloudflare-ddns       código e ambiente virtual
#   /etc/cloudflare-ddns.env   link para o .env do projeto
#   /var/lib/cloudflare-ddns   último IP (criado pelo systemd)
set -euo pipefail
umask 022

NAME=cloudflare-ddns
APP_DIR=/opt/$NAME
ENV_LINK=/etc/$NAME.env
UNIT=/etc/systemd/system/$NAME.service
# Python do sistema: o serviço não tem acesso a versões instaladas em /home (ex.: pyenv).
PYTHON=/usr/bin/python3
SYSTEMD_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
REPO_DIR=$(dirname -- "$SYSTEMD_DIR")
ENV_FILE=$REPO_DIR/.env

die() { echo "ERRO: $*" >&2; exit 1; }
warn() { echo "AVISO: $*" >&2; }

# Verdadeiro se alguma das variáveis ("A|B") tem valor no .env.
has_value() {
    grep -Eq "^[[:space:]]*($1)[[:space:]]*=[[:space:]]*[\"']?[^[:space:]\"']" "$ENV_FILE"
}

# --- Verificações (nada é alterado até aqui terminar) ---
[[ $EUID -eq 0 ]] || die "rode com sudo"
[[ -d /run/systemd/system ]] || die "este sistema não foi iniciado com systemd"
[[ -f $REPO_DIR/src/main.py && -f $REPO_DIR/requirements.txt ]] ||
    die "a pasta systemd/ precisa estar na raiz do repositório"
# Sem isto, a cópia abaixo apagaria o próprio código-fonte.
case "$REPO_DIR/" in
    "$(readlink -m -- "$APP_DIR")"/*)
        die "o repositório não pode ficar em $APP_DIR; mova-o (ex.: para sua pasta pessoal)" ;;
esac
[[ -x $PYTHON ]] || die "$PYTHON não encontrado"
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 10))' ||
    die "o projeto exige Python 3.10 ou mais novo"
"$PYTHON" -c 'import venv, ensurepip' 2>/dev/null ||
    die "módulo venv ausente (Debian/Ubuntu: apt install python3-venv)"

[[ ! -e $ENV_LINK || -L $ENV_LINK ]] ||
    die "$ENV_LINK já existe e não é um link; mova ou apague o arquivo antes"

[[ -f $ENV_FILE ]] ||
    die "$ENV_FILE não existe; na raiz do projeto, rode: cp .env.example .env (e preencha)"
# O systemd não aceita tudo que o python-dotenv aceita: ignora linhas com "export",
# inclui no valor os comentários da mesma linha e não expande ${VAR}.
# Mostra só o número da linha e o nome da variável, nunca o valor.
bad_lines=$(grep -nE '^[[:space:]]*(export[[:space:]]|[A-Za-z_][A-Za-z0-9_]*[[:space:]]*=.*([[:space:]]#|\$\{))' \
    "$ENV_FILE" | cut -d= -f1 || true)
[[ -z $bad_lines ]] ||
    die "corrija estas linhas do .env (sem export, comentário na mesma linha ou \${VAR}):"$'\n'"$bad_lines"
# Os nomes antigos das variáveis também são aceitos.
for names in 'CF_API_TOKEN|API_TOKEN' 'CF_ZONE_ID|ZONE_ID' 'CF_RECORDS|DNS_RECORD_NAME'; do
    has_value "$names" || die "preencha ${names%%|*} em $ENV_FILE"
done

# O script antigo pode disputar o DNS com o serviço. Apenas avisa, sem mudar o crontab.
for user in root "${SUDO_USER:-}"; do
    [[ -n $user ]] || continue
    if crontab -u "$user" -l 2>/dev/null | grep -E '^[^#]*update_d?dns\.py' >/dev/null; then
        warn "o script antigo está no crontab de $user; remova-o com: sudo crontab -u $user -e"
    fi
done

# --- Instalação ---
# As dependências vêm antes do código: se o pip falhar, o código instalado não muda.
echo "==> Preparando o ambiente virtual"
install -d -m 755 "$APP_DIR"
# Recria o ambiente se ele não funcionar (ex.: após atualizar o Python do sistema).
if ! "$APP_DIR/.venv/bin/python" -m pip --version >/dev/null 2>&1; then
    "$PYTHON" -m venv --clear "$APP_DIR/.venv"
fi
"$APP_DIR/.venv/bin/python" -m pip install --quiet -r "$REPO_DIR/requirements.txt"

echo "==> Copiando o código para $APP_DIR"
install -d -m 755 "$APP_DIR/src"
# Remove os arquivos antigos para não sobrarem módulos excluídos do projeto.
rm -rf "$APP_DIR/src/__pycache__"
rm -f "$APP_DIR"/src/*.py
install -m 644 "$REPO_DIR"/src/*.py "$APP_DIR/src/"
install -m 644 "$REPO_DIR/requirements.txt" "$APP_DIR/"
# O usuário do serviço precisa ler o código, mas não alterá-lo.
chmod -R u=rwX,go=rX "$APP_DIR"

echo "==> Configurando o serviço"
# Protege o token: só o dono do .env (e o root) pode ler ou alterar o arquivo.
chmod 600 "$ENV_FILE"
ln -sfn -- "$ENV_FILE" "$ENV_LINK"
install -m 644 "$SYSTEMD_DIR/$NAME.service" "$UNIT"
systemctl daemon-reload

echo "==> Iniciando o serviço"
systemctl enable "$NAME"
# Zera o limite de tentativas, caso o serviço tenha falhado antes.
systemctl reset-failed "$NAME" 2>/dev/null || true
systemctl restart "$NAME"
# Dá tempo para um erro de configuração aparecer.
sleep 5
journalctl -u "$NAME" -n 15 --no-pager || true
systemctl is-active --quiet "$NAME" ||
    die "o serviço não está ativo; veja: sudo journalctl -u $NAME -n 50"

cat <<MSG

Serviço ativo. Isso não garante acesso à Cloudflare: procure nos logs
"já aponta para" ou "atualizado", sem erros:
  sudo journalctl -u $NAME -f
MSG
