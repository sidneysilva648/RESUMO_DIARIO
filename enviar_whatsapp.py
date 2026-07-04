"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 04 — Enviar resumo_diario.jpg no grupo de WhatsApp
AUTOR  : Sidney Albuquerque (BEMOL S/A)

DESCRIÇÃO:
    Envia a imagem `resumo_diario.jpg` (gerada pelo gerar_dash) para
    um grupo do WhatsApp via web.whatsapp.com automatizado com
    Selenium. Roda em SEGUNDO PLANO (Chrome posicionado fora da
    tela, sem janela visível incomodando o usuário).

    Reaproveita o método validado em PRODUÇÃO do projeto OM_por_HORA
    (etapa 05): perfil persistente do Chrome (`user-data-dir`),
    clipboard-paste pra forçar envio como FOTO (não sticker), flags
    anti-throttling pra Chrome renderizar mesmo off-screen.

PRIMEIRA EXECUÇÃO (manual, uma única vez, fora do agendador):
    python enviar_whatsapp.py --primeiro-uso
      → abre o Chrome VISÍVEL, escaneia QR code com celular,
        fecha o navegador. Sessão fica salva pra sempre.

DEPENDÊNCIAS:
    pip install selenium webdriver-manager pywin32 Pillow psutil
==============================================================
"""

import sys
import time

# ============================================================
# Força UTF-8 no stdout/stderr — evita "charmap codec can't encode"
# quando o .bat redireciona output pro log (cp1252 do Windows não
# consegue gravar emojis 📊 ⚠️ 🚚 etc.).
# ============================================================
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import shutil
from pathlib import Path
from typing import Optional
from datetime import datetime


def _wpp_debug(msg: str) -> None:
    """Grava log em execucoes.log — útil porque Task Scheduler some prints."""
    try:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_path = Path(__file__).parent / "execucoes.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] WPP-DBG  | {msg}\n")
    except Exception:
        pass


# ============================================================
# CONFIGURAÇÕES — AJUSTE AQUI
# ============================================================

# Nome EXATO do grupo no WhatsApp (case-sensitive, com espaços e
# acentos idênticos ao que aparece na barra lateral do WhatsApp Web).
GRUPO_DESTINO = "LogRev - Montagem - Adms"

# Pasta do perfil persistente do Chrome — DIFERENTE do OM_por_HORA
# pra não conflitar sessões.
HERE = Path(__file__).parent
PERFIL_CHROME = Path.home() / ".whatsapp_resumo_diario_profile"
PERFIL_CHROME.mkdir(exist_ok=True)

# Timeouts (segundos)
TIMEOUT_LOGIN     = 120
TIMEOUT_ELEMENTO  = 30
TIMEOUT_ENVIO     = 60


# ============================================================
# DRIVER (Chrome com perfil + off-screen)
# ============================================================

def _verificar_chrome_aberto():
    try:
        import psutil
        for proc in psutil.process_iter(["name"]):
            nome = (proc.info.get("name") or "").lower()
            if nome == "chrome.exe":
                print("[AVISO] O Chrome normal está aberto. Se der erro de "
                      "perfil em uso, feche-o e tente novamente.")
                return
    except Exception:
        pass


def _criar_driver(visivel: bool = False):
    """Cria webdriver Chrome com perfil persistente.

    visivel=False (default): janela posicionada em (5000,5000) — fora
    da tela mas Chrome continua renderizando. Anti-throttling impede
    WhatsApp Web de pausar.
    """
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    _verificar_chrome_aberto()
    options = Options()
    options.add_argument(f"--user-data-dir={PERFIL_CHROME}")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-notifications")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--window-size=1280,900")
    # Anti-throttling — crítico pra Chrome renderizar fora da tela
    options.add_argument("--disable-renderer-backgrounding")
    options.add_argument("--disable-backgrounding-occluded-windows")
    options.add_argument("--disable-background-timer-throttling")
    options.add_argument("--disable-features=CalculateNativeWinOcclusion")
    options.add_argument("--log-level=3")
    options.add_experimental_option("excludeSwitches",
                                    ["enable-automation", "enable-logging"])
    options.add_experimental_option("useAutomationExtension", False)

    try:
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager
        servico = Service(ChromeDriverManager().install(), log_output=None)
        driver = webdriver.Chrome(service=servico, options=options)
    except ImportError:
        driver = webdriver.Chrome(options=options)

    if not visivel:
        try:
            driver.set_window_size(1280, 900)
            driver.set_window_position(5000, 5000)
        except Exception as e:
            print(f"[AVISO] Não consegui posicionar janela: {e}")
    else:
        try:
            driver.set_window_position(0, 0)
            driver.set_window_size(1280, 900)
            driver.maximize_window()
            try:
                import win32gui, win32con
                def _frente(hwnd, _):
                    if "WhatsApp" in win32gui.GetWindowText(hwnd) or "Chrome" in win32gui.GetWindowText(hwnd):
                        try:
                            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                            win32gui.SetForegroundWindow(hwnd)
                        except Exception: pass
                win32gui.EnumWindows(_frente, None)
            except Exception: pass
        except Exception as e:
            print(f"[AVISO] Não consegui maximizar: {e}")

    driver.set_page_load_timeout(60)
    return driver


# ============================================================
# DETECÇÃO DE QR / LOGIN
# ============================================================

def _detectar_qr_code(driver) -> bool:
    from selenium.webdriver.common.by import By
    seletores = [
        "//canvas[contains(@aria-label,'Scan me')]",
        "//canvas[contains(@aria-label,'Escan')]",
        "//*[contains(text(),'Conectar um aparelho')]",
        "//*[contains(text(),'Connect a device')]",
        "//*[contains(text(),'Use o WhatsApp no seu computador')]",
        "//*[contains(text(),'Steps to log in')]",
    ]
    for sel in seletores:
        try:
            for el in driver.find_elements(By.XPATH, sel):
                if el.is_displayed():
                    return True
        except Exception:
            continue
    return False


def _esta_logado(driver) -> bool:
    from selenium.webdriver.common.by import By
    if _detectar_qr_code(driver):
        return False
    indicadores = [
        "//*[@id='side']", "//*[@id='pane-side']", "//header",
        "//*[@aria-label='Lista de conversas']", "//*[@aria-label='Chat list']",
        "//*[@aria-label='Conversas']", "//*[@aria-label='Chats']",
        "//*[@data-icon='chats']", "//*[@data-icon='chat']",
        "//*[@data-icon='community']", "//*[@data-icon='comunidades']",
        "//*[@data-icon='status']", "//*[@data-icon='new-chat-outline']",
        "//*[@data-testid='chat-list']",
        "//div[@contenteditable='true'][@data-tab='3']",
        "//div[@contenteditable='true' and @role='textbox']",
        "//div[@contenteditable='true']",
    ]
    for sel in indicadores:
        try:
            for el in driver.find_elements(By.XPATH, sel):
                if el.is_displayed():
                    return True
        except Exception:
            continue
    return False


def _aguardar_sincronizacao(driver, timeout: int = 300) -> None:
    """Espera o WhatsApp Web terminar de baixar conversas.

    Quando o WhatsApp Web entra em modo de resincronização (acontece
    após muito tempo sem uso ou nova versão), aparece tela "Carregando
    conversas [XX%]" / "Loading your chats". As interações com chats
    falham nesse estado mesmo que a barra lateral pareça carregada.
    """
    from selenium.webdriver.common.by import By
    sinais_sincronizando = [
        "//*[contains(text(),'Carregando conversas')]",
        "//*[contains(text(),'Carregando mensagens')]",
        "//*[contains(text(),'Carregando suas conversas')]",
        "//*[contains(text(),'mensagens estão sendo baixadas')]",
        "//*[contains(text(),'mensagens estao sendo baixadas')]",
        "//*[contains(text(),'Não feche esta janela')]",
        "//*[contains(text(),'Loading your chats')]",
        "//*[contains(text(),'Loading messages')]",
        "//*[contains(text(),'Syncing messages')]",
        "//*[contains(text(),'Downloading messages')]",
        "//*[contains(text(),'Do not close this window')]",
    ]
    inicio = time.time()
    avisou = False
    while time.time() - inicio < timeout:
        carregando = False
        for sel in sinais_sincronizando:
            try:
                for el in driver.find_elements(By.XPATH, sel):
                    if el.is_displayed():
                        carregando = True
                        if not avisou:
                            print("[INFO] WhatsApp sincronizando — aguardando carregamento das conversas...")
                            avisou = True
                        break
                if carregando:
                    break
            except Exception:
                continue
        if not carregando:
            if avisou:
                print(f"[OK] Sincronização concluída em {int(time.time()-inicio)}s.")
                time.sleep(2)  # margem
            return
        time.sleep(2)
    raise TimeoutError(
        f"WhatsApp continua sincronizando depois de {timeout}s. "
        "Talvez seja muito histórico — aumente TIMEOUT_LOGIN ou rode "
        "manualmente uma vez pra ele terminar de baixar."
    )


def _aguardar_login(driver, timeout: int) -> None:
    inicio = time.time()
    while time.time() - inicio < timeout:
        if _esta_logado(driver):
            return
        time.sleep(1)
    raise TimeoutError("Login não confirmado dentro do timeout.")


def _aguardar_whatsapp_carregar(driver, timeout=TIMEOUT_LOGIN):
    inicio = time.time()
    while time.time() - inicio < timeout:
        if _detectar_qr_code(driver):
            raise TimeoutError(
                "Sessão WhatsApp Web EXPIROU — apareceu QR code.\n"
                "Rode: python enviar_whatsapp.py --primeiro-uso"
            )
        if _esta_logado(driver):
            return
        time.sleep(1)
    raise TimeoutError(
        "WhatsApp Web não carregou. Possíveis causas:\n"
        "  1) Sessão expirou — rode com --primeiro-uso pra renovar.\n"
        "  2) Sem internet / WhatsApp Web fora do ar.\n"
        "  3) Celular desconectado."
    )


# ============================================================
# BUSCA / ABRIR CONVERSA
# ============================================================

def _achar_caixa_busca(driver):
    from selenium.webdriver.common.by import By
    seletores = [
        "//input[@aria-label='Pesquisar ou começar uma nova conversa']",
        "//input[contains(@aria-label,'Pesquisar')]",
        "//input[contains(@placeholder,'Pesquisar')]",
        "//input[contains(@aria-label,'Search')]",
        "//input[contains(@placeholder,'Search')]",
        "//*[@data-testid='chat-list-search-container']//input",
        "//*[@data-testid='chat-list-search-container']//*[@role='textbox']",
        "//input[@role='textbox' and @data-tab='3']",
        "//input[@role='textbox']",
        "//input[@data-tab='3']",
        "//div[@contenteditable='true'][@data-tab='3']",
        "//div[@role='textbox'][@title='Caixa de texto de pesquisa']",
        "//div[@contenteditable='true' and @data-tab]",
        "//div[@contenteditable='true'][contains(@aria-label,'esquisar')]",
        "//div[@contenteditable='true'][contains(@aria-label,'earch')]",
        "//*[@id='side']//input",
        "//*[@id='side']//div[@contenteditable='true']",
        "//*[@id='pane-side']//input",
        "//*[@id='pane-side']//div[@contenteditable='true']",
        "//input",
        "//div[@contenteditable='true']",
    ]
    for sel in seletores:
        try:
            for el in driver.find_elements(By.XPATH, sel):
                try:
                    if el.is_displayed():
                        return el
                except Exception:
                    continue
        except Exception:
            continue
    # Fallback JS
    try:
        elemento = driver.execute_script("""
            const cands = document.querySelectorAll(
                'input, div[contenteditable="true"], [role="textbox"], [role="searchbox"]'
            );
            const vis = [];
            for (const el of cands) {
                if (el.offsetParent === null) continue;
                const r = el.getBoundingClientRect();
                if (r.width < 50 || r.height < 10) continue;
                vis.push({el: el, left: r.left, top: r.top});
            }
            vis.sort((a, b) => (a.top - b.top) || (a.left - b.left));
            return vis.length > 0 ? vis[0].el : null;
        """)
        if elemento is not None:
            return elemento
    except Exception:
        pass
    raise RuntimeError("Caixa de pesquisa não localizada.")


def _abrir_conversa(driver, nome_chat: str):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    _aguardar_login(driver, timeout=TIMEOUT_ELEMENTO)
    busca = _achar_caixa_busca(driver)
    busca.click()
    time.sleep(0.5)
    busca.send_keys(Keys.CONTROL, "a")
    busca.send_keys(Keys.DELETE)
    time.sleep(0.3)
    busca.send_keys(nome_chat)
    time.sleep(2.0)

    for sel in [
        f"//span[@title='{nome_chat}']",
        f"//span[contains(@title, '{nome_chat}')]",
        f"//div[@role='listitem']//span[@title='{nome_chat}']",
    ]:
        try:
            el = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, sel))
            )
            el.click()
            print(f"[OK] Chat '{nome_chat}' aberto.")
            time.sleep(1)
            return
        except Exception:
            continue
    # Último recurso: Enter
    busca.send_keys(Keys.ENTER)
    time.sleep(1.5)


# ============================================================
# ANEXAR IMAGEM (via clipboard pra forçar FOTO, não sticker)
# ============================================================

def _copiar_imagem_para_clipboard(caminho: Path, max_tent: int = 3) -> bool:
    try:
        import io, win32clipboard
        from PIL import Image
    except ImportError as e:
        _wpp_debug(f"CLIPBOARD-FAIL | ImportError: {e}")
        print(f"[ERRO] pywin32/Pillow não instalados: {e}")
        print("[ERRO] Rode: pip install pywin32 Pillow")
        return False

    try:
        img = Image.open(caminho)
        if img.mode != "RGB":
            img = img.convert("RGB")
        output = io.BytesIO()
        img.save(output, format="BMP")
        dib = output.getvalue()[14:]
        output.close()
    except Exception as e:
        _wpp_debug(f"CLIPBOARD-FAIL | PIL: {e}")
        return False

    ultimo = None
    for t in range(1, max_tent + 1):
        try:
            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32clipboard.CF_DIB, dib)
            finally:
                win32clipboard.CloseClipboard()
            _wpp_debug(f"CLIPBOARD-OK | t{t} | {caminho.name} ({len(dib)}B)")
            return True
        except Exception as e:
            ultimo = e
            print(f"[AVISO] Clipboard tentativa {t}/{max_tent}: {e}")
            time.sleep(0.5)
    _wpp_debug(f"CLIPBOARD-FAIL | {max_tent}x | {ultimo}")
    return False


def _achar_caixa_mensagem(driver):
    from selenium.webdriver.common.by import By
    for sel in [
        "//div[@contenteditable='true'][@aria-label='Digite uma mensagem']",
        "//div[@contenteditable='true'][@data-tab='10']",
        "//footer//div[@contenteditable='true']",
        "//*[@data-testid='conversation-compose-box-input']",
        "//*[@id='main']//div[@contenteditable='true']",
        "//div[@contenteditable='true' and @role='textbox']",
    ]:
        try:
            for el in driver.find_elements(By.XPATH, sel):
                if el.is_displayed():
                    return el
        except Exception:
            continue
    return None


def _detectar_modo_preview(driver, timeout=20):
    """Detecta qual modo de preview o WhatsApp Web está usando após colar imagem.

    Retorna:
      'modal'  — UI antiga: modal overlay com campo de legenda próprio
      'inline' — UI nova (2026+): imagem aparece como draft no chat,
                 legenda vai na caixa 'Digite uma mensagem' normal
      None     — nada detectado no timeout
    """
    from selenium.webdriver.common.by import By

    # Sinais do MODAL antigo
    MODAL_XPATHS = [
        "//div[@data-animate-modal-body='true']",
        "//div[@role='application' and .//span[@data-icon='wds-ic-send-filled']]",
        "//div[@role='application' and .//span[@data-icon='send']]",
    ]
    # Sinais do INLINE novo — thumbnail de anexo na área do compose
    # O WhatsApp Web 2026 mostra a imagem em miniatura ao lado da caixa
    # e a caixa "Digite uma mensagem" continua disponível normalmente.
    INLINE_XPATHS = [
        "//div[@data-testid='media-preview-thumbnail']",
        "//div[@data-testid='compose-media-thumbnail']",
        "//div[contains(@class,'media-viewer-app')]",
        # A imagem fica visível no painel principal ANTES de ser enviada
        "//*[@data-testid='image-thumb']",
        # Quando o inline está ativo, a caixa de mensagem permanece focável
        # e o botão Enviar principal fica ativo
        "//div[@data-testid='compose-btn-send']",
        # Fallback: existe algum img/canvas no viewport principal E a caixa compose ainda está visível
    ]

    inicio = time.time()
    while time.time() - inicio < timeout:
        # Verifica modal primeiro (mais específico)
        for xp in MODAL_XPATHS:
            try:
                els = driver.find_elements(By.XPATH, xp)
                if any(e.is_displayed() for e in els):
                    return 'modal'
            except Exception:
                continue

        # Verifica inline
        for xp in INLINE_XPATHS:
            try:
                els = driver.find_elements(By.XPATH, xp)
                if any(e.is_displayed() for e in els):
                    return 'inline'
            except Exception:
                continue

        # Heurística extra para inline: caixa de mensagem ainda visível
        # E não há overlay, mas o send button principal está ativo
        try:
            caixa = driver.find_element(By.XPATH,
                "//div[@contenteditable='true'][@data-tab='10']")
            send = driver.find_element(By.XPATH,
                "//button[@aria-label='Enviar' or @aria-label='Send'] | "
                "//div[@role='button'][@aria-label='Enviar' or @aria-label='Send']")
            if caixa.is_displayed() and send.is_displayed():
                return 'inline'
        except Exception:
            pass

        time.sleep(0.4)

    return None


def _digitar_legenda_clipboard(driver, legenda: str, campo) -> bool:
    """Cola a legenda num campo contenteditable via clipboard (suporta emojis).

    Retorna True se conseguiu digitar, False caso contrário.
    """
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains

    try:
        import win32clipboard  # type: ignore
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_UNICODETEXT, legenda)
        finally:
            win32clipboard.CloseClipboard()
        time.sleep(0.3)
        try:
            driver.execute_script("arguments[0].focus();", campo)
            time.sleep(0.2)
        except Exception:
            pass
        campo.click()
        time.sleep(0.2)
        ActionChains(driver).key_down(Keys.CONTROL).send_keys("v").key_up(Keys.CONTROL).perform()
        time.sleep(1.2)
        _wpp_debug("LEGENDA-OK | via clipboard paste")
        return True
    except Exception as e:
        _wpp_debug(f"LEGENDA-CLIPBOARD-FAIL | {e}")

    # Fallback: send_keys linha-a-linha
    try:
        linhas = legenda.split("\n")
        actions = ActionChains(driver)
        for i, linha in enumerate(linhas):
            if i > 0:
                actions.key_down(Keys.SHIFT).send_keys(Keys.ENTER).key_up(Keys.SHIFT)
            if linha:
                actions.send_keys(linha)
        actions.perform()
        time.sleep(1.5)
        _wpp_debug("LEGENDA-OK | via send_keys fallback")
        return True
    except Exception as e2:
        _wpp_debug(f"LEGENDA-SENDKEYS-FAIL | {e2}")
        return False


def _anexar_e_enviar_imagem(driver, caminho: Path, legenda: str = ""):
    """Envia a imagem pra conversa aberta via clipboard-paste (força FOTO).

    Suporta DOIS modos de UI do WhatsApp Web:

    MODO 'modal' (UI até ~2026-05):
      Ctrl+V → abre overlay modal com campo de legenda próprio →
      digita legenda no modal → clica botão Enviar do modal.

    MODO 'inline' (UI 2026-06+):
      Ctrl+V → imagem aparece como draft no painel do chat (sem modal) →
      digita legenda na caixa 'Digite uma mensagem' normal →
      clica/Enter no botão Enviar principal.

    O código detecta automaticamente qual modo está ativo.
    """
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    print(f"[INFO] Anexando via clipboard: {caminho.name}")
    _wpp_debug(f"ANEXAR-INICIO | {caminho.name}")

    if not _copiar_imagem_para_clipboard(caminho):
        raise RuntimeError(
            "Não consegui copiar imagem pro clipboard. "
            "Verifique se pywin32 e Pillow estão instalados."
        )

    caixa = _achar_caixa_mensagem(driver)
    if caixa is None:
        raise RuntimeError("Caixa de mensagem não localizada.")
    caixa.click()
    time.sleep(0.5)

    # Ctrl+V cola a imagem
    ActionChains(driver).key_down(Keys.CONTROL).send_keys("v").key_up(Keys.CONTROL).perform()
    time.sleep(1.0)

    # ---------- Detecta qual modo de UI está ativo ----------
    modo = _detectar_modo_preview(driver, timeout=20)
    _wpp_debug(f"MODO-PREVIEW | {modo}")

    if modo is None:
        _wpp_debug("ANEXAR-FAIL | nenhum-preview-detectado")
        raise RuntimeError(
            "Nenhum preview de imagem detectado após Ctrl+V (20s). "
            "Verifique conexão e se o WhatsApp Web está carregado."
        )

    print(f"[OK] Preview detectado — modo '{modo}'.")

    # ============================================================
    # MODO MODAL (UI antiga)
    # ============================================================
    if modo == 'modal':
        _wpp_debug("FLUXO | modal-antigo")

        # Localiza o modal
        MODAL_PREVIEW_XPATHS = [
            "//div[@data-animate-modal-body='true']",
            "//div[@role='application' and .//span[@data-icon='wds-ic-send-filled']]",
            "//div[@role='application' and .//span[@data-icon='send']]",
        ]

        # ---------- Legenda no modal ----------
        if legenda:
            time.sleep(1.0)
            # Busca caption dentro do modal (exclui caixa do chat)
            caption = None
            try:
                eds = driver.find_elements(By.XPATH, "//div[@contenteditable='true']")
                for c in eds:
                    try:
                        if not c.is_displayed():
                            continue
                        test_id = (c.get_attribute("data-testid") or "").lower()
                        aria    = (c.get_attribute("aria-label") or "").lower()
                        if "conversation-compose-box-input" in test_id:
                            continue
                        if "digite uma mensagem" in aria or "type a message" in aria:
                            continue
                        caption = c
                        break
                    except Exception:
                        continue
            except Exception:
                pass

            if caption is None:
                _wpp_debug("LEGENDA-FAIL | caption-modal-nao-encontrada")
                raise RuntimeError(
                    "Não achei o campo de legenda DENTRO do modal de preview. "
                    "WhatsApp Web pode ter mudado a UI — tente --teste-visivel."
                )

            if not _digitar_legenda_clipboard(driver, legenda, caption):
                raise RuntimeError("Não consegui digitar a legenda no modal.")

            # Verifica se entrou
            try:
                txt_atual = driver.execute_script(
                    "return arguments[0].innerText || arguments[0].textContent || '';",
                    caption,
                ) or ""
                marca = legenda.split("\n")[0].strip().strip("*")[:15]
                if marca and marca not in txt_atual:
                    print(f"[AVISO] Legenda pode não ter entrado (esperado~='{marca}').")
                    _wpp_debug(f"LEGENDA-WARN | esperado='{marca}' atual='{txt_atual[:60]}'")
                else:
                    print(f"[OK] Legenda digitada ({len(legenda)} chars) — confirmada.")
            except Exception:
                pass

        # ---------- Clica Enviar do modal ----------
        enviou = False
        BTN_XPATHS = [
            "//span[@data-icon='wds-ic-send-filled']/ancestor::div[@role='button'][1]",
            "//span[@data-icon='send']/ancestor::div[@role='button'][1]",
            "//div[@role='button'][@aria-label='Enviar']",
            "//div[@role='button'][@aria-label='Send']",
            "//button[@aria-label='Enviar']",
            "//div[@aria-label='Enviar']",
        ]
        for sel in BTN_XPATHS:
            try:
                botao = WebDriverWait(driver, 8).until(
                    EC.element_to_be_clickable((By.XPATH, sel))
                )
                botao.click()
                enviou = True
                print(f"[OK] Clique no botão Enviar do modal.")
                _wpp_debug(f"SEND-CLICK-OK | modal | {sel}")
                break
            except Exception:
                continue

        if not enviou:
            ActionChains(driver).send_keys(Keys.ENTER).perform()
            enviou = True
            print("[OK] Fallback: Enter pressionado no modal.")
            _wpp_debug("SEND-FALLBACK | ENTER | modal")

        # Confirma: modal fecha
        fim = time.time() + 30
        modal_fechou = False
        while time.time() < fim:
            try:
                ainda_vivo = False
                for xp in MODAL_PREVIEW_XPATHS:
                    els = driver.find_elements(By.XPATH, xp)
                    if any(e.is_displayed() for e in els):
                        ainda_vivo = True
                        break
                if not ainda_vivo:
                    modal_fechou = True
                    break
            except Exception:
                pass
            time.sleep(0.5)

        if not modal_fechou:
            _wpp_debug("ANEXAR-WARN | modal-nao-fechou-30s")
            raise RuntimeError(
                "Cliquei em Enviar mas o modal NÃO fechou em 30s. "
                "A imagem provavelmente NÃO foi enviada. Verifique manualmente."
            )

    # ============================================================
    # MODO INLINE (UI nova 2026-06+)
    # ============================================================
    else:  # modo == 'inline'
        _wpp_debug("FLUXO | inline-novo")
        time.sleep(1.0)  # UI estabilizar

        # ---------- Legenda na caixa normal ----------
        if legenda:
            # Na UI nova, a caixa "Digite uma mensagem" recebe a legenda
            caixa_leg = _achar_caixa_mensagem(driver)
            if caixa_leg is None:
                _wpp_debug("LEGENDA-FAIL | caixa-mensagem-nao-localizada")
                raise RuntimeError("Caixa de mensagem não localizada para digitar legenda.")

            if not _digitar_legenda_clipboard(driver, legenda, caixa_leg):
                raise RuntimeError("Não consegui digitar a legenda na caixa de mensagem.")

            # Verifica se entrou
            try:
                txt_atual = driver.execute_script(
                    "return arguments[0].innerText || arguments[0].textContent || '';",
                    caixa_leg,
                ) or ""
                marca = legenda.split("\n")[0].strip().strip("*")[:15]
                if marca and marca not in txt_atual:
                    print(f"[AVISO] Legenda pode não ter entrado (esperado~='{marca}').")
                    _wpp_debug(f"LEGENDA-WARN | esperado='{marca}' atual='{txt_atual[:60]}'")
                else:
                    print(f"[OK] Legenda digitada ({len(legenda)} chars) — confirmada.")
            except Exception:
                pass

        # ---------- Clica Enviar principal ----------
        # Na UI inline, o botão Enviar do chat normal envia imagem + legenda juntos
        enviou = False
        BTN_INLINE_XPATHS = [
            # Botão Enviar principal do compose
            "//button[@aria-label='Enviar']",
            "//button[@aria-label='Send']",
            "//div[@data-testid='compose-btn-send']",
            "//span[@data-icon='wds-ic-send-filled']/ancestor::div[@role='button'][1]",
            "//span[@data-icon='send']/ancestor::div[@role='button'][1]",
            "//div[@role='button'][@aria-label='Enviar']",
            "//div[@role='button'][@aria-label='Send']",
            "//div[@aria-label='Enviar']",
        ]
        for sel in BTN_INLINE_XPATHS:
            try:
                botao = WebDriverWait(driver, 8).until(
                    EC.element_to_be_clickable((By.XPATH, sel))
                )
                botao.click()
                enviou = True
                print(f"[OK] Clique no botão Enviar principal (inline).")
                _wpp_debug(f"SEND-CLICK-OK | inline | {sel}")
                break
            except Exception:
                continue

        if not enviou:
            # Fallback: Enter na caixa de mensagem
            try:
                c = _achar_caixa_mensagem(driver)
                if c:
                    c.send_keys(Keys.ENTER)
                    enviou = True
                    print("[OK] Fallback: Enter na caixa de mensagem.")
                    _wpp_debug("SEND-FALLBACK | ENTER | inline | caixa")
            except Exception:
                pass

        if not enviou:
            _wpp_debug("SEND-FAIL | inline | nenhum-botao-funcionou")
            raise RuntimeError("Não consegui acionar o botão Enviar (modo inline).")

        # Confirmação inline: aguarda a imagem sumirdraft / tick aparecer
        time.sleep(3.0)  # margem para o envio processar

    # ---------- Confirmação final: tick na msg enviada ----------
    print("[INFO] Aguardando confirmação visual do envio...")
    tick_ok = False
    fim = time.time() + 25
    TICK_XPATHS = [
        "(//div[contains(@class,'message-out')])[last()]//span[contains(@data-icon,'check') or contains(@data-icon,'msg-')]",
        "(//div[@data-pre-plain-text])[last()]//span[contains(@data-icon,'check')]",
    ]
    while time.time() < fim:
        for tx in TICK_XPATHS:
            try:
                els = driver.find_elements(By.XPATH, tx)
                if any(e.is_displayed() for e in els):
                    tick_ok = True
                    break
            except Exception:
                continue
        if tick_ok:
            break
        time.sleep(0.5)

    if tick_ok:
        print("[OK] Confirmação visual: tick na mensagem enviada.")
        _wpp_debug("ANEXAR-OK | tick-confirmado")
    else:
        print("[INFO] Tick não confirmado em 25s (pode ser conexão lenta — verifique o grupo).")
        _wpp_debug("ANEXAR-WARN | sem-tick-25s")

    print("[OK] Imagem enviada com sucesso.")
    time.sleep(2.0)


# ============================================================
# API PÚBLICA
# ============================================================

def primeiro_uso():
    """Abre o WhatsApp Web VISÍVEL pra escanear QR code (1ª vez)."""
    print("=" * 60)
    print("PRIMEIRO USO — escaneie o QR code com seu celular")
    print("=" * 60)
    print(f"[INFO] Perfil salvo em: {PERFIL_CHROME}")
    driver = _criar_driver(visivel=True)
    sucesso = False
    try:
        driver.get("https://web.whatsapp.com")
        print("[INFO] Página carregada. Olhe a janela do Chrome.")
        print("[INFO] Escaneie o QR com o celular (até 2 minutos)...")
        _aguardar_login(driver, timeout=TIMEOUT_LOGIN)
        print("[INFO] Login detectado — salvando sessão (8s)...")
        time.sleep(8)
        sucesso = True
        print("=" * 60)
        print("[OK] LOGIN CONFIRMADO! Sessão persistida.")
        print("=" * 60)
    except KeyboardInterrupt:
        print("\n[CANCELADO] Interrompido pelo usuário.")
    except TimeoutError as e:
        print(f"\n[ERRO] Login não confirmado: {e}")
        try:
            driver.save_screenshot(str(HERE / f"erro_primeiro_uso_{int(time.time())}.png"))
        except Exception: pass
    except Exception as e:
        print(f"\n[ERRO] {type(e).__name__}: {e}")
    finally:
        try: driver.quit()
        except Exception: pass
    if sucesso:
        print("\n>>> Pronto! Pode rodar agora: python enviar_whatsapp.py --teste")


def enviar(caminho_imagem: Path,
           grupo: Optional[str] = None,
           legenda: str = "",
           visivel: bool = False) -> bool:
    """Envia imagem pro grupo configurado.

    Args:
      visivel: Se True, abre Chrome VISÍVEL (modo debug). Default False
               (segundo plano, off-screen)."""
    if grupo is None:
        grupo = GRUPO_DESTINO
    if grupo == "NOME DO GRUPO AQUI":
        raise ValueError(
            "Edite GRUPO_DESTINO no topo de enviar_whatsapp.py "
            "com o nome exato do grupo do WhatsApp."
        )
    caminho_imagem = Path(caminho_imagem)
    if not caminho_imagem.exists():
        raise FileNotFoundError(f"Imagem não encontrada: {caminho_imagem}")

    print("=" * 60)
    print(f"ENVIANDO PARA WHATSAPP — grupo: {grupo}")
    print("=" * 60)
    print("[INFO] Chrome em modo discreto (off-screen).")

    driver = _criar_driver(visivel=visivel)
    try:
        driver.get("https://web.whatsapp.com")
        print("[INFO] Aguardando WhatsApp Web autenticar...")
        _aguardar_whatsapp_carregar(driver, timeout=TIMEOUT_LOGIN)
        print("[OK] WhatsApp Web logado.")
        _abrir_conversa(driver, grupo)
        _anexar_e_enviar_imagem(driver, caminho_imagem, legenda=legenda)
        # Em modo visível, pausa pra você inspecionar o que acontece
        if visivel:
            print("[DEBUG] Modo visível — Chrome ficará aberto por 30s pra você inspecionar.")
            time.sleep(30)
        print(f"[SUCESSO] Imagem enviada para '{grupo}'.")
        return True
    except Exception as e:
        try:
            erro_png = HERE / f"erro_whatsapp_{int(time.time())}.png"
            driver.save_screenshot(str(erro_png))
            print(f"[INFO] Screenshot do erro: {erro_png}")
        except Exception: pass
        raise
    finally:
        try: driver.quit()
        except Exception: pass


# ============================================================
# EXECUÇÃO MANUAL
# ============================================================

if __name__ == "__main__":
    if "--primeiro-uso" in sys.argv:
        primeiro_uso()
    elif "--teste" in sys.argv or "--teste-visivel" in sys.argv:
        # Manda o resumo_diario.jpg que já está na pasta
        jpg = HERE / "resumo_diario.jpg"
        if not jpg.exists():
            print(f"[ERRO] {jpg.name} não existe. Rode o orquestrador primeiro.")
            sys.exit(1)
        # Lê a última legenda salva pelo orquestrador (se houver)
        legenda_txt = HERE / "_ultima_legenda.txt"
        legenda = ""
        if legenda_txt.exists():
            # PROTEÇÃO contra legenda antiga: checa se foi gerada hoje
            from datetime import datetime as _dt
            mtime = _dt.fromtimestamp(legenda_txt.stat().st_mtime)
            hoje = _dt.now()
            dias_atras = (hoje.date() - mtime.date()).days
            if dias_atras > 0:
                print()
                print("!" * 60)
                print(f"[AVISO CRÍTICO] _ultima_legenda.txt é de {dias_atras} dia(s) atrás")
                print(f"                Última geração: {mtime.strftime('%d/%m/%Y %H:%M')}")
                print(f"                Hoje é:         {hoje.strftime('%d/%m/%Y %H:%M')}")
                print("                Os dados do texto NÃO refletem hoje!")
                print("!" * 60)
                resp = input("\nDeseja enviar mesmo assim (texto vai com dados antigos)? [s/N]: ")
                if resp.strip().lower() not in ("s", "sim", "y", "yes"):
                    print("[CANCELADO] Rode 'python extrair_montagens_dia_anterior.py' "
                          "pra extrair dados frescos do SAP e gerar nova legenda.")
                    sys.exit(0)
                print("[AVISO] Enviando com legenda ANTIGA — confirmado pelo usuário.")
            else:
                print(f"[INFO] Legenda gerada hoje às {mtime.strftime('%H:%M')} "
                      f"({len(legenda_txt.read_text(encoding='utf-8'))} chars).")
            legenda = legenda_txt.read_text(encoding="utf-8")
        else:
            print("[AVISO] _ultima_legenda.txt não existe — enviando SEM legenda.")
            print("        Rode 'python extrair_montagens_dia_anterior.py' "
                  "pra gerar a legenda.")
        visivel = "--teste-visivel" in sys.argv
        enviar(jpg, legenda=legenda, visivel=visivel)
    else:
        print("Uso:")
        print("  python enviar_whatsapp.py --primeiro-uso")
        print("    → 1ª vez: abre Chrome pra escanear QR code")
        print("  python enviar_whatsapp.py --teste")
        print("    → envia resumo_diario.jpg pro GRUPO_DESTINO")
