"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 03D — Extrair PENDENTE COM NF (ZWM115)
AUTOR  : Sidney Albuquerque (BEMOL S/A)

Fluxo (baseado no VBS gravado pelo Sidney):
    1. Abre ZWM115 (favorito F00022).
    2. F17 → matrícula 9751 → F8 → seleciona variante linha 0
       ("Atribuição do dia") — IGUAL às anteriores.
    3. Troca flags ANTES de executar:
         chkP_ATR   = false   (desmarca Atribuída)
         chkP_PEND  = true    (marca PENDENTE / criada)
         chkP_PEND2 = true    (marca PENDENTE 2)
    4. Aplica filtro NF (parte NOVA — não existia nas etapas anteriores):
         a. Clica btn%_SO_NFNUM_%_APP_%-VALU_PUSH (valores individuais).
         b. Em wnd[1], sendVKey 2 (abre painel de opções de seleção).
         c. Em wnd[2], seleciona linha 5 do OPTION_CONTAINER
            (= "Diferente de vazio" / NE — pra trazer apenas OMs COM NF).
         d. Confirma com F8 na wnd[1].
    5. F8 (wnd[0]) executa o relatório.
    6. Lê coluna QTD.OMs do tree de resultado.

Reaproveita 100% da navegação/leitura de `extrair_atribuidas_dia_atual.py`.
Funções novas: `_marcar_flags_pendente`, `_aplicar_filtro_com_nf`.
==============================================================
"""

from __future__ import annotations

import sys
import time
from typing import Optional

from sap_login import abrir_sap_logon, conectar_prd_sso

from extrair_atribuidas_dia_atual import (
    abrir_zwm115,
    selecionar_variante_atribuicao_do_dia,
    executar_e_aguardar_resultado,
    extrair_qtd_oms_do_tree,
    _fechar_popups,
    PAUSA_CURTA,
    PAUSA_MEDIA,
)


# ============================================================
# CONFIG — flags e filtro NF (IDs do VBS gravado)
# ============================================================

FLAG_DESMARCAR = "wnd[0]/usr/chkP_ATR"
FLAGS_MARCAR   = (
    "wnd[0]/usr/chkP_PEND",
    "wnd[0]/usr/chkP_PEND2",
)

# Filtro NF
BTN_FILTRO_NF    = "wnd[0]/usr/btn%_SO_NFNUM_%_APP_%-VALU_PUSH"
OPTION_CONTAINER = "wnd[2]/usr/cntlOPTION_CONTAINER/shellcont/shell"
LINHA_OPCAO_NE   = "5"   # linha 5 = "Diferente de vazio" / NE → pega OMs COM NF


# ============================================================
# AJUSTE DE FLAGS + FILTRO NF
# ============================================================

def _marcar_flags_pendente(session, verbose: bool = True) -> None:
    """Desmarca chkP_ATR e marca chkP_PEND + chkP_PEND2 antes do F8."""
    try:
        session.findById(FLAG_DESMARCAR).selected = False
        if verbose:
            print(f"[OK] Flag DESmarcado: {FLAG_DESMARCAR}")
    except Exception as e:
        print(f"[AVISO] desmarcar {FLAG_DESMARCAR} falhou: {e}")

    for flag_id in FLAGS_MARCAR:
        try:
            session.findById(flag_id).selected = True
            if verbose:
                print(f"[OK] Flag marcado:    {flag_id}")
        except Exception as e:
            print(f"[AVISO] marcar {flag_id} falhou: {e}")

    try:
        session.findById(FLAGS_MARCAR[-1]).setFocus()
    except Exception:
        pass

    time.sleep(PAUSA_CURTA)


def _aplicar_filtro_com_nf(session, verbose: bool = True) -> None:
    """Aplica filtro 'COM NF' na coluna de Nota Fiscal.

    Reproduz literalmente o VBS:
      1. Clica botão de valores individuais (BTN_FILTRO_NF).
      2. wnd[1] abre — sendVKey 2 (= F2) pra abrir as opções de seleção.
      3. wnd[2] abre com OPTION_CONTAINER — seleciona linha 5
         (= "Diferente de vazio" / NE) e doubleClickCurrentCell.
      4. Confirma com F8 na wnd[1].
    """
    if verbose:
        print("[INFO] Aplicando filtro 'COM NF' na coluna Nota Fiscal...")

    # 1. abre popup do filtro
    session.findById(BTN_FILTRO_NF).press()
    time.sleep(PAUSA_MEDIA)

    # 2. F2 na wnd[1] (abre opções de seleção)
    session.findById("wnd[1]").sendVKey(2)
    time.sleep(PAUSA_MEDIA)

    # 3. seleciona linha 5 (NE) no OPTION_CONTAINER em wnd[2]
    grid = session.findById(OPTION_CONTAINER)
    try:
        grid.setCurrentCell(int(LINHA_OPCAO_NE), "TEXT")
    except Exception:
        pass
    grid.selectedRows = LINHA_OPCAO_NE
    grid.doubleClickCurrentCell()
    time.sleep(PAUSA_MEDIA)

    # 4. confirma com F8 na wnd[1]
    session.findById("wnd[1]/tbar[0]/btn[8]").press()
    time.sleep(PAUSA_MEDIA)
    if verbose:
        print("[OK] Filtro 'COM NF' aplicado (linha 5 do OPTION_CONTAINER).")


# ============================================================
# API PÚBLICA
# ============================================================

def extrair_pendente_com_nf(session, verbose: bool = True) -> Optional[int]:
    """Roda todo o fluxo ZWM115 → PENDENTE COM NF (QTD.OMs).

    Reaproveita a navegação/leitura do `extrair_atribuidas_dia_atual`.
    Diferenças: troca de flags (`_marcar_flags_pendente`) e aplicação
    do filtro de Nota Fiscal (`_aplicar_filtro_com_nf`) ANTES do F8.
    """
    _fechar_popups(session)
    abrir_zwm115(session)
    selecionar_variante_atribuicao_do_dia(session, verbose=verbose)
    _marcar_flags_pendente(session, verbose=verbose)
    _aplicar_filtro_com_nf(session, verbose=verbose)
    executar_e_aguardar_resultado(session)
    return extrair_qtd_oms_do_tree(session, verbose=verbose)


# ============================================================
# EXECUÇÃO STANDALONE
# ============================================================

def main() -> None:
    print("=" * 60)
    print("RESUMO_DIARIO — Etapa 03D: PENDENTE COM NF (ZWM115)")
    print("=" * 60)

    abrir_sap_logon()
    session = conectar_prd_sso()
    print(f"[OK] Sessão SAP pronta — usuário {session.Info.User}.")

    qtd = extrair_pendente_com_nf(session, verbose=True)
    print()
    print("=" * 60)
    print(f"[RESULTADO] PENDENTE COM NF (QTD.OMs) = {qtd}")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[ERRO] {exc}")
        sys.exit(1)
