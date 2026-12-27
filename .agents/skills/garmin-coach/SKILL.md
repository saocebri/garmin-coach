---
name: garmin-coach
description: Consulta e gerencia treinos estruturados, agenda, atividades, potência, zonas de FC/potência, carga de treino, sono, HRV e recuperação diretamente no Garmin Connect via scripts/garmin_cli.py em sessões de Remote Agents (nuvem/mobile).
---

# Garmin Coach (Remote Agents CLI)

Use esta skill sempre que o usuário pedir para consultar ou gerenciar treinos, agenda, atividades, métricas de ciclismo, carga de treino, sono, HRV, FC de repouso, Body Battery ou prontidão no Garmin Connect e as ferramentas MCP `garmin` não estiverem disponíveis.

## Como consultar (leitura)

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
- **Treinos estruturados na biblioteca, agenda e dispositivos:**
  ```bash
  python3 scripts/garmin_cli.py workouts --limit 20 --sport cycling
  python3 scripts/garmin_cli.py workout <WORKOUT_ID>
  python3 scripts/garmin_cli.py schedule --days 14
  python3 scripts/garmin_cli.py devices
  ```
- **Verificar conexão / perfil / FTP:**
  ```bash
  python3 scripts/garmin_cli.py status
  ```

## Como criar, editar, agendar e enviar treinos (escrita)

> **REGRA OBRIGATÓRIA DE SEGURANÇA:** Antes de executar qualquer comando de escrita abaixo (`workout-create`, `workout-update`, `workout-delete`, `workout-schedule`, `workout-reschedule`, `workout-unschedule`, `workout-push`, `activity-update`), apresente ao usuário um resumo claro do que será feito (nome, blocos, duração, alvos de potência/FC, data ou campos alterados) e aguarde **confirmação explícita**. Você pode usar `--dry-run` antes para validar o payload sem alterar nada no Garmin.

- **Criar e subir um novo treino estruturado (opcionalmente já agendando e enviando ao dispositivo):**
  ```bash
  python3 scripts/garmin_cli.py workout-create --spec - --schedule YYYY-MM-DD --push <<'JSON'
  {
    "name": "Rolo - Sweet Spot 2x12",
    "sport": "cycling",
    "description": "Aquecimento 10min, 2x12min a 88-93% FTP com 4min rec, desaquecimento 8min.",
    "steps": [
      {"type": "warmup", "duration_min": 10, "target": {"type": "power_pct", "min": 50, "max": 65}},
      {
        "type": "repeat",
        "iterations": 2,
        "steps": [
          {"type": "interval", "duration_min": 12, "target": {"type": "power_pct", "min": 88, "max": 93}},
          {"type": "recovery", "duration_min": 4, "target": {"type": "power_pct", "min": 50, "max": 60}}
        ]
      },
      {"type": "cooldown", "duration_min": 8, "target": {"type": "power_pct", "min": 45, "max": 58}}
    ]
  }
  JSON
  ```
  - **Alvos suportados em `target` (e opcionalmente `secondary_target`):**
    - `{"type": "power_pct", "min": 85, "max": 92}` (% do FTP do Garmin — ideal para rolo/ERG)
    - `{"type": "power_watts", "min": 170, "max": 190}` (watts absolutos)
    - `{"type": "power_zone", "zone": 2}` (zona de potência)
    - `{"type": "hr_bpm", "min": 130, "max": 145}` (FC em bpm)
    - `{"type": "hr_zone", "zone": 2}` (zona de FC)
    - `{"type": "cadence", "min": 85, "max": 95}` (cadência em rpm)
    - `{"type": "no_target"}` (livre)
  - **Condições de término por passo:** `duration_min`, `duration_sec`, `distance_km`, `distance_m` ou omitir para `lap_button`.
  - **Tipos de passo:** `warmup`, `interval`, `recovery`, `rest`, `cooldown`, `other`, `repeat`.
- **Alterar um treino estruturado existente (nome/descrição ou estrutura completa via `--spec`):**
  ```bash
  python3 scripts/garmin_cli.py workout-update <WORKOUT_ID> --name "Novo Nome" --description "Nova descrição"
  python3 scripts/garmin_cli.py workout-update <WORKOUT_ID> --spec treino.json
  ```
- **Agendar, reagendar ou desagendar treino no calendário:**
  ```bash
  python3 scripts/garmin_cli.py workout-schedule <WORKOUT_ID> --date YYYY-MM-DD --push
  python3 scripts/garmin_cli.py workout-reschedule <SCHEDULED_WORKOUT_ID> --date YYYY-MM-DD
  python3 scripts/garmin_cli.py workout-unschedule <SCHEDULED_WORKOUT_ID>
  ```
- **Enviar treino(s) para o dispositivo (ex.: Forerunner 965):**
  ```bash
  python3 scripts/garmin_cli.py workout-push <WORKOUT_ID>
  python3 scripts/garmin_cli.py workout-push --all-scheduled
  ```
- **Apagar um treino da biblioteca:**
  ```bash
  python3 scripts/garmin_cli.py workout-delete <WORKOUT_ID>
  ```
- **Editar título, descrição ou favorito de uma atividade já realizada:**
  ```bash
  python3 scripts/garmin_cli.py activity-update <ACTIVITY_ID> --name "Novo título" --description "Notas do treino"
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
