# Garmin Coach (Antigravity Remote Agents)

Repositório pessoal para conversar com seus dados do **Garmin Connect** pelo **Antigravity Mobile** usando **Remote Agents** (100% na nuvem, sem precisar manter o PC ligado).

## Estrutura
- `scripts/garmin_cli.py` — CLI somente leitura em Python (`garminconnect`) para consultar treinos, potência, zonas de FC/potência, Training Load, sono, HRV, FC de repouso e Body Battery direto nos **Remote Agents**.
- `requirements.txt` & `.agents/environment.json` — instalam as dependências automaticamente em toda nova conversa remota.
- `.agents/skills/garmin-coach/SKILL.md` — ensina o agente a usar o CLI automaticamente.
- `GEMINI.md` — instruções para o agente analisar seus treinos, potência, zonas, sono e HRV em português.
- `.agents/mcp_config.json` — configuração opcional do servidor MCP (`https://missingmcp.com/garmin/mcp`) para uso local no Antigravity App / CLI.

## Como usar no celular sem PC ligado (Remote Agents)
1. Conecte este repositório em um projeto **Remote** no **Antigravity** (Web, App ou Mobile).
2. Salve suas credenciais do Garmin Connect nas **Variáveis de ambiente** do projeto (em *Project Settings > Environment > Environment variables*, ou pelo cartão seguro exibido no chat):
   - `GARMIN_EMAIL` — e-mail da sua conta Garmin Connect
   - `GARMIN_PASSWORD` — senha da sua conta Garmin Connect
   - *(Opcional)* `GARMINTOKENS` — token JSON/base64 salvo caso prefira não autenticar por senha
   - *(Opcional)* `GARMIN_TZ` — fuso horário (padrão: `America/Sao_Paulo`)
3. Inicie qualquer conversa pelo **Antigravity Mobile** e pergunte, por exemplo:
   - *"Como foi meu treino de ontem?"*
   - *"Como está minha recuperação hoje (sono, HRV e FC de repouso)?"*
   - *"Resumo dos meus treinos dos últimos 7 dias"*

> **2FA/MFA:** Se sua conta Garmin tiver verificação em duas etapas ativada, o agente vai pedir o código enviado pelo Garmin e concluir o login na sessão.
