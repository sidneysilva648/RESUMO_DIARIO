"""
==============================================================
PROJETO: RESUMO_DIARIO — Automação Bemol
ETAPA  : 03 — Gerar o card "Resumo Diário – Montagem Manaus"
AUTOR  : Sidney Albuquerque (BEMOL S/A)

ABORDAGEM: HTML + Playwright (definitiva, pedido do Sidney em
2026-05-27). Renderiza o dash via HTML+CSS puro e captura como
imagem usando Chromium headless. Vantagens:
  - 100% IDÊNTICO ao mockup (sem aproximações).
  - Tipografia, ícones SVG e cores precisas.
  - Cada execução parte de uma página limpa, zero risco de
    sombras ou sobreposições.

DEPENDÊNCIAS (instalar UMA vez):
    pip install playwright
    playwright install chromium

A pasta de instalação do Chromium fica em ~/.cache/ms-playwright
(Windows: %USERPROFILE%\AppData\Local\ms-playwright). Ocupa ~150 MB.
==============================================================
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional, Tuple
import base64


@dataclass
class Indicadores:
    sucesso: int = 0
    insucesso: int = 0
    data_desempenho: Optional[date] = None
    atribuida: Optional[int] = None
    liberada: Optional[int] = None
    data_fixa: Optional[int] = None
    pendente_com_nf: Optional[int] = None
    pendente_sem_nf: Optional[int] = None
    data_geral: Optional[date] = None
    om_vencidas: Optional[int] = None              # = Atribuídas Vencidas (compat)
    om_vencidas_liberadas: Optional[int] = None     # Novo: Liberadas Vencidas
    data_vencidas: Optional[date] = None

    @property
    def om_vencidas_atribuidas(self):
        """Alias semântico para om_vencidas."""
        return self.om_vencidas

    @property
    def total_vencidas(self):
        """Soma das vencidas Atribuídas + Liberadas."""
        partes = [self.om_vencidas, self.om_vencidas_liberadas]
        if all(p is None for p in partes):
            return None
        return sum(p or 0 for p in partes)

    @property
    def total_dia(self):
        return self.sucesso + self.insucesso

    @property
    def percent_sucesso(self):
        return (self.sucesso / self.total_dia * 100) if self.total_dia else 0.0

    @property
    def percent_insucesso(self):
        return (self.insucesso / self.total_dia * 100) if self.total_dia else 0.0

    @property
    def total_oms(self):
        partes = [self.atribuida, self.liberada, self.data_fixa,
                  self.pendente_com_nf, self.pendente_sem_nf]
        if all(p is None for p in partes): return None
        return sum(p or 0 for p in partes)


_MESES = {1:"jan",2:"fev",3:"mar",4:"abr",5:"mai",6:"jun",
          7:"jul",8:"ago",9:"set",10:"out",11:"nov",12:"dez"}

def _fmt_data(d, formato="%d/%b"):
    if d is None: return ""
    if formato == "%d/%b": return f"{d.day:02d}/{_MESES[d.month]}"
    if formato == "%d/%m": return f"{d.day:02d}/{d.month:02d}"
    return d.strftime(formato)

def _fmt_num(n):
    return "—" if n is None else str(n)

# ============================================================
# ÍCONES SVG INLINE (Material Design / Heroicons-style)
# ============================================================
_SVG_CHECK = "<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"white\" stroke-width=\"3.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><polyline points=\"20 6 9 17 4 12\"/></svg>"
_SVG_X = "<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"white\" stroke-width=\"3.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><line x1=\"18\" y1=\"6\" x2=\"6\" y2=\"18\"/><line x1=\"6\" y1=\"6\" x2=\"18\" y2=\"18\"/></svg>"
_SVG_PESSOAS = "<svg viewBox=\"0 0 24 24\" fill=\"white\" stroke=\"none\"><path d=\"M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z\"/></svg>"
_SVG_CAMINHAO = "<svg viewBox=\"0 0 24 24\" fill=\"white\" stroke=\"none\"><path d=\"M20 8h-3V4H3c-1.1 0-2 .9-2 2v11h2c0 1.66 1.34 3 3 3s3-1.34 3-3h6c0 1.66 1.34 3 3 3s3-1.34 3-3h2v-5l-3-4zM6 18.5c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5zm13.5-9l1.96 2.5H17V9.5h2.5zm-1.5 9c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5z\"/></svg>"
_SVG_CALENDARIO = "<svg viewBox=\"0 0 24 24\" fill=\"white\" stroke=\"none\"><path d=\"M19 3h-1V1h-2v2H8V1H6v2H5c-1.11 0-1.99.9-1.99 2L3 19c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 16H5V8h14v11zM7 10h5v5H7z\"/></svg>"
_SVG_DOCUMENTO = "<svg viewBox=\"0 0 24 24\" fill=\"white\" stroke=\"none\"><path d=\"M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z\"/></svg>"
_SVG_CLIPBOARD = "<svg viewBox=\"0 0 24 24\" fill=\"#13255A\" stroke=\"none\"><path d=\"M19 3h-4.18C14.4 1.84 13.3 1 12 1c-1.3 0-2.4.84-2.82 2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-7 0c.55 0 1 .45 1 1s-.45 1-1 1-1-.45-1-1 .45-1 1-1zm-2 14l-4-4 1.41-1.41L10 14.17l6.59-6.59L18 9l-8 8z\"/></svg>"
_SVG_GRAFICO = "<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#22AE6E\" stroke-width=\"2.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><polyline points=\"22 12 18 12 15 21 9 3 6 12 2 12\"/></svg>"
_SVG_RELOGIO = "<svg viewBox=\"0 0 24 24\"><circle cx=\"12\" cy=\"12\" r=\"10\" fill=\"#E03E52\"/><circle cx=\"12\" cy=\"12\" r=\"10\" fill=\"none\" stroke=\"white\" stroke-width=\"1.5\"/><polyline points=\"12 6 12 12 16 14\" fill=\"none\" stroke=\"white\" stroke-width=\"2.2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg>"
_SVG_CAL_ALERTA = "<svg viewBox=\"0 0 28 28\" fill=\"none\" stroke=\"#E03E52\" stroke-width=\"2.5\"><rect x=\"3\" y=\"5\" width=\"18\" height=\"16\" rx=\"2\" ry=\"2\"/><line x1=\"16\" y1=\"2\" x2=\"16\" y2=\"6\"/><line x1=\"8\" y1=\"2\" x2=\"8\" y2=\"6\"/><line x1=\"3\" y1=\"10\" x2=\"21\" y2=\"10\"/><circle cx=\"22\" cy=\"22\" r=\"4\" fill=\"#E03E52\" stroke=\"white\" stroke-width=\"1.5\"/><line x1=\"22\" y1=\"20\" x2=\"22\" y2=\"22.5\" stroke=\"white\" stroke-width=\"1.6\"/><circle cx=\"22\" cy=\"24\" r=\"0.6\" fill=\"white\" stroke=\"none\"/></svg>"
_SVG_ATENCAO_PEQ = "<svg viewBox=\"0 0 24 24\" fill=\"white\"><path d=\"M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z\"/></svg>"
_SVG_CHECK_AMARELO = "<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"white\" stroke-width=\"3.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><polyline points=\"20 6 9 17 4 12\"/></svg>"
_SVG_BARCHART = "<svg viewBox=\"0 0 24 24\" fill=\"white\"><path d=\"M5 9.2h3v9.6H5zM10.6 5h2.8v13.8h-2.8zM16.2 13H19v5.8h-2.8z\"/></svg>"
_SVG_CUBO = "<svg viewBox=\"0 0 24 24\" fill=\"#2161D5\" stroke=\"none\"><path d=\"M21 16.5c0 .38-.21.71-.53.88l-7.9 4.44c-.16.12-.36.18-.57.18-.21 0-.41-.06-.57-.18l-7.9-4.44A.991.991 0 0 1 3 16.5v-9c0-.38.21-.71.53-.88l7.9-4.44c.16-.12.36-.18.57-.18.21 0 .41.06.57.18l7.9 4.44c.32.17.53.5.53.88v9zM12 4.15L6.04 7.5 12 10.85l5.96-3.35L12 4.15zM5 15.91l6 3.38v-6.71L5 9.21v6.7zm14 0v-6.7l-6 3.37v6.71l6-3.38z\"/></svg>"

# ============================================================
# CSS DO DASH (reproduz o mockup ChatGPT pixel a pixel)
# ============================================================

_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
  background: #F4F7FC;
  width: 1604px; height: 980px;
  padding: 24px;
}
.card {
  background: white;
  border-radius: 18px;
  border: 1px solid #DCE2EB;
}
/* HEADER novo estilo Bemol — faixa azul-clara com logo grande centralizada */
.logo-area {
  background: #EAF3FF;
  padding: 28px 0;
  border-radius: 18px;
  text-align: center;
}
.logo-area img {
  display: inline-block;
  max-height: 112px;
  width: auto;
  vertical-align: middle;
}
.titulo {
  text-align: center;
  color: #1E57C4;
  font-size: 36px;
  font-weight: 800;
  letter-spacing: 2.5px;
  margin-top: 18px;
  margin-bottom: 8px;
}
.data {
  text-align: center;
  color: #5A6878;
  font-size: 22px;
  font-weight: 600;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
}
.data svg { width: 24px; height: 24px; fill: #5A6878; }

.body {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
  margin-top: 18px;
}

.section-title {
  display: flex; align-items: center; gap: 14px;
  font-size: 26px; font-weight: 700;
  color: #13255A;
  padding: 22px 28px 18px;
  border-bottom: 1px solid #ECF0F5;
}
.section-title svg { width: 30px; height: 30px; flex-shrink: 0; }
.section-title .sub { font-weight: 600; font-size: 22px; margin-left: 12px; }

.desempenho .cards { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; padding: 24px 28px 0; }
.metric-card {
  border-radius: 18px;
  padding: 24px 12px;
  text-align: center;
}
.metric-card.sucesso { background: #E8F8EE; }
.metric-card.insucesso { background: #FCEAEC; }
.metric-card .icon-circle {
  width: 78px; height: 78px;
  border-radius: 50%;
  margin: 0 auto 14px;
  display: flex; align-items: center; justify-content: center;
}
.metric-card .icon-circle svg { width: 42px; height: 42px; }
.metric-card.sucesso .icon-circle { background: #22AE6E; }
.metric-card.insucesso .icon-circle { background: #E03E52; }
.metric-card .label {
  font-size: 22px; font-weight: 600; color: #6B7585;
  letter-spacing: 0.5px;
  margin-bottom: 10px;
}
.metric-card.sucesso .label { color: #22AE6E; }
.metric-card.insucesso .label { color: #E03E52; }
.metric-card .value {
  font-size: 78px; font-weight: 800;
  line-height: 1; margin-bottom: 10px;
}
.metric-card.sucesso .value { color: #22AE6E; }
.metric-card.insucesso .value { color: #E03E52; }
.metric-card .pct { font-size: 30px; font-weight: 700; }
.metric-card.sucesso .pct { color: #22AE6E; }
.metric-card.insucesso .pct { color: #E03E52; }

.total-dia {
  background: #EEF4FC;
  border-radius: 18px;
  display: flex; align-items: center; gap: 20px;
  padding: 22px 28px;
  margin: 24px 28px 28px;
}
.total-dia .cube { width: 78px; height: 78px; flex-shrink: 0; }
.total-dia .cube svg { width: 100%; height: 100%; }
.total-dia .right { flex-grow: 1; text-align: center; }
.total-dia .lbl { font-size: 22px; font-weight: 700; color: #2161D5; }
.total-dia .val { font-size: 64px; font-weight: 800; color: #2161D5; line-height: 1; }

.geral-list { padding: 14px 28px 18px; }
.geral-item {
  display: grid;
  grid-template-columns: 56px 1fr auto;
  align-items: center;
  gap: 18px;
  padding: 14px 0;
  border-bottom: 1px solid #F0F2F5;
}
.geral-item:last-child { border-bottom: none; }
.geral-item .icon-circle {
  width: 50px; height: 50px;
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
}
.geral-item .icon-circle svg { width: 28px; height: 28px; }
.geral-item .label { font-size: 22px; font-weight: 600; color: #424A5A; letter-spacing: 0.5px; }
.geral-item .value { font-size: 34px; font-weight: 800; }

.cor-atribuida { background: #2161D5; } .v-atribuida { color: #2161D5; }
.cor-liberada { background: #22AE6E; } .v-liberada { color: #22AE6E; }
.cor-data-fixa { background: #F09827; } .v-data-fixa { color: #F09827; }
.cor-pend-com { background: #7C4DC4; } .v-pend-com { color: #7C4DC4; }
.cor-pend-sem { background: #F5B228; } .v-pend-sem { color: #F5B228; }

.total-oms {
  background: #13255A;
  color: white;
  border-radius: 14px;
  margin: 14px 28px 26px;
  padding: 18px 28px;
  display: flex; justify-content: space-between; align-items: center;
}
.total-oms .lbl { font-size: 24px; font-weight: 700; }
.total-oms .val { font-size: 44px; font-weight: 800; }

.atencao {
  background: white;
  border-radius: 18px;
  border: 1px solid #DCE2EB;
  margin-top: 22px;
  padding: 24px 32px;
  display: grid;
  grid-template-columns: auto 1fr auto auto;
  gap: 24px;
  align-items: center;
}
.atencao .relogio { width: 84px; height: 84px; }
.atencao .info { display: flex; flex-direction: column; gap: 6px; }
.atencao .info .at { font-size: 30px; font-weight: 800; color: #E03E52; }
.atencao .info .sub { font-size: 20px; font-weight: 700; color: #5A6175; }
.atencao .num { font-size: 88px; font-weight: 800; color: #E03E52; line-height: 1; text-align: center; min-width: 240px; }
.atencao .cal { width: 72px; height: 72px; display: flex; align-items: center; justify-content: center; }
.atencao .cal svg { width: 100%; height: 100%; }

/* === VENCIDAS card (rodapé) === */
.vencidas-card {
  background: #FFF;
  border: 1px solid #F4C0C0;
  border-radius: 12px;
  margin-top: 16px;
  padding: 14px 22px;
  font-family: 'Segoe UI', sans-serif;
}
.vc-header { display: flex; align-items: center; gap: 10px; padding-bottom: 6px; }
.vc-alert {
  width: 32px; height: 32px;
  background: #E03E52;
  border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
}
.vc-alert svg { width: 18px; height: 18px; }
.vc-title {
  color: #E03E52;
  font-weight: 800;
  font-size: 22px;
  letter-spacing: 1px;
}
.vc-rows { display: flex; flex-direction: column; gap: 4px; }
.vc-row, .vc-total {
  display: grid;
  grid-template-columns: 38px 1fr auto;
  align-items: center;
  gap: 12px;
  padding: 6px 6px;
}
.vc-ico {
  width: 30px; height: 30px;
  border-radius: 6px;
  display: flex; align-items: center; justify-content: center;
}
.vc-ico svg { width: 18px; height: 18px; }
.vc-ico-pess { background: #E03E52; }
.vc-ico-check { background: #F5B228; }
.vc-ico-bar { background: #E03E52; }
.vc-label { font-size: 18px; color: #2D2D2D; font-weight: 600; }
.vc-value { font-size: 24px; font-weight: 800; text-align: right; }
.vc-red { color: #E03E52; }
.vc-amber { color: #F5B228; }
.vc-red-strong { color: #E03E52; font-size: 28px; }
.vc-total {
  border-top: 1px solid #F4C0C0;
  margin-top: 4px;
  padding-top: 8px;
}
.vc-total-label { font-weight: 800; color: #E03E52; letter-spacing: 0.5px; }

/* Logo Bemol no centro do header */
.header .logo-wrap {
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  background: white;
  padding: 6px 14px;
  border-radius: 12px;
  display: flex; align-items: center;
  box-shadow: 0 2px 8px rgba(0,0,0,0.15);
}
.header .logo-wrap img { height: 56px; display: block; }
.header { position: relative; }
"""


# ============================================================
# RENDER HTML + PLAYWRIGHT
# ============================================================

def _logo_base64(pasta: Path) -> Optional[str]:
    """Procura logo (Bemol.logo.png / logo*.png / bemol*) na pasta e
    devolve string data:image/...;base64,... pra embutir no <img src>.
    Retorna None se nenhuma logo for encontrada."""
    candidatos = (list(pasta.glob("*[Bb]emol*.png")) +
                  list(pasta.glob("*[Ll]ogo*.png")) +
                  list(pasta.glob("*[Bb]emol*.jpg")) +
                  list(pasta.glob("*[Ll]ogo*.jpg")))
    if not candidatos:
        return None
    arq = candidatos[0]
    mime = "image/png" if arq.suffix.lower() == ".png" else "image/jpeg"
    with open(arq, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _montar_html(ind: Indicadores, pasta: Optional[Path] = None) -> str:
    """Monta HTML completo do dash com os indicadores preenchidos."""
    data_h = _fmt_data(ind.data_desempenho) if ind.data_desempenho else ""
    data_g = _fmt_data(ind.data_geral) if ind.data_geral else ""
    data_v = _fmt_data(ind.data_vencidas, "%d/%m") if ind.data_vencidas else ""

    # Data extensa em português pro novo header
    _DIAS = ["segunda-feira","terça-feira","quarta-feira","quinta-feira",
             "sexta-feira","sábado","domingo"]
    _MESES_EXT = {1:"janeiro",2:"fevereiro",3:"março",4:"abril",5:"maio",
                  6:"junho",7:"julho",8:"agosto",9:"setembro",
                  10:"outubro",11:"novembro",12:"dezembro"}
    # SEMPRE usa o dia ATUAL (quando o robô roda), não o dia do desempenho
    # — pedido do Sidney em 2026-05-28.
    from datetime import date as _date_today
    d = _date_today.today()
    data_extenso = (f"{_DIAS[d.weekday()]}, {d.day} de "
                    f"{_MESES_EXT[d.month]} de {d.year}")

    # Logo Bemol centralizada na faixa azul-clara
    logo_img_only = ""
    if pasta is not None:
        logo_b64 = _logo_base64(pasta)
        if logo_b64:
            logo_img_only = f'<img src="{logo_b64}" alt="Bemol">'

    # Ícone calendário azul-cinza pra usar no .data
    _SVG_CALENDARIO_AZUL = ('<svg viewBox="0 0 24 24" fill="#5A6878">'
                            '<path d="M19 3h-1V1h-2v2H8V1H6v2H5c-1.11 0-1.99.9-1.99 2'
                            'L3 19c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 '
                            '16H5V8h14v11zM7 10h5v5H7z"/></svg>')

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>{_CSS}</style></head>
<body>

<!-- HEADER novo estilo Bemol -->
<div class="logo-area">
  {logo_img_only}
</div>
<div class="titulo">RESUMO DIÁRIO – MONTAGEM MANAUS</div>
<div class="data">{_SVG_CALENDARIO_AZUL} {data_extenso}</div>

<div class="body">

  <!-- DESEMPENHO DO DIA -->
  <div class="card desempenho">
    <div class="section-title">{_SVG_GRAFICO} DESEMPENHO DO DIA</div>
    <div class="cards">
      <div class="metric-card sucesso">
        <div class="icon-circle">{_SVG_CHECK}</div>
        <div class="label">SUCESSO</div>
        <div class="value">{ind.sucesso}</div>
        <div class="pct">{ind.percent_sucesso:.0f}%</div>
      </div>
      <div class="metric-card insucesso">
        <div class="icon-circle">{_SVG_X}</div>
        <div class="label">INSUCESSO</div>
        <div class="value">{ind.insucesso}</div>
        <div class="pct">{ind.percent_insucesso:.0f}%</div>
      </div>
    </div>
    <div class="total-dia">
      <div class="cube">{_SVG_CUBO}</div>
      <div class="right">
        <div class="lbl">TOTAL DO DIA</div>
        <div class="val">{ind.total_dia}</div>
      </div>
    </div>
  </div>

  <!-- GERAL DE OMs -->
  <div class="card geral">
    <div class="section-title">{_SVG_CLIPBOARD} GERAL DE OMs <span class="sub">– {data_g}</span></div>
    <div class="geral-list">
      <div class="geral-item">
        <div class="icon-circle cor-atribuida">{_SVG_PESSOAS}</div>
        <div class="label">ATRIBUÍDA</div>
        <div class="value v-atribuida">{_fmt_num(ind.atribuida)}</div>
      </div>
      <div class="geral-item">
        <div class="icon-circle cor-liberada">{_SVG_CAMINHAO}</div>
        <div class="label">LIBERADA</div>
        <div class="value v-liberada">{_fmt_num(ind.liberada)}</div>
      </div>
      <div class="geral-item">
        <div class="icon-circle cor-data-fixa">{_SVG_CALENDARIO}</div>
        <div class="label">DATA FIXA</div>
        <div class="value v-data-fixa">{_fmt_num(ind.data_fixa)}</div>
      </div>
      <div class="geral-item">
        <div class="icon-circle cor-pend-com">{_SVG_DOCUMENTO}</div>
        <div class="label">PENDENTE COM NF</div>
        <div class="value v-pend-com">{_fmt_num(ind.pendente_com_nf)}</div>
      </div>
      <div class="geral-item">
        <div class="icon-circle cor-pend-sem">{_SVG_DOCUMENTO}</div>
        <div class="label">PENDENTE SEM NF</div>
        <div class="value v-pend-sem">{_fmt_num(ind.pendente_sem_nf)}</div>
      </div>
    </div>
    <div class="total-oms">
      <div class="lbl">TOTAL DE OMs</div>
      <div class="val">{_fmt_num(ind.total_oms)}</div>
    </div>
  </div>

</div>

<!-- VENCIDAS (rodapé) -->
<div class="vencidas-card">
  <div class="vc-header">
    <div class="vc-alert">{_SVG_ATENCAO_PEQ}</div>
    <div class="vc-title">VENCIDAS ATÉ {data_v}</div>
  </div>
  <div class="vc-rows">
    <div class="vc-row">
      <span class="vc-ico vc-ico-pess">{_SVG_PESSOAS}</span>
      <span class="vc-label">Atribuídas</span>
      <span class="vc-value vc-red">{_fmt_num(ind.om_vencidas)}</span>
    </div>
    <div class="vc-row">
      <span class="vc-ico vc-ico-check">{_SVG_CHECK_AMARELO}</span>
      <span class="vc-label">Liberadas</span>
      <span class="vc-value vc-amber">{_fmt_num(ind.om_vencidas_liberadas)}</span>
    </div>
    <div class="vc-total">
      <span class="vc-ico vc-ico-bar">{_SVG_BARCHART}</span>
      <span class="vc-label vc-total-label">TOTAL VENCIDAS</span>
      <span class="vc-value vc-red-strong">{_fmt_num(ind.total_vencidas)}</span>
    </div>
  </div>
</div>

</body></html>"""


def gerar_dash(indicadores: Indicadores,
               pasta_saida: Path,
               nome_base: str = "resumo_diario") -> Tuple[Path, Path]:
    """Renderiza o dash via HTML+Playwright e salva como JPG.

    Returns (jpg_path, jpg_path) — compatível com orquestrador.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise RuntimeError(
            "Playwright não está instalado. Rode:\n"
            "    pip install playwright\n"
            "    playwright install chromium"
        )

    pasta = Path(pasta_saida)
    pasta.mkdir(parents=True, exist_ok=True)
    html = _montar_html(indicadores, pasta=pasta)

    saida = pasta / f"{nome_base}.jpg"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        # Viewport com altura grande pra acomodar todo o conteúdo
        # (header novo + body + faixa ATENÇÃO). O full_page=True
        # captura a página inteira automaticamente.
        page = browser.new_page(viewport={"width": 1604, "height": 1200},
                                device_scale_factor=1)
        page.set_content(html, wait_until="networkidle")
        page.screenshot(path=str(saida), type="jpeg", quality=92,
                        full_page=True)
        browser.close()

    return saida, saida


# ============================================================
# Teste isolado
# ============================================================
if __name__ == "__main__":
    exemplo = Indicadores(
        sucesso=397, insucesso=85,
        data_desempenho=date(2026, 5, 26),
        atribuida=408, liberada=279, data_fixa=50,
        pendente_com_nf=93, pendente_sem_nf=490,
        data_geral=date(2026, 5, 27),
        om_vencidas=36, data_vencidas=date(2026, 5, 26),
    )
    pasta = Path(__file__).parent
    out, _ = gerar_dash(exemplo, pasta, nome_base="resumo_diario_teste")
    print(f"[OK] Dash gerado: {out}")
