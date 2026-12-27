# Garmin Coach (Antigravity Remote Agents)

Repositório pessoal para conversar com seus dados do **Garmin Connect** pelo **Antigravity Mobile** usando **Remote Agents** (100% na nuvem, sem precisar manter o PC ligado).

## Estrutura
- `scripts/garmin_cli.py` — CLI em Python (`garminconnect`) para consultar treinos, potência, zonas de FC/potência, Training Load, sono, HRV, FC de repouso e Body Battery, além de criar, editar, agendar e enviar treinos estruturados para o dispositivo Garmin direto nos **Remote Agents**.
- `requirements.txt` & `.agents/environment.json` — instalam as dependências automaticamente em toda nova conversa remota.
- `.agents/skills/garmin-coach/SKILL.md` — ensina o agente a usar todos os comandos de leitura e escrita do CLI automaticamente.
- `GEMINI.md` — instruções para o agente analisar seus treinos, potência, zonas, sono e HRV em português (e sempre pedir confirmação antes de criar/alterar qualquer dado no Garmin).
- `.agents/mcp_config.json` — configuração opcional do servidor MCP (`https://missingmcp.com/garmin/mcp`) para uso local no Antigravity App / CLI.

## Como usar no celular sem PC ligado (Remote Agents)
1. Conecte este repositório em um projeto **Remote** no **Antigravity** (Web, App ou Mobile).
2. Salve suas credenciais do Garmin Connect nas **Variáveis de ambiente** do projeto (em *Project Settings > Environment > Environment variables*, ou pelo cartão seguro exibido no chat):
   - `GARMIN_EMAIL` — e-mail da sua conta Garmin Connect
   - `GARMIN_PASSWORD` — senha da sua conta Garmin Connect
   - *(Opcional)* `GARMINTOKENS` — token JSON/base64 salvo caso prefira não autenticar por senha
   - *(Opcional)* `GARMIN_TZ` — fuso horário (padrão: `America/Sao_Paulo`)
3. Inicie qualquer conversa pelo **Antigravity Mobile** e pergunte ou peça, por exemplo:
   - *"Como foi meu treino de ontem?"*
   - *"Como está minha recuperação hoje (sono, HRV e FC de repouso)?"*
   - *"Crie um treino de rolo Z2 de 45 min, agende para amanhã e envie para o meu Forerunner"*
   - *"Altere o treino agendado de quarta para 3x10 min em Sweet Spot"*

> **2FA/MFA:** Se sua conta Garmin tiver verificação em duas etapas ativada, o agente vai pedir o código enviado pelo Garmin e concluir o login na sessão.
