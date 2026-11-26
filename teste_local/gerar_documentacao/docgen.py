"""
Gerador dos 4 PDFs da documentação (raiz do projeto): HTML + Chrome headless.
Uso: python teste_local/gerar_documentacao/gerar_1_apresentacao.py (e 2, 3, 4). Os .json guardam trechos dos
documentos de 22/11 reaproveitados (contas de rota, inputs) e a lista de abas do Excel (gerar_4 lê o Excel de saida).
"""
import html as _html
import subprocess
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]   # pasta do projeto
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
VERSAO = "Versão de 26/11/2026"
CSS = (AQUI / "estilo_base.css").read_text(encoding="utf-8") + (AQUI / "estilo_extra.css").read_text(encoding="utf-8")
CSS += """
  .rodape { font-size: 7.6pt; color: #7a8494; margin-top: 24px; border-top: 1px solid var(--linha); padding-top: 4px; }
  td.n, th.n { text-align: right; white-space: nowrap; }
  tr.tot td { font-weight: 700; background: var(--azul-claro) !important; }
  .grande { font-size: 22pt; font-weight: 700; color: var(--azul); line-height: 1.1; }
  .kpis { display: flex; gap: 10px; margin: 8px 0 12px; }
  .kpis > div { flex: 1; border: 1px solid var(--linha); border-radius: 8px; padding: 8px 10px; background: var(--fundo); break-inside: avoid; }
  .kpis .rot { font-size: 8.4pt; color: var(--cinza); }
  .ok { color: #24572f; font-weight: 700; } .nok { color: #8d2318; font-weight: 700; }
"""


def esc(t):
    return _html.escape(str(t), quote=False)


def num(x, casas=1, unidade=""):
    """Número no formato brasileiro (1.234,5)."""
    if x is None:
        return "–"
    s = f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s + unidade


def sinal(x, casas=1, unidade="h"):
    return ("+" if x > 0 else "") + num(x, casas, unidade)


def tabela(cab, linhas, num_cols=(), classe="", tot=()):
    """cab: títulos; linhas: listas de células (str/HTML); num_cols: índices alinhados à direita; tot: linhas em destaque."""
    th = "".join(f'<th class="{"n" if i in num_cols else ""}">{c}</th>' for i, c in enumerate(cab))
    trs = []
    for k, l in enumerate(linhas):
        tds = "".join(f'<td class="{"n" if i in num_cols else ""}">{c}</td>' for i, c in enumerate(l))
        trs.append(f'<tr class="{"tot" if k in tot else ""}">{tds}</tr>')
    return f'<table class="{classe}"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table>'


def caixa(texto, titulo="", tipo=""):
    t = f'<span class="tit">{titulo}</span>' if titulo else ""
    return f'<div class="caixa {tipo}">{t}{texto}</div>'


def lista(itens, classe=""):
    return f'<ul class="{classe}">' + "".join(f"<li>{i}</li>" for i in itens) + "</ul>"


def passos(itens):
    return '<ol class="passos">' + "".join(f"<li>{i}</li>" for i in itens) + "</ol>"


def conta(texto):
    return f"<pre>{texto}</pre>"


def documento(nome_arquivo, titulo_curto, sup, titulo, sub, info, secoes):
    """secoes: lista de (num, titulo, corpo_html, continua)."""
    sumario = "".join(f'<div><b>{n}</b>{esc(t)}</div>' for n, t, _, _ in secoes)
    corpo = []
    for n, t, c, continua in secoes:
        corpo.append(f'<section class="secao{" continua" if continua else ""}"><h1><span class="num">{n}</span>{esc(t)}</h1>'
                     f'{c}</section>')
    html = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>{esc(titulo_curto)}</title>
<style>{CSS.replace("Rodagem de Malha 2.0 · Documentação", titulo_curto).replace("Versão de 22/11/2026", VERSAO)}</style></head><body>
<div class="capa"><div class="faixa"><div class="sup">{sup}</div><h0>{titulo}</h0><div class="sub">{sub}</div></div>
<div class="info">{info}<p class="pequeno">{VERSAO}</p></div></div>
<section class="secao"><h1>Sumário</h1><div class="sumario">{sumario}</div></section>
{"".join(corpo)}
</body></html>"""
    arq_html = AQUI / (Path(nome_arquivo).stem + ".html")
    arq_html.write_text(html, encoding="utf-8")
    pdf = RAIZ / nome_arquivo
    perfil = Path.home() / "AppData" / "Local" / "Temp" / "rodagem_perfil_chrome"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={perfil}",
                    f"--print-to-pdf={pdf}", arq_html.as_uri()], check=True, capture_output=True, timeout=180)
    return pdf
