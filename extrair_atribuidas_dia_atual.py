"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 03A — Extrair ATRIBUÍDAS DO DIA (ZWM115)
AUTOR  : Sidney Albuquerque (BEMOL S/A)

Fluxo (baseado no VBS gravado pelo Sidney):
    1. Abre ZWM115 (via okcd /nZWM115 ou favorito F00022).
    2. F17 (btn[17] tbar[1]) abre o seletor de variantes (popup wnd[1]).
    3. Em wnd[1]/usr/txtENAME-LOW digita matrícula 9751 e dá F8.
    4. Aparece um ALV de variantes em
       wnd[1]/usr/cntlALV_CONTAINER_1/shellcont/shell.
       Seleciona a linha 0 (= "Atribuição do dia"), coluna TEXT,
       duplo-clique → carrega a variante.
    5. F8 (btn[8] tbar[1]) na tela principal executa o relatório.
    6. Resultado em GuiTree NOVO PATH:
       wnd[0]/usr/cntlCC_AREAS_TRAB/shellcont/shell/shellcont[1]/shell[1]
    7. Lê coluna "QTD.OMs" da linha alvo (1ª linha com TOTAL ou linha 0).

API do tree: GetColumnNames/GetColumnTitles/GetAllNodeKeys/
GetNodeTextByKey/GetItemText  (mesma do extrair_montagens_dia_anterior).
==============================================================
"""

from __future__ import annotations

import sys
import time
from typing import Optional, List, Dict

from sap_login import abrir_sap_logon, conectar_prd_sso


# ============================================================
# CONFIGURAÇÕES
# ============================================================

TRANSACAO                  = "ZWM115"
NO_FAVORITO                = "F00022"
USAR_OKCD                  = True
MATRICULA_CRIADOR_VARIANTE = "9751"   # criador da variante "Atribuição do dia"
LINHA_VARIANTE_NO_ALV      = "0"      # 1ª linha da lista de variantes filtradas

PAUSA_CURTA = 0.3
PAUSA_MEDIA = 1.0

# Paths SAP
POPUP_VARIANTES_ID = "wnd[1]/usr/cntlALV_CONTAINER_1/shellcont/shell"
TREE_RESULTADO_ID  = "wnd[0]/usr/cntlCC_AREAS_TRAB/shellcont/shell/shellcont[1]/shell[1]"
FAV_TREE_ID        = "wnd[0]/usr/cntlIMAGE_CONTAINER/shellcont/shell/shellcont[0]/shell"


# ============================================================
# UTILITÁRIOS
# ============================================================

def _fechar_popups(session) -> None:
    """Cancela popups (wnd[1+]) antes de iniciar a navegação."""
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
    """Mesmo método usado na ZWM117 — alinha GetColumnNames/Titles."""
    nomes = tree.GetColumnNames()
    n = nomes.Count

    titulos: List[Optional[str]] = [None] * n
    try:
        titulos_obj = tree.GetColumnTitles()
        for i in range(min(n, titulos_obj.Count)):
            titulos[i] = titulos_obj.ElementAt(i)
    except Exception:
        pass

    res: List[Dict[str, str]] = []
    for i in range(n):
        cname = nomes.ElementAt(i)
        titulo = titulos[i]
        if not titulo:
            for m in ("GetColumnTitleFromName", "GetColumnHeaderText"):
                try:
                    t = getattr(tree, m)(cname)
                    if t:
                        titulo = t
                        break
                except Exception:
                    continue
        res.append({"cname": cname, "titulo": (titulo or "").strip()})
    return res


# ============================================================
# NAVEGAÇÃO ZWM115
# ============================================================

def abrir_zwm115(session, usar_okcd: bool = USAR_OKCD) -> None:
    """Maximiza wnd[0] e abre a ZWM115 (okcd ou favorito F00022)."""
    session.findById("wnd[0]").maximize()
    time.sleep(PAUSA_CURTA)
    if usar_okcd:
        session.findById("wnd[0]/tbar[0]/okcd").text = f"/n{TRANSACAO}"
        session.findById("wnd[0]").sendVKey(0)
    else:
        tree = session.findById(FAV_TREE_ID)
        tree.doubleClickNode(NO_FAVORITO)
    time.sleep(PAUSA_MEDIA)


def selecionar_variante_atribuicao_do_dia(session, verbose: bool = True) -> None:
    """Reproduz o VBS:
       F17 → popup wnd[1] → digita matrícula 9751 → F8 →
       ALV de variantes → seleciona linha 0 (TEXT) → doubleClickCurrentCell.
    """
    session.findById("wnd[0]/tbar[1]/btn[17]").press()
    time.sleep(PAUSA_MEDIA)

    ename = session.findById("wnd[1]/usr/txtENAME-LOW")
    ename.text = MATRICULA_CRIADOR_VARIANTE
    ename.setFocus()
    ename.caretPosition = len(MATRICULA_CRIADOR_VARIANTE)
    session.findById("wnd[1]/tbar[0]/btn[8]").press()
    time.sleep(PAUSA_MEDIA)

    grid = session.findById(POPUP_VARIANTES_ID)

    # Diagnóstico: lista as variantes do usuário 9751
    if verbose:
        try:
            n = int(grid.RowCount)
            print(f"[DEBUG] ALV de variantes: {n} linhas.")
            for r in range(min(n, 10)):
                try:
                    texto = grid.GetCellValue(r, "TEXT")
                except Exception:
                    texto = "(erro)"
                print(f"        [linha {r}] TEXT='{texto}'")
        except Exception as e:
            print(f"[DEBUG] não consegui listar variantes: {e}")

    # Seleciona conforme VBS gravado: linha 0, coluna TEXT, doubleClick
    grid.currentCellColumn = "TEXT"
    grid.selectedRows = LINHA_VARIANTE_NO_ALV
    grid.doubleClickCurrentCell()
    time.sleep(PAUSA_MEDIA)


def executar_e_aguardar_resultado(session, timeout: int = 60) -> None:
    """F8 executa o relatório e aguarda o tree de resultado aparecer."""
    session.findById("wnd[0]/tbar[1]/btn[8]").press()
    inicio = time.time()
    while time.time() - inicio < timeout:
        try:
            session.findById(TREE_RESULTADO_ID)
            time.sleep(2)  # margem pro tree popular
            return
        except Exception:
            time.sleep(1)
    raise TimeoutError(
        "Tree de resultado da ZWM115 não apareceu no tempo esperado."
    )


# ============================================================
# EXTRAÇÃO DA QTD.OMs (linha alvo do tree de resultado)
# ============================================================

def _achar_coluna_qtd_oms(colunas: List[Dict[str, str]]) -> Optional[Dict[str, str]]:
    """Localiza a coluna 'QTD.OMs' (tolera variações de pontuação/espaço)."""
    # Match exato/forte: normaliza tirando ponto/espaço/case
    def norm(s: str) -> str:
        return s.upper().replace(".", "").replace(" ", "").replace("\t", "")

    for col in colunas:
        if norm(col["titulo"]) in ("QTDOMS", "QTDOM", "QTDDEOMS", "QTDOMSDIA"):
            return col
    # Match parcial: título contém "QTD" e "OM"
    for col in colunas:
        t = col["titulo"].upper()
        if "QTD" in t and "OM" in t:
            return col
    return None


def extrair_qtd_oms_do_tree(session, verbose: bool = True) -> Optional[int]:
    """Lê a coluna QTD.OMs do tree de resultado da ZWM115.

    Estratégia (mesma da ZWM117):
      1. Coleta todas as colunas (cname, titulo).
      2. Localiza a coluna QTD.OMs.
      3. Procura linha 'TOTAL' via GetNodeTextByKey; senão, usa o 1º nó.
      4. Lê o valor com GetItemText(node, cname) → int.
    """
    tree = session.findById(TREE_RESULTADO_ID)

    try:
        colunas = _coletar_colunas(tree)
    except Exception as e:
        raise RuntimeError(f"Não consegui listar colunas do tree ZWM115: {e}")

    if verbose:
        print(f"[DEBUG] Tree ZWM115: {len(colunas)} colunas.")
        for i, c in enumerate(colunas):
            print(f"  [{i:02d}] cname={c['cname']!r:30s} titulo={c['titulo']!r}")

    col_qtd = _achar_coluna_qtd_oms(colunas)
    if col_qtd is None:
        if verbose:
            print("[AVISO] Coluna 'QTD.OMs' não encontrada — abortando leitura.")
        return None
    if verbose:
        print(f"[OK] Coluna QTD.OMs: cname={col_qtd['cname']!r}, "
              f"titulo={col_qtd['titulo']!r}")

    # Acha linha alvo: TOTAL preferencialmente; senão, 1º nó.
    try:
        nodes = tree.GetAllNodeKeys()
    except Exception as e:
        raise RuntimeError(f"Não consegui listar nós do tree ZWM115: {e}")

    node_target: Optional[str] = None
    for i in range(nodes.Count):
        nk = nodes.ElementAt(i)
        try:
            texto = (tree.GetNodeTextByKey(nk) or "").strip().upper()
        except Exception:
            texto = ""
        if texto == "TOTAL":
            node_target = nk
            if verbose:
                print(f"[OK] Linha TOTAL encontrada (node key='{nk}').")
            break

    if node_target is None and nodes.Count > 0:
        node_target = nodes.ElementAt(0)
        if verbose:
            print(f"[AVISO] TOTAL não localizada — usando 1º nó '{node_target}'.")

    if node_target is None:
        return None

    try:
        raw = tree.GetItemText(node_target, col_qtd["cname"])
    except Exception as e:
        if verbose:
            print(f"[ERRO] GetItemText({node_target}, {col_qtd['cname']!r}) -> {e}")
        return None

    valor = _to_int(raw)
    if verbose:
        print(f"[OK] QTD.OMs (atribuídas do dia) = {valor}  (raw='{raw}')")
        # Dump completo da linha alvo pra diagnóstico
        print("\n[DEBUG] Linha alvo completa:")
        for c in colunas:
            try:
                r = tree.GetItemText(node_target, c["cname"])
            except Exception:
                r = "(erro)"
            if r and str(r).strip():
                print(f"  titulo='{c['titulo']}' cname='{c['cname']}' valor='{r}'")
    return valor


# ============================================================
# API PÚBLICA + EXECUÇÃO STANDALONE
# ============================================================

def extrair_atribuidas_dia_atual(session, verbose: bool = True) -> Optional[int]:
    """Função pública usada pelo orquestrador principal.

    Roda toda a sequência ZWM115 → QTD.OMs do dia. Retorna None se a
    coluna não for encontrada ou o tree falhar.
    """
    _fechar_popups(session)
    abrir_zwm115(session)
    selecionar_variante_atribuicao_do_dia(session, verbose=verbose)
    executar_e_aguardar_resultado(session)
    return extrair_qtd_oms_do_tree(session, verbose=verbose)


def main() -> None:
    print("=" * 60)
    print("RESUMO_DIARIO — Etapa 03A: Atribuídas do dia (ZWM115)")
    print("=" * 60)

    abrir_sap_logon()
    session = conectar_prd_sso()
    print(f"[OK] Sessão SAP pronta — usuário {session.Info.User}.")

    qtd = extrair_atribuidas_dia_atual(session, verbose=True)
    print()
    print("=" * 60)
    print(f"[RESULTADO] Atribuídas do dia (QTD.OMs) = {qtd}")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[ERRO] {exc}")
        sys.exit(1)
