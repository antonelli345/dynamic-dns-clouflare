# 🌐 Dynamic DNS Updater for Cloudflare

Mantém registros DNS do tipo **A** na Cloudflare apontando para o seu IP público atual. Útil para conexões residenciais com IP dinâmico.

## ✨ Como funciona

- Descobre o IP público consultando até 3 provedores (ipify, icanhazip, AWS), com validação de que é um IPv4 público.
- Quando o IP muda, atualiza **todos** os registros A configurados (inclusive nomes duplicados).
- Guarda o último IP em disco (escrita atômica) e só chama a API da Cloudflare quando algo muda.
- A cada `RECONCILE_INTERVAL` (1h por padrão) confere o DNS mesmo sem mudança de IP, corrigindo alterações feitas à mão no painel.
- Se algo falha, tenta de novo mais rápido (`RETRY_INTERVAL`).
- Opcional: health check periódico de URLs (qualquer resposta ≥ 400 ou erro de rede conta como falha e é registrado no log).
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

O programa roda continuamente. Para deixá-lo em segundo plano no Linux, use um serviço `systemd` (`Restart=always`, `ExecStart=/caminho/.venv/bin/python -m src.main`, `WorkingDirectory=/caminho/do/projeto`).

## 📌 Melhorias futuras

- [ ] Notificações (WhatsApp/Telegram) em caso de falha
- [ ] Logs rotativos
- [ ] Interface web leve de status
- [ ] Versão em Docker
- [ ] Suporte a IPv6 (registros AAAA)

## 📝 Licença

MIT.
