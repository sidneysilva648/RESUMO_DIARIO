"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 03E — Extrair PENDENTE SEM NF (ZWM115)
AUTOR  : Sidney Albuquerque (BEMOL S/A)

Diferença ÚNICA em relação ao `extrair_pendente_com_nf.py`:
   No ritual de filtro NF, antes do F2, troca a ABA do popup wnd[1] para
   `tabpNOSV` ("Excluir valores individuais") em vez de deixar na aba
   default `SIVA` ("Selecionar valores individuais"). Tudo o mais
   permanece igual:
     - Mesmas flags (chkP_ATR=false, chkP_PEND=true, chkP_PEND2=true).
     - Mesmo botão `btn%_SO_NFNUM_%_APP_%-VALU_PUSH`.
     - Mesma linha 5 do OPTION_CONTAINER (NE).
     - Mesma confirmação F8 + execução F8 + leitura do tree.

Por isso este módulo reaproveita as constantes e a função
`_marcar_flags_pendente` do `extrair_pendente_com_nf` — sem duplicar.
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

from extrair_pendente_com_nf import (
    _marcar_flags_pendente,
    BTN_FILTRO_NF,
    OPTION_CONTAINER,
    LINHA_OPCAO_NE,
)


# ============================================================
# CONFIG — só a aba do popup muda
# ============================================================

ABA_EXCLUIR_VALORES = "wnd[1]/usr/tabsTAB_STRIP/tabpNOSV"  # NOSV = "Excluir valores individuais"


# ============================================================
# FILTRO NF — versão SEM NF (troca aba pra NOSV antes do F2)
# ============================================================

def _aplicar_filtro_sem_nf(session, verbose: bool = True) -> None:
    """Reproduz literalmente o VBS:
      1. Clica btn%_SO_NFNUM_%_APP_%-VALU_PUSH.
      2. wnd[1] abre — TROCA aba para tabpNOSV (Excluir valores individuais).
      3. sendVKey 2 (F2 abre opções de seleção).
      4. Em wnd[2], seleciona linha 5 (NE) e doubleClickCurrentCell.
      5. Confirma com F8 na wnd[1].
    """
    if verbose:
        print("[INFO] Aplicando filtro 'SEM NF' na coluna Nota Fiscal...")

    # 1. abre popup do filtro
    session.findById(BTN_FILTRO_NF).press()
    time.sleep(PAUSA_MEDIA)

    # 2. troca aba pra "Excluir valores individuais" (NOSV)
    try:
        session.findById(ABA_EXCLUIR_VALORES).select()
        if verbose:
            print(f"[OK] Aba trocada: {ABA_EXCLUIR_VALORES}")
        time.sleep(PAUSA_CURTA)
    except Exception as e:
        print(f"[AVISO] Não consegui trocar aba {ABA_EXCLUIR_VALORES}: {e}")

    # 3. F2 na wnd[1] (abre opções de seleção)
    session.findById("wnd[1]").sendVKey(2)
    time.sleep(PAUSA_MEDIA)

    # 4. seleciona linha 5 (NE) no OPTION_CONTAINER em wnd[2]
    grid = session.findById(OPTION_CONTAINER)
    try:
        grid.setCurrentCell(int(LINHA_OPCAO_NE), "TEXT")
    except Exception:
        pass
    grid.selectedRows = LINHA_OPCAO_NE
    grid.doubleClickCurrentCell()
    time.sleep(PAUSA_MEDIA)

    # 5. confirma com F8 na wnd[1]
    session.findById("wnd[1]/tbar[0]/btn[8]").press()
    time.sleep(PAUSA_MEDIA)
    if verbose:
        print("[OK] Filtro 'SEM NF' aplicado (aba NOSV + linha 5 NE).")


# ============================================================
# API PÚBLICA
# ============================================================

def extrair_pendente_sem_nf(session, verbose: bool = True) -> Optional[int]:
    """Roda todo o fluxo ZWM115 → PENDENTE SEM NF (QTD.OMs).

    Idêntico ao COM NF, só troca a função do filtro
    (`_aplicar_filtro_sem_nf` em vez de `_aplicar_filtro_com_nf`).
    """
    _fechar_popups(session)
    abrir_zwm115(session)
    selecionar_variante_atribuicao_do_dia(session, verbose=verbose)
    _marcar_flags_pendente(session, verbose=verbose)
    _aplicar_filtro_sem_nf(session, verbose=verbose)
    executar_e_aguardar_resultado(session)
    return extrair_qtd_oms_do_tree(session, verbose=verbose)


# ============================================================
# EXECUÇÃO STANDALONE
# ============================================================

def main() -> None:
    print("=" * 60)
    print("RESUMO_DIARIO — Etapa 03E: PENDENTE SEM NF (ZWM115)")
    print("=" * 60)

    abrir_sap_logon()
    session = conectar_prd_sso()
    print(f"[OK] Sessão SAP pronta — usuário {session.Info.User}.")

    qtd = extrair_pendente_sem_nf(session, verbose=True)
    print()
    print("=" * 60)
    print(f"[RESULTADO] PENDENTE SEM NF (QTD.OMs) = {qtd}")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[ERRO] {exc}")
        sys.exit(1)
