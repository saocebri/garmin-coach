---
name: garmin-coach
description: Consulta treinos, potência, zonas de FC/potência, carga de treino, sono, HRV e recuperação diretamente no Garmin Connect via scripts/garmin_cli.py em sessões de Remote Agents (nuvem/mobile).
---

# Garmin Coach (Remote Agents CLI)

Use esta skill sempre que o usuário perguntar sobre treinos, atividades, métricas de ciclismo, carga de treino, sono, HRV, FC de repouso, Body Battery ou prontidão no Garmin Connect e as ferramentas MCP `garmin` não estiverem disponíveis.

## Como consultar

Execute os comandos a partir da raiz do repositório:

- **Treino de ontem (análise completa com zonas de FC/potência, splits, FTP e Body Battery):**
  ```bash
  python3 scripts/garmin_cli.py activity --yesterday
  ```
- **Treino mais recente:**
  ```bash
  python3 scripts/garmin_cli.py activity --latest
  ```
- **Listar atividades recentes:**
  ```bash
  python3 scripts/garmin_cli.py activities --days 7
  python3 scripts/garmin_cli.py activities --date YYYY-MM-DD --detailed
  ```
- **Detalhes de uma atividade específica:**
  ```bash
  python3 scripts/garmin_cli.py activity <ACTIVITY_ID>
  ```
- **Recuperação (sono, HRV noturno e 7 dias, FC de repouso, Body Battery e prontidão):**
  ```bash
  python3 scripts/garmin_cli.py recovery
  python3 scripts/garmin_cli.py recovery --date YYYY-MM-DD
  ```
- **Verificar conexão / perfil / FTP:**
  ```bash
  python3 scripts/garmin_cli.py status
  ```

## Autenticação e Credenciais

- O script usa (nesta ordem): `GARMINTOKENS`, cache local de sessão (`~/.garmin_coach_tokens.json`), ou `GARMIN_EMAIL` + `GARMIN_PASSWORD`.
- **Nunca** peça ao usuário para digitar senha ou token em texto puro no chat. Se faltarem credenciais, emita cartões `<credential-card kind="raw_secret" ...>` para `GARMIN_EMAIL` e `GARMIN_PASSWORD` (ou `GARMINTOKENS` se preferir token pré-gerado).
- Se o comando retornar saída com `"status": "needs_mfa"` (código de saída `2`), peça ao usuário o código 2FA/MFA enviado pelo Garmin e finalize com:
  ```bash
  python3 scripts/garmin_cli.py mfa <CODIGO>
  ```
- Nunca imprima ou registre `GARMIN_PASSWORD` ou `GARMINTOKENS` no chat ou em logs.
- O fuso horário padrão para calcular "hoje" e "ontem" é `America/Sao_Paulo` (ajustável via `GARMIN_TZ`).
