# Garmin Coach (Antigravity Remote Agents)

Repositório pessoal para conversar com seus dados do **Garmin Connect** pelo **Antigravity Mobile** usando **Remote Agents** (sem precisar manter o PC ligado).

## Estrutura
- `.agents/mcp_config.json` — configura o servidor MCP remoto do Garmin (`https://missingmcp.com/garmin/mcp`).
- `GEMINI.md` — instruções para o agente analisar seus treinos, potência, zonas, sono e HRV em português.

## Como subir para o GitHub e usar no celular
1. Crie um repositório **privado** no GitHub (por exemplo, `garmin-coach`).
2. Conecte este diretório local ao repositório remoto e faça o push:
   ```powershell
   git remote add origin https://github.com/SEU_USUARIO/garmin-coach.git
   git push -u origin main
   ```
3. No **Antigravity** (Web ou app Mobile), conecte sua conta do GitHub e selecione o repositório `garmin-coach` ao iniciar um **Remote Agent**.
4. Na primeira chamada ao Garmin, autorize o login OAuth quando solicitado.
