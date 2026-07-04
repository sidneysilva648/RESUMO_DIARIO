"""
exemplo_uso.py
==============

Exemplo mínimo de como consumir o módulo `sap_login` em um script de extração.
A nova API exporta `abrir_sap_logon()` e `conectar_prd_sso()`, que devolve
direto a `session` autenticada via SSO.
"""

from sap_login import abrir_sap_logon, conectar_prd_sso


def main() -> None:
    try:
        abrir_sap_logon()
        session = conectar_prd_sso()
    except Exception as exc:
        print(f"[ERRO] Falha ao abrir o SAP: {exc}")
        return

    print(f"Usuário  : {session.Info.User}")
    print(f"Mandante : {session.Info.Client}")
    print(f"Sistema  : {session.Info.SystemName}")
    print(f"Tela     : {session.ActiveWindow.Text}")

    # A partir daqui o script de extração pode chamar transações, ex.:
    # session.findById("wnd[0]/tbar[0]/okcd").text = "/nIW39"
    # session.findById("wnd[0]").sendVKey(0)


if __name__ == "__main__":
    main()
