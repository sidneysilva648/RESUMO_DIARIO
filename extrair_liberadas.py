"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 03B — Extrair LIBERADAS (ZWM115, mesma variante, flags trocados)
AUTOR  : Sidney Albuquerque (BEMOL S/A)

Fluxo (baseado no VBS gravado pelo Sidney):
    1. Abre ZWM115 (favorito F00022).
    2. F17 → matrícula 9751 → F8 → seleciona variante linha 0
       ("Atribuição do dia") — IGUAL à ATRIBUÍDA.
    3. ANTES de executar, troca as flags na tela de parâmetros:
         chkP_ATR    = false   (desmarca Atribuída)
         chkP_LIB    = true    (marca Liberado)
         chkP_LIB2   = true    (marca Liberado 2)
         chkP_DT_NFI = true    (marca Sem Data Fixa)
    4. F8 executa.
    5. Lê a coluna QTD.OMs do tree de resultado
       (wnd[0]/usr/cntlCC_AREAS_TRAB/...) — MESMO método da ATRIBUÍDA.

Reaproveita 100% da navegação/leitura de `extrair_atribuidas_dia_atual.py`.
Único trecho novo: `_marcar_flags_liberadas(session)`.
==============================================================
"""

from __future__ import annotations

import sys
import time
from typing import Optional

from sap_login import abrir_sap_logon, conectar_prd_sso

# Reaproveita TUDO do módulo da Atribuída — só troca os flags antes do F8.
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
# CONFIG — flags da tela de parâmetros (IDs do VBS gravado)
# ============================================================

FLAG_DESMARCAR = "wnd[0]/usr/chkP_ATR"     # ATRIBUÍDA — vira false
FLAGS_MARCAR   = (
    "wnd[0]/usr/chkP_LIB",                 # LIBERADO       — vira true
    "wnd[0]/usr/chkP_LIB2",                # LIBERADO 2     — vira true
    "wnd[0]/usr/chkP_DT_NFI",              # SEM DATA FIXA  — vira true
)


# ============================================================
# AJUSTE DE FLAGS NA TELA DE PARÂMETROS DA ZWM115
# ============================================================

def _marcar_flags_liberadas(session, verbose: bool = True) -> None:
    """Reproduz o trecho do VBS que muda os checkboxes na tela de parâmetros
    da ZWM115 ANTES do F8 (entre a seleção da variante e a execução).
    """
    try:
        session.findById(FLAG_DESMARCAR).selected = False
        if verbose:
            print(f"[OK] Flag DESmarcado: {FLAG_DESMARCAR}")
    except Exception as e:
        print(f"[AVISO] Não consegui desmarcar {FLAG_DESMARCAR}: {e}")

    for flag_id in FLAGS_MARCAR:
        try:
            session.findById(flag_id).selected = True
            if verbose:
                print(f"[OK] Flag marcado:    {flag_id}")
        except Exception as e:
            print(f"[AVISO] Não consegui marcar {flag_id}: {e}")

    # Foco no último flag (segue exatamente o VBS — não é estritamente
    # necessário, mas o SAP às vezes só atualiza estado interno após o focus).
    try:
        session.findById(FLAGS_MARCAR[-1]).setFocus()
    except Exception:
        pass

    time.sleep(PAUSA_CURTA)


# ============================================================
# API PÚBLICA
# ============================================================

def extrair_liberadas(session, verbose: bool = True) -> Optional[int]:
    """Roda todo o fluxo ZWM115 → Liberadas (QTD.OMs) e devolve o valor.

    Reaproveita 100% da navegação e leitura do
    `extrair_atribuidas_dia_atual` — única diferença é o
    `_marcar_flags_liberadas` entre selecionar a variante e o F8.
    """
    _fechar_popups(session)
    abrir_zwm115(session)
    selecionar_variante_atribuicao_do_dia(session, verbose=verbose)
    _marcar_flags_liberadas(session, verbose=verbose)
    executar_e_aguardar_resultado(session)
    return extrair_qtd_oms_do_tree(session, verbose=verbose)


# ============================================================
# EXECUÇÃO STANDALONE (pra teste isolado)
# ============================================================

def main() -> None:
    print("=" * 60)
    print("RESUMO_DIARIO — Etapa 03B: LIBERADAS do dia (ZWM115)")
    print("=" * 60)

    abrir_sap_logon()
    session = conectar_prd_sso()
    print(f"[OK] Sessão SAP pronta — usuário {session.Info.User}.")

    qtd = extrair_liberadas(session, verbose=True)
    print()
    print("=" * 60)
    print(f"[RESULTADO] LIBERADAS (QTD.OMs) = {qtd}")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[ERRO] {exc}")
        sys.exit(1)
