"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 02 — Extrair montagens do DIA ANTERIOR (ZWM117)
AUTOR  : Sidney Albuquerque (BEMOL S/A)
DESCRIÇÃO:
    Lê o TREE de resultado da ZWM117 (GuiTree, NÃO GuiGridView).
    API correta importada do projeto OM_por_HORA (testado):
      GetColumnNames / GetColumnTitles / GetAllNodeKeys /
      GetNodeTextByKey / GetItemText
==============================================================
"""

from __future__ import annotations

import sys
import time

# Força UTF-8 no stdout/stderr (evita erro charmap no Task Scheduler)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from datetime import date, timedelta
from pathlib import Path
from typing import Optional, List, Dict

from sap_login import abrir_sap_logon, conectar_prd_sso
from gerar_dash import Indicadores, gerar_dash
from extrair_atribuidas_dia_atual import extrair_atribuidas_dia_atual
from extrair_liberadas import extrair_liberadas
from extrair_data_fixa import extrair_data_fixa
from extrair_pendente_com_nf import extrair_pendente_com_nf
from extrair_pendente_sem_nf import extrair_pendente_sem_nf
from extrair_oms_vencidas import extrair_oms_vencidas
from extrair_oms_vencidas_liberadas import extrair_oms_vencidas_liberadas
from enviar_whatsapp import enviar as enviar_whatsapp, GRUPO_DESTINO


# ============================================================
# CONFIGURAÇÕES
# ============================================================

MATRICULA_USUARIO = "21039"
VARIANTE          = "0005"
TRANSACAO         = "ZWM117"
NO_FAVORITO       = "F00020"
USAR_OKCD         = True

# ============================================================
# CHAVE GERAL — envio automático no WhatsApp
# ============================================================
# False = pipeline gera o dash mas NÃO envia (você manda manualmente).
# True  = envio automático ativo (operação normal).
# ============================================================
ENVIO_WHATSAPP_ATIVO = True

PAUSA_CURTA = 0.3
PAUSA_MEDIA = 1.0

TREE_ID = "wnd[0]/shellcont/shell/shellcont[1]/shell[1]"

PASTA_DASH = Path(__file__).parent


# ============================================================
# DATA — último dia útil (pula domingo)
# ============================================================

def ultimo_dia_util(hoje: Optional[date] = None) -> date:
    if hoje is None:
        hoje = date.today()
    d = hoje - timedelta(days=1)
    while d.weekday() == 6:  # domingo
        d -= timedelta(days=1)
    return d


def formatar_data_sap(d: date) -> str:
    return d.strftime("%d.%m.%Y")


# ============================================================
# NAVEGAÇÃO
# ============================================================

def _fechar_popups(session) -> None:
    """Cancela popups (wnd[1], wnd[2], wnd[3]) antes de ler o tree."""
    for nivel in (3, 2, 1):
        try:
            wnd = session.findById(f"wnd[{nivel}]")
        except Exception:
            continue
        try:
            wnd.sendVKey(12)
            time.sleep(PAUSA_CURTA)
        except Exception:
            try:
                wnd.close()
                time.sleep(PAUSA_CURTA)
            except Exception:
                pass


def abrir_transacao(session, transacao: str = TRANSACAO,
                    no_favorito: str = NO_FAVORITO,
                    usar_okcd: bool = USAR_OKCD) -> None:
    session.findById("wnd[0]").maximize()
    time.sleep(PAUSA_CURTA)
    if usar_okcd:
        session.findById("wnd[0]/tbar[0]/okcd").text = f"/n{transacao}"
        session.findById("wnd[0]").sendVKey(0)
    else:
        tree_id_fav = ("wnd[0]/usr/cntlIMAGE_CONTAINER/shellcont/"
                       "shell/shellcont[0]/shell")
        tree = session.findById(tree_id_fav)
        tree.selectedNode = no_favorito
        tree.doubleClickNode(no_favorito)
    time.sleep(PAUSA_MEDIA)


def carregar_variante(session, variante: str = VARIANTE,
                      matricula: str = MATRICULA_USUARIO) -> None:
    p_ct = session.findById("wnd[0]/usr/ctxtP_CT")
    p_ct.text = variante
    p_ct.caretPosition = len(variante)
    session.findById("wnd[0]/tbar[1]/btn[17]").press()
    time.sleep(PAUSA_MEDIA)
    ename = session.findById("wnd[1]/usr/txtENAME-LOW")
    ename.text = matricula
    ename.setFocus()
    ename.caretPosition = len(matricula)
    session.findById("wnd[1]/tbar[0]/btn[8]").press()
    time.sleep(PAUSA_MEDIA)
    p_ct = session.findById("wnd[0]/usr/ctxtP_CT")
    p_ct.text = variante


def filtrar_data_e_executar(session, data: date) -> None:
    data_str = formatar_data_sap(data)
    low = session.findById("wnd[0]/usr/ctxtSO_DATA-LOW")
    low.text = data_str
    high = session.findById("wnd[0]/usr/ctxtSO_DATA-HIGH")
    high.text = data_str
    high.setFocus()
    high.caretPosition = len(data_str)
    session.findById("wnd[0]/tbar[1]/btn[8]").press()
    time.sleep(PAUSA_MEDIA)


# ============================================================
# EXTRAÇÃO DOS INDICADORES (importado do OM_por_HORA testado)
# ============================================================

def _to_int(valor) -> int:
    """Converte texto SAP para int (trata '1.234', '1,234', vazios)."""
    if valor is None:
        return 0
    s = str(valor).strip().replace(".", "").replace(",", "")
    if not s:
        return 0
    try:
        return int(s)
    except ValueError:
        return int("".join(c for c in s if c.isdigit()) or "0")


def _coletar_colunas(tree) -> List[Dict[str, str]]:
    """Retorna [{cname, titulo}, ...] para todas as colunas do tree.

    Usa GetColumnTitles() (alinhado por índice com GetColumnNames())
    e cai para GetColumnTitleFromName() se necessário.
    """
    nomes = tree.GetColumnNames()
    n = nomes.Count

    titulos_por_indice: List[Optional[str]] = [None] * n
    try:
        titulos_obj = tree.GetColumnTitles()
        for i in range(min(n, titulos_obj.Count)):
            titulos_por_indice[i] = titulos_obj.ElementAt(i)
    except Exception:
        pass

    resultado: List[Dict[str, str]] = []
    for i in range(n):
        cname = nomes.ElementAt(i)
        titulo = titulos_por_indice[i]
        if not titulo:
            for metodo in ("GetColumnTitleFromName", "GetColumnHeaderText"):
                try:
                    t = getattr(tree, metodo)(cname)
                    if t:
                        titulo = t
                        break
                except Exception:
                    continue
        resultado.append({"cname": cname, "titulo": (titulo or "").strip()})
    return resultado


def extrair_indicadores_zwm117(session, verbose: bool = True) -> dict:
    """Extrai os indicadores da linha TOTAL do tree de resultado da ZWM117.

    Método portado do projeto OM_por_HORA (já testado pelo Sidney).
    APIs do GuiTree: GetColumnNames/GetColumnTitles/GetAllNodeKeys/
    GetNodeTextByKey/GetItemText.
    """
    _fechar_popups(session)
    tree = session.findById(TREE_ID)

    try:
        colunas = _coletar_colunas(tree)
    except Exception as e:
        raise RuntimeError(f"Não foi possível listar colunas do tree: {e}")

    if verbose:
        print(f"[DEBUG] Tree: {len(colunas)} colunas.")
        for i, c in enumerate(colunas):
            print(f"  [{i:02d}] cname={c['cname']!r:30s} titulo={c['titulo']!r}")

    # Candidatas — INSUCESSO antes de SUCESSO (porque um contém o outro).
    candidatas: Dict[str, List[Dict[str, str]]] = {
        "sucesso": [], "insucesso": [],
        "iniciadas": [], "atribuidas": [],
        "total_om": [], "cliente": [],
    }
    for col in colunas:
        titulo = col["titulo"].upper()
        if not titulo:
            continue
        if "INSUCESSO" in titulo:
            candidatas["insucesso"].append(col)
        elif "SUCESSO" in titulo:
            candidatas["sucesso"].append(col)
        elif "INICIAD" in titulo:
            candidatas["iniciadas"].append(col)
        elif "ATRIBU" in titulo:
            candidatas["atribuidas"].append(col)
        elif "TOTAL DE" in titulo:
            candidatas["total_om"].append(col)
        elif "OM CLIENTE" in titulo:
            candidatas["cliente"].append(col)

    if verbose:
        print("\n[INFO] Candidatas encontradas por indicador:")
        for k, lst in candidatas.items():
            if lst:
                desc = ", ".join(
                    f"'{c['titulo']}' (cname='{c['cname']}')" for c in lst
                )
                print(f"  - {k:11s}: {desc}")
            else:
                print(f"  - {k:11s}: (nenhuma)")

    # Acha a linha TOTAL
    try:
        nodes = tree.GetAllNodeKeys()
    except Exception as e:
        raise RuntimeError(f"Não foi possível listar nós do tree: {e}")

    node_total: Optional[str] = None
    for i in range(nodes.Count):
        nk = nodes.ElementAt(i)
        try:
            texto = (tree.GetNodeTextByKey(nk) or "").strip().upper()
        except Exception:
            texto = ""
        if texto == "TOTAL":
            node_total = nk
            if verbose:
                print(f"[OK] Linha TOTAL encontrada (node key='{nk}').")
            break

    if node_total is None and nodes.Count > 0:
        node_total = nodes.ElementAt(0)
        if verbose:
            print(f"[AVISO] TOTAL não localizada — usando primeiro nó '{node_total}'.")

    if node_total is None:
        raise RuntimeError("Nenhum nó encontrado no tree de resultado.")

    def _escolher_e_ler(lista: List[Dict[str, str]],
                        label: str) -> Optional[int]:
        if not lista:
            if verbose:
                print(f"  [AVISO] Sem candidata para '{label}'.")
            return None
        avaliadas = []
        for c in lista:
            try:
                raw = tree.GetItemText(node_total, c["cname"])
            except Exception as e:
                raw = ""
                if verbose:
                    print(f"  [AVISO] Falha ao ler '{c['cname']}': {e}")
            avaliadas.append({**c, "raw": raw or ""})
        com_digito = [a for a in avaliadas
                      if any(ch.isdigit() for ch in a["raw"])]
        escolhida = com_digito[0] if com_digito else avaliadas[0]
        valor = _to_int(escolhida["raw"])
        if verbose:
            print(f"  [OK] {label.upper():11s} = {valor:>6}  "
                  f"(coluna '{escolhida['titulo']}', "
                  f"cname='{escolhida['cname']}', raw='{escolhida['raw']}')")
        return valor

    if verbose:
        print("\n[INFO] Lendo valores da linha TOTAL:")
    indicadores = {
        "sucesso":    _escolher_e_ler(candidatas["sucesso"],    "sucesso"),
        "insucesso":  _escolher_e_ler(candidatas["insucesso"],  "insucesso"),
        "iniciadas":  _escolher_e_ler(candidatas["iniciadas"],  "iniciadas"),
        "atribuidas": _escolher_e_ler(candidatas["atribuidas"], "atribuidas"),
        "total_om":   _escolher_e_ler(candidatas["total_om"],   "total_om"),
        "cliente":    _escolher_e_ler(candidatas["cliente"],    "cliente"),
    }

    if verbose:
        print("\n[DEBUG] Linha TOTAL completa:")
        for col in colunas:
            try:
                raw = tree.GetItemText(node_total, col["cname"])
            except Exception:
                raw = "(erro)"
            if raw and raw.strip():
                print(f"  título='{col['titulo']}'  "
                      f"cname='{col['cname']}'  valor='{raw}'")

    return indicadores


# ============================================================
# FLUXO PRINCIPAL
# ============================================================

def main() -> None:
    print("=" * 60)
    print("RESUMO_DIARIO — Etapa 02: Extrair ZWM117 + gerar dash")
    print("=" * 60)

    abrir_sap_logon()
    session = conectar_prd_sso()
    print(f"[OK] Sessão SAP pronta — usuário {session.Info.User}, "
          f"mandante {session.Info.Client}.")

    data_alvo = ultimo_dia_util()
    print(f"[INFO] Data de referência: {formatar_data_sap(data_alvo)}")

    abrir_transacao(session)
    print(f"[OK] Transação {TRANSACAO} aberta.")

    carregar_variante(session)
    print(f"[OK] Variante {VARIANTE} (usuário {MATRICULA_USUARIO}) carregada.")

    filtrar_data_e_executar(session, data_alvo)
    print(f"[OK] Filtro aplicado e relatório executado.")
    time.sleep(2)  # margem pro tree popular

    print("[INFO] Lendo indicadores do tree...")
    ind = extrair_indicadores_zwm117(session, verbose=True)
    print(f"\n       OM Sucesso   : {ind.get('sucesso')}")
    print(f"       OM Insucesso : {ind.get('insucesso')}")
    print(f"       OMs Atrib.   : {ind.get('atribuidas')}")
    print(f"       OMs Iniciad. : {ind.get('iniciadas')}")
    print(f"       Total de OM  : {ind.get('total_om')}")
    print(f"       OM Cliente   : {ind.get('cliente')}")

    # ---- ZWM115: ATRIBUÍDAS DO DIA ATUAL (QTD.OMs) ----
    print("\n[INFO] Etapa 03A — ZWM115 (atribuídas do dia)...")
    try:
        qtd_atrib = extrair_atribuidas_dia_atual(session, verbose=True)
    except Exception as e:
        print(f"[ERRO] Falha ao ler ZWM115 (atribuídas): {e}")
        qtd_atrib = None
    print(f"       ATRIBUÍDA do dia : {qtd_atrib}")

    # ---- ZWM115: LIBERADAS (mesma variante, flags trocados) ----
    print("\n[INFO] Etapa 03B — ZWM115 (liberadas)...")
    try:
        qtd_lib = extrair_liberadas(session, verbose=True)
    except Exception as e:
        print(f"[ERRO] Falha ao ler ZWM115 (liberadas): {e}")
        qtd_lib = None
    print(f"       LIBERADA          : {qtd_lib}")

    # ---- ZWM115: DATA FIXA (mesma variante, flag DT_FIX = true) ----
    print("\n[INFO] Etapa 03C — ZWM115 (data fixa)...")
    try:
        qtd_dtfix = extrair_data_fixa(session, verbose=True)
    except Exception as e:
        print(f"[ERRO] Falha ao ler ZWM115 (data fixa): {e}")
        qtd_dtfix = None
    print(f"       DATA FIXA         : {qtd_dtfix}")

    # ---- ZWM115: PENDENTE COM NF (flags PEND + filtro NF != vazio) ----
    print("\n[INFO] Etapa 03D — ZWM115 (pendente COM NF)...")
    try:
        qtd_pend_cnf = extrair_pendente_com_nf(session, verbose=True)
    except Exception as e:
        print(f"[ERRO] Falha ao ler ZWM115 (pendente com NF): {e}")
        qtd_pend_cnf = None
    print(f"       PENDENTE COM NF   : {qtd_pend_cnf}")

    # ---- ZWM115: PENDENTE SEM NF (mesmo, mas aba NOSV = excluir valores) ----
    print("\n[INFO] Etapa 03E — ZWM115 (pendente SEM NF)...")
    try:
        qtd_pend_snf = extrair_pendente_sem_nf(session, verbose=True)
    except Exception as e:
        print(f"[ERRO] Falha ao ler ZWM115 (pendente sem NF): {e}")
        qtd_pend_snf = None
    print(f"       PENDENTE SEM NF   : {qtd_pend_snf}")

    # ---- ZWM115: OMs VENCIDAS (dia anterior útil, variante 0005 direta) ----
    print("\n[INFO] Etapa 03F — ZWM115 (OMs vencidas até "
          f"{formatar_data_sap(data_alvo)})...")
    try:
        qtd_venc = extrair_oms_vencidas(session, data_alvo=data_alvo,
                                        verbose=True)
    except Exception as e:
        print(f"[ERRO] Falha ao ler ZWM115 (OMs vencidas atribuídas): {e}")
        qtd_venc = None
    print(f"       OMs VENCIDAS ATRIB: {qtd_venc}")

    # ---- ZWM115: OMs VENCIDAS LIBERADAS (chkP_LIB2 + dia anterior útil) ----
    print(f"\n[INFO] Etapa 03G — ZWM115 (OMs vencidas LIBERADAS até "
          f"{formatar_data_sap(data_alvo)})...")
    try:
        qtd_venc_lib = extrair_oms_vencidas_liberadas(
            session, data_alvo=data_alvo, verbose=True
        )
    except Exception as e:
        print(f"[ERRO] Falha ao ler ZWM115 (OMs vencidas liberadas): {e}")
        qtd_venc_lib = None
    print(f"       OMs VENCIDAS LIB  : {qtd_venc_lib}")

    print("\n[INFO] Gerando dash (PNG + JPEG)...")
    indicadores = Indicadores(
        sucesso=ind.get("sucesso") or 0,
        insucesso=ind.get("insucesso") or 0,
        data_desempenho=data_alvo,
        atribuida=qtd_atrib, liberada=qtd_lib, data_fixa=qtd_dtfix,
        pendente_com_nf=qtd_pend_cnf, pendente_sem_nf=qtd_pend_snf,
        data_geral=date.today(),
        om_vencidas=qtd_venc, om_vencidas_liberadas=qtd_venc_lib, data_vencidas=data_alvo,
    )
    png, jpg = gerar_dash(indicadores, PASTA_DASH)
    print(f"[OK] PNG : {png}")
    print(f"[OK] JPEG: {jpg}  <- pronto para WhatsApp")

    # ---- Monta texto explicativo (legenda) com todos os indicadores ----
    def _v(n):
        return "—" if n is None else str(n)

    data_d  = formatar_data_sap(data_alvo) if data_alvo else "—"
    hoje    = date.today()
    data_h  = formatar_data_sap(hoje)
    total_d = (ind.get('sucesso') or 0) + (ind.get('insucesso') or 0)
    pct_suc = (ind.get('sucesso') or 0) / total_d * 100 if total_d else 0
    pct_ins = (ind.get('insucesso') or 0) / total_d * 100 if total_d else 0
    soma_geral = sum(filter(None, [qtd_atrib, qtd_lib, qtd_dtfix,
                                    qtd_pend_cnf, qtd_pend_snf]))
    legenda = (
        f"*RESUMO DIÁRIO – MONTAGEM MANAUS*\n"
        f"_{hoje.strftime('%A, %d/%m/%Y')}_\n"
        f"\n"
        f"📊 *DESEMPENHO DO DIA ({data_d})*\n"
        f"✅ Sucesso:    {ind.get('sucesso')}  ({pct_suc:.0f}%)\n"
        f"❌ Insucesso:  {ind.get('insucesso')}  ({pct_ins:.0f}%)\n"
        f"📦 Total:      {total_d}\n"
        f"\n"
        f"📋 *GERAL DE OMs ({data_h})*\n"
        f"👥 Atribuída:        {_v(qtd_atrib)}\n"
        f"🚚 Liberada:         {_v(qtd_lib)}\n"
        f"📅 Data Fixa:        {_v(qtd_dtfix)}\n"
        f"📄 Pendente Com NF:  {_v(qtd_pend_cnf)}\n"
        f"📃 Pendente Sem NF:  {_v(qtd_pend_snf)}\n"
        f"🔢 Total de OMs:     {soma_geral}\n"
        f"\n"
        f"⚠️ *VENCIDAS ATÉ {data_d}*\n"
        f"👥 Atribuídas:     {_v(qtd_venc)}\n"
        f"✅ Liberadas:      {_v(qtd_venc_lib)}\n"
        f"📊 Total Vencidas: {_v((qtd_venc or 0) + (qtd_venc_lib or 0))}"
    )

    # Salva a legenda gerada num arquivo — assim o --teste do
    # enviar_whatsapp.py pode reusar o último texto sem precisar rodar o SAP.
    try:
        (PASTA_DASH / "_ultima_legenda.txt").write_text(legenda, encoding="utf-8")
    except Exception as e:
        print(f"[AVISO] não consegui salvar _ultima_legenda.txt: {e}")

    # ---- Envio automático no grupo de WhatsApp (segundo plano) ----
    if not ENVIO_WHATSAPP_ATIVO:
        print()
        print("[INFO] Etapa 04 — envio WhatsApp DESATIVADO (ENVIO_WHATSAPP_ATIVO=False).")
        print("       O dash está salvo em resumo_diario.jpg — envie manualmente.")
    elif GRUPO_DESTINO and GRUPO_DESTINO != "NOME DO GRUPO AQUI":
        print(f"\n[INFO] Etapa 04 — Enviando no grupo '{GRUPO_DESTINO}'...")
        try:
            enviar_whatsapp(jpg, legenda=legenda)
            print("[OK] Resumo Diário enviado no grupo com legenda.")
        except Exception as e:
            print(f"[ERRO] Falha no envio WhatsApp: {e}")
            print("        O JPG está salvo na pasta — você pode enviar manualmente.")
    else:
        print(f"\n[AVISO] GRUPO_DESTINO não configurado em enviar_whatsapp.py.")
        print(f"        Edite GRUPO_DESTINO com o nome exato do grupo.")

    print("\n[SUCESSO] Resumo Diário gerado.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[ERRO] {exc}")
        sys.exit(1)
