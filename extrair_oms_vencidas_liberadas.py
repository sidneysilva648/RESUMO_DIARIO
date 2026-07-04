"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 03G — Extrair OMs VENCIDAS LIBERADAS (ZWM115)
AUTOR  : Sidney Albuquerque (BEMOL S/A)

Diferença em relação a `extrair_oms_vencidas.py`:
   Este script DESmarca chkP_ATR e marca chkP_LIB + chkP_LIB2
   (todos juntos), e preenche apenas SO_DATA-HIGH (deixa
   SO_DATA-LOW com o default da variante "Atribuição do dia").

   Resultado esperado: total de OMs Liberadas Vencidas até o dia
   anterior útil.

VBS de referência (Sidney, 2026-06-16):
    abrir ZWM115 (F00022)
    F17 → matrícula 9751 → F8 → linha 0 "ATRIBUIÇÃO DO DIA" duplo-clique
    chkP_ATR  = false  ← DESmarca
    chkP_LIB  = true   ← marca
    chkP_LIB2 = true   ← marca
    SO_DATA-HIGH = dia anterior útil
    F8 → lê C 5 do tree
==============================================================
"""

from __future__ import annotations

import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

# Força UTF-8 no stdout/stderr (evita charmap no Task Scheduler)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from sap_login import abrir_sap_logon, conectar_prd_sso

# Reaproveita primitivas validadas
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
# CONFIG — flags do filtro VENCIDAS LIBERADAS
# ============================================================

# Flags na tela de parâmetros (mesma sequência do VBS gravado em 2026-06-16)
FLAG_ATR        = "wnd[0]/usr/chkP_ATR"     # DESmarcar
FLAG_LIB        = "wnd[0]/usr/chkP_LIB"     # marcar
FLAG_LIB2       = "wnd[0]/usr/chkP_LIB2"    # marcar
CAMPO_DATA_HIGH = "wnd[0]/usr/ctxtSO_DATA-HIGH"
BTN_F8          = "wnd[0]/tbar[1]/btn[8]"


def ultimo_dia_util(hoje: Optional[date] = None) -> date:
    if hoje is None:
        hoje = date.today()
    d = hoje - timedelta(days=1)
    while d.weekday() == 6:
        d -= timedelta(days=1)
    return d


def formatar_data_sap(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def _configurar_vencidas_liberadas(session, data_alvo: date,
                                   verbose: bool = True) -> None:
    """Reproduz literalmente o VBS:
    desmarca chkP_ATR, marca chkP_LIB + chkP_LIB2,
    preenche SO_DATA-HIGH com o dia anterior útil, F8."""
    data_str = formatar_data_sap(data_alvo)

    # 1. Configura flags (matchando o VBS gravado pelo Sidney):
    #    - chkP_ATR  = false  (desmarca ATRIBUÍDA)
    #    - chkP_LIB  = true   (marca LIBERADO)
    #    - chkP_LIB2 = true   (marca LIBERADO 2)
    try:
        session.findById(FLAG_ATR).selected = False
        if verbose:
            print(f"[OK] Flag DESmarcado: {FLAG_ATR}")
    except Exception as e:
        print(f"[AVISO] Não consegui desmarcar {FLAG_ATR}: {e}")

    for flag in (FLAG_LIB, FLAG_LIB2):
        try:
            session.findById(flag).selected = True
            if verbose:
                print(f"[OK] Flag marcado:    {flag}")
        except Exception as e:
            print(f"[AVISO] Não consegui marcar {flag}: {e}")

    # 2. Preenche SO_DATA-HIGH com o dia anterior útil
    try:
        high = session.findById(CAMPO_DATA_HIGH)
        high.text = data_str
        high.setFocus()
        high.caretPosition = len(data_str)
        if verbose:
            print(f"[OK] SO_DATA-HIGH = {data_str} (dia anterior útil)")
    except Exception as e:
        print(f"[AVISO] preencher SO_DATA-HIGH falhou: {e}")

    # 3. F8 executa
    session.findById(BTN_F8).press()
    time.sleep(PAUSA_MEDIA)


def extrair_oms_vencidas_liberadas(session, data_alvo: Optional[date] = None,
                                   verbose: bool = True) -> Optional[int]:
    """Roda o fluxo ZWM115 → OMs Liberadas Vencidas (QTD.OMs)."""
    if data_alvo is None:
        data_alvo = ultimo_dia_util()

    _fechar_popups(session)
    abrir_zwm115(session)
    selecionar_variante_atribuicao_do_dia(session, verbose=verbose)
    _configurar_vencidas_liberadas(session, data_alvo, verbose=verbose)
    time.sleep(2)
    return extrair_qtd_oms_do_tree(session, verbose=verbose)


def main() -> None:
    print("=" * 60)
    print("RESUMO_DIARIO — Etapa 03G: OMs LIBERADAS VENCIDAS (ZWM115)")
    print("=" * 60)
    abrir_sap_logon()
    session = conectar_prd_sso()
    data_ref = ultimo_dia_util()
    print(f"[INFO] Data alvo (dia anterior útil): {formatar_data_sap(data_ref)}")
    qtd = extrair_oms_vencidas_liberadas(session, data_alvo=data_ref, verbose=True)
    print()
    print("=" * 60)
    print(f"[RESULTADO] OMs LIBERADAS VENCIDAS até {formatar_data_sap(data_ref)} = {qtd}")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[ERRO] {exc}")
        sys.exit(1)
