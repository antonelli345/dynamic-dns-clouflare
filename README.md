# 🌐 Dynamic DNS Updater for Cloudflare

Mantém registros DNS do tipo **A** na Cloudflare apontando para o seu IP público atual. Útil para conexões residenciais com IP dinâmico.

## ✨ Como funciona

- Descobre o IP público consultando até 3 provedores (ipify, icanhazip, AWS), com validação de que é um IPv4 público.
- Quando o IP muda, atualiza **todos** os registros A configurados (inclusive nomes duplicados).
- Guarda o último IP em disco (escrita atômica) e só chama a API da Cloudflare quando algo muda.
- A cada `RECONCILE_INTERVAL` (1h por padrão) confere o DNS mesmo sem mudança de IP, corrigindo alterações feitas à mão no painel.
- Se algo falha, tenta de novo mais rápido (`RETRY_INTERVAL`).
- Opcional: health check periódico de URLs (qualquer resposta ≥ 400 ou erro de rede conta como falha e é registrado no log).
- Usa só IPv4, inclusive nos health checks, para um IPv6 com problema não atrasar as atualizações.
- Encerra de forma limpa com `SIGTERM`/`Ctrl+C`.

## ⚙️ Como usar

### 1. Instale as dependências

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure o `.env` (veja `.env.example`)

```dotenv
CF_API_TOKEN=seu_token
CF_ZONE_ID=sua_zone_id
CF_RECORDS=example.com,www.example.com
```

O token precisa da permissão **Zone → DNS → Edit** na zona. Os nomes antigos `API_TOKEN`, `ZONE_ID` e `DNS_RECORD_NAME` também são aceitos.

| Variável | Padrão | Descrição |
|---|---|---|
| `CF_API_TOKEN` | — | Token da API (obrigatória) |
| `CF_ZONE_ID` | — | ID da zona (obrigatória) |
| `CF_RECORDS` | — | Registros A, separados por vírgula (obrigatória) |
| `CF_TTL` | manter o atual | Se definido, aplica este TTL a **todos** os registros ao atualizar o IP |
| `CF_PROXIED` | manter o atual | Se definido (`true`/`false`), liga ou desliga o proxy de **todos** os registros ao atualizar o IP |
| `STATE_FILE` | `~/.local/state/cloudflare-ddns/last_ip.json` | Onde guardar o último IP |
| `CHECK_INTERVAL` | `120` | Segundos entre verificações |
| `RETRY_INTERVAL` | `30` | Segundos até nova tentativa após falha |
| `RECONCILE_INTERVAL` | `3600` | Segundos entre conferências forçadas do DNS (0 desativa) |
| `HEALTHCHECK_URLS` | — | URLs para health check, separadas por vírgula |
| `HEALTHCHECK_INTERVAL` | `300` | Segundos entre health checks |

> Os registros A precisam **já existir** na zona; o programa atualiza, não cria.

### 3. Execute

```bash
python -m src.main      # ou: python src/main.py
```

O programa roda continuamente enquanto o terminal estiver aberto. Para parar, use `Ctrl+C`.

> ⚠️ Rode o programa na mesma rede do servidor e **sem VPN**. Caso contrário, o DNS pode passar a apontar para o IP errado.

## 🐧 Rodar como serviço (Linux com systemd)

A pasta `systemd/` instala o programa como um serviço que inicia com o sistema, reinicia após falhas e roda com um usuário sem privilégios.

**Requisitos:** Linux com systemd, Python 3.10+ em `/usr/bin/python3` e o módulo `venv` (no Debian/Ubuntu, `sudo apt install python3-venv`).

> Não clone o repositório em `/opt/cloudflare-ddns`: essa é a pasta de instalação. Se o script antigo (`update_ddns.py`) estiver no `crontab`, remova a tarefa antes.

### Instalar

Com o `.env` preenchido (passo 2 acima), rode na raiz do repositório:

```bash
sudo ./systemd/install.sh
sudo journalctl -u cloudflare-ddns -f        # acompanhar os logs
```

Não é preciso criar o `.venv` antes: o instalador cria um ambiente próprio para o serviço.

O serviço usa **o mesmo `.env` do projeto**, por um link em `/etc/cloudflare-ddns.env`. O instalador verifica o arquivo e o protege para que só o dono e o root possam ler. O código é copiado para `/opt/cloudflare-ddns`, e o último IP é salvo em `/var/lib/cloudflare-ddns` (o serviço ignora `STATE_FILE`).

No `.env`, use `CHAVE=valor`, sem `export`, sem `${VAR}` e sem comentário na mesma linha. Se mover a pasta do projeto, rode o instalador de novo: o link aponta para o local antigo.

### Usar no dia a dia

```bash
systemctl status cloudflare-ddns             # ver o status
sudo systemctl restart cloudflare-ddns       # aplicar mudanças no .env
git pull --ff-only && sudo ./systemd/install.sh   # atualizar o programa
```

Se a pasta do projeto for do root (por exemplo, em `/opt`), use também `sudo git pull --ff-only`. Para o servidor continuar igual ao GitHub, não edite o código direto nele: publique as mudanças e atualize com os comandos acima. O `requirements.txt` fixa as versões das bibliotecas, e o instalador usa essas mesmas versões.

O serviço para de tentar após 5 inícios em 10 minutos, o que pode acontecer com um erro no `.env`. Depois de corrigir o problema, rode:

```bash
sudo systemctl reset-failed cloudflare-ddns
sudo systemctl restart cloudflare-ddns
```

### Remover

```bash
sudo ./systemd/uninstall.sh
```

Remove o serviço, o código instalado e o último IP salvo. O projeto e o `.env` são mantidos. O script não altera o DNS nem revoga o token na Cloudflare.

## 📌 Melhorias futuras

- [ ] Notificações (WhatsApp/Telegram) em caso de falha
- [ ] Logs rotativos
- [ ] Interface web leve de status
- [ ] Versão em Docker
- [ ] Suporte a IPv6 (registros AAAA)

## 📝 Licença

MIT.
