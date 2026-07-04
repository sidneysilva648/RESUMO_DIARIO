# Prompt — Login automático no SAP (SAP GUI Scripting + Python)

> Use este prompt em uma nova conversa do Claude (ou qualquer LLM) para gerar **somente a etapa de login** da automação RESUMO_DIARIO.
> A extração de dados (transações, telas, exportação) será escrita pelo Sidney à parte.

> **Ambiente Bemol = SSO.** A autenticação vem do Windows/AD; o robô NÃO preenche usuário e senha.
> O equivalente UI é: SAP Logon 770 → `Conexões` → `1. BEMOL-SSO` → `ECC-SSO` → duplo-clique em **`PRD-SSO [SAPPRD]`**.
> Programaticamente isso é `application.OpenConnection("PRD-SSO", True)`.

---

## PROMPT (copie a partir daqui)

Você é um desenvolvedor sênior em automação RPA com SAP GUI. Preciso que você escreva um **módulo Python** chamado `sap_login.py` responsável **apenas** por abrir o SAP Logon, conectar a um ambiente, autenticar o usuário e devolver o objeto de sessão pronto para uso por outros scripts da automação RESUMO_DIARIO.

### Requisitos técnicos
- Linguagem: **Python 3.10+** rodando no Windows.
- Biblioteca: **`pywin32`** (`win32com.client`) para acessar a API de scripting do SAP GUI.
- Pré-requisitos no ambiente (apenas documentar em comentário no topo do arquivo, não instalar):
  - SAP GUI for Windows instalado.
  - **Scripting habilitado** no servidor (`sapgui/user_scripting = TRUE`) e no cliente (Opções → Acessibilidade e Scripting → Scripting → "Habilitar scripting" marcado, e "Notificar quando um script anexar a um SAP GUI" **desmarcado**).
- O caminho padrão do executável do SAP Logon deve ser configurável; por padrão usar `C:\Program Files (x86)\SAP\FrontEnd\SAPgui\saplogon.exe`.

### Parâmetros de entrada (via variáveis de ambiente OU argumentos da função)
- `SAP_CONNECTION_NAME` — nome da conexão como aparece no SAP Logon (ex.: `"PRD - Bemol Produção"`).
- `SAP_CLIENT` — mandante (ex.: `"400"`).
- `SAP_USER` — usuário.
- `SAP_PASSWORD` — senha.
- `SAP_LANGUAGE` — idioma (padrão `"PT"`).

> Importante: **nunca** logar usuário/senha em console ou arquivos. Ler preferencialmente de variáveis de ambiente ou de um `.env` carregado com `python-dotenv` (mencionar como opção em comentário).

### Comportamento esperado
1. Verificar se o `saplogon.exe` já está em execução; se não estiver, abrir o processo e aguardar até 30 segundos pela disponibilidade do objeto COM `SAPGUI`.
2. Obter `application = SapGuiAuto.GetScriptingEngine`.
3. Procurar uma conexão já aberta com o `SAP_CONNECTION_NAME`; se existir, reaproveitar. Se não, abrir uma nova com `application.OpenConnection(SAP_CONNECTION_NAME, True)`.
4. Pegar a primeira sessão da conexão (`connection.Children(0)`).
5. Preencher na tela inicial:
   - `wnd[0]/usr/txtRSYST-MANDT` = `SAP_CLIENT`
   - `wnd[0]/usr/txtRSYST-BNAME` = `SAP_USER`
   - `wnd[0]/usr/pwdRSYST-BCODE` = `SAP_PASSWORD`
   - `wnd[0]/usr/txtRSYST-LANGU` = `SAP_LANGUAGE`
6. Disparar `Enter` (`session.findById("wnd[0]").sendVKey(0)`).
7. Tratar pop-ups comuns após login:
   - **Múltiplos logons**: marcar "Continuar com este logon e encerrar os outros logons na mesma máquina" e confirmar.
   - **Aviso de copyright / informações do sistema**: fechar.
   - **Senha expirada**: levantar exceção customizada `SapPasswordExpiredError` (não tentar trocar).
8. Validar se o login deu certo: checar se a barra de status (`wnd[0]/sbar`) **não** contém mensagem de erro (`MessageType == "E"`); se contiver, levantar `SapLoginError` com o texto da mensagem.
9. Retornar a tupla `(session, connection, application)` para o chamador.

### Estrutura de código pedida
- Funções pequenas e nomeadas em PT-BR no docstring, mas **em inglês no identificador** (padrão do projeto):
  - `def ensure_sap_logon_running(saplogon_path: str, timeout: int = 30) -> None`
  - `def get_scripting_engine(timeout: int = 30)`
  - `def open_or_reuse_connection(application, connection_name: str)`
  - `def authenticate(session, client: str, user: str, password: str, language: str = "PT") -> None`
  - `def handle_post_login_popups(session) -> None`
  - `def login(...) -> tuple[Session, Connection, Application]` (função pública principal)
- **Exceções customizadas**:
  - `SapLoginError(Exception)`
  - `SapPasswordExpiredError(SapLoginError)`
  - `SapConnectionError(SapLoginError)`
- **Logging** com módulo `logging` (nível INFO por padrão), sem expor credenciais.
- Bloco `if __name__ == "__main__":` que faz login de teste lendo variáveis de ambiente e imprime "Login OK em <conexão> como <usuário>" — nada além disso.

### Requisitos não-funcionais
- Código limpo, type hints completos, docstrings em PT-BR.
- Sem dependências além de `pywin32` (e opcionalmente `python-dotenv`).
- Tolerante a re-execução: se já houver sessão aberta com o mesmo usuário/mandante, reaproveitar em vez de duplicar.
- Compatível com ser **importado** por outro script (ex.: `extracao_montagens.py`) que vai apenas chamar `session, _, _ = login()` e seguir com as transações.

### Entregue
1. O arquivo `sap_login.py` completo.
2. Um pequeno `README` em comentário no topo explicando como habilitar o scripting no SAP GUI e como definir as variáveis de ambiente no Windows (`setx`).
3. Um exemplo mínimo de uso em outro script (`exemplo_uso.py`) com 5–10 linhas.

Não escreva nada além desses três blocos. Não invente transações nem extração de dados — isso será feito em módulo separado.

---

## Variáveis de ambiente sugeridas (Windows PowerShell)

```powershell
setx SAP_CONNECTION_NAME "PRD - Bemol Produção"
setx SAP_CLIENT "400"
setx SAP_USER "SEU_USUARIO"
setx SAP_PASSWORD "SUA_SENHA"
setx SAP_LANGUAGE "PT"
```

> Depois de rodar `setx`, **feche e reabra** o terminal/IDE para as variáveis ficarem visíveis.

---

## Checklist antes de usar

- [ ] SAP GUI for Windows instalado e atualizado.
- [ ] Conexão criada no SAP Logon com o **mesmo nome** que será passado em `SAP_CONNECTION_NAME`.
- [ ] Scripting habilitado no servidor (com a TI) e no cliente.
- [ ] `pip install pywin32` (e opcional `python-dotenv`).
- [ ] Variáveis de ambiente configuradas.
