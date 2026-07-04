"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 03F — Extrair OMs VENCIDAS ATRIBUÍDAS (ZWM115)
AUTOR  : Sidney Albuquerque (BEMOL S/A)

REGRA DE DATA (importante):
    Sempre puxa do "dia anterior útil" — pula domingo.
      hoje seg → ontem útil = sáb
      hoje ter → ontem útil = seg
      hoje sáb → ontem útil = sex
    Quando rodar na segunda-feira, automaticamente busca o sábado.

Fluxo (baseado no novo VBS gravado pelo Sidney em 2026-06-18):
    1. Abre ZWM115 (favorito F00022).
    2. F17 → digita matrícula 9751 → F8 → seleciona linha 0
       (variante criada pelo 9751 — vem da função reaproveitada
       de `extrair_atribuidas_dia_atual.selecionar_variante_atribuicao_do_dia`).
    3. Preenche SO_DATA-HIGH = dia anterior útil.
       (Não toca em chkP_ATR / chkP_LIB / SO_DATA-LOW — a variante
       já vem com tudo configurado.)
    4. F8 executa.
    5. Lê QTD.OMs do tree (mesmo cntlCC_AREAS_TRAB).

Reaproveita do `extrair_atribuidas_dia_atual`:
    abrir_zwm115, selecionar_variante_atribuicao_do_dia,
    extrair_qtd_oms_do_tree, _fechar_popups, pausas.
==============================================================
"""

from __future__ import annotations

import sys
import time
from datetime import date, timedelta
from typing import Optional

from sap_login import abrir_sap_logon, conectar_prd_sso

from extrair_atribuidas_dia_atual import (
    abrir_zwm115,
    selecionar_variante_atribuicao_do_dia,
    extrair_qtd_oms_do_tree,
    _fechar_popups,
    PAUSA_CURTA,
    PAUSA_MEDIA,
)


# ============================================================
# CONFIG
# ============================================================

CAMPO_DATA_HIGH = "wnd[0]/usr/ctxtSO_DATA-HIGH"
BTN_F8          = "wnd[0]/tbar[1]/btn[8]"


# ============================================================
# DATA — dia anterior útil (pula domingo)
# ============================================================
# Definida localmente pra evitar import circular com o orquestrador
# (que vai importar este módulo).

def ultimo_dia_util(hoje: Optional[date] = None) -> date:
    if hoje is None:
        hoje = date.today()
    d = hoje - timedelta(days=1)
    while d.weekday() == 6:   # 6 = domingo
        d -= timedelta(days=1)
    return d


def formatar_data_sap(d: date) -> str:
    return d.strftime("%d.%m.%Y")


# ============================================================
# NAVEGAÇÃO / EXECUÇÃO
# ============================================================

def _aplicar_data_e_executar(session, data_alvo: date,
                             verbose: bool = True) -> None:
    """Depois da variante aplicada, sobrescreve SO_DATA-HIGH com o dia
    anterior útil e dá F8. Segue exatamente o VBS gravado em 2026-06-18.
    """
    data_str = formatar_data_sap(data_alvo)

    try:
        high = session.findById(CAMPO_DATA_HIGH)
        high.text = data_str
        high.setFocus()
        high.caretPosition = len(data_str)
        if verbose:
            print(f"[OK] SO_DATA-HIGH = {data_str} (dia anterior útil)")
    except Exception as e:
        print(f"[AVISO] preencher SO_DATA-HIGH falhou: {e}")

    # F8 executa
    session.findById(BTN_F8).press()
    time.sleep(PAUSA_MEDIA)


# ============================================================
# API PÚBLICA
# ============================================================

def extrair_oms_vencidas(session, data_alvo: Optional[date] = None,
                         verbose: bool = True) -> Optional[int]:
    """Roda o fluxo ZWM115 → OMs vencidas ATRIBUÍDAS e devolve a QTD.OMs.

    Args:
      session   : sessão SAP já autenticada.
      data_alvo : data de referência (dia anterior útil). Se None,
                  calcula automaticamente via `ultimo_dia_util()`.
      verbose   : imprime logs de diagnóstico.

    Returns:
      Quantidade de OMs vencidas atribuídas (int) ou None se falhar.
    """
    if data_alvo is None:
        data_alvo = ultimo_dia_util()

    _fechar_popups(session)
    abrir_zwm115(session)

    # 1) F17 → ENAME-LOW=9751 → seleciona linha 0 (variante do 9751)
    selecionar_variante_atribuicao_do_dia(session, verbose=verbose)

    # 2) Sobrescreve SO_DATA-HIGH com dia anterior + F8
    _aplicar_data_e_executar(session, data_alvo, verbose=verbose)

    # Margem pra tree popular antes de ler
    time.sleep(2)

    return extrair_qtd_oms_do_tree(session, verbose=verbose)


# ============================================================
# EXECUÇÃO STANDALONE
# ============================================================

def main() -> None:
    print("=" * 60)
    print("RESUMO_DIARIO — Etapa 03F: OMs VENCIDAS ATRIBUÍDAS (ZWM115)")
    print("=" * 60)

    abrir_sap_logon()
    session = conectar_prd_sso()
    print(f"[OK] Sessão SAP pronta — usuário {session.Info.User}.")

    data_ref = ultimo_dia_util()
    print(f"[INFO] Data de referência (dia anterior útil): "
          f"{formatar_data_sap(data_ref)}")

    qtd = extrair_oms_vencidas(session, data_alvo=data_ref, verbose=True)
    print()
    print("=" * 60)
    print(f"[RESULTADO] OMs VENCIDAS ATRIBUÍDAS até "
          f"{formatar_data_sap(data_ref)} = {qtd}")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[ERRO] {exc}")
        sys.exit(1)
