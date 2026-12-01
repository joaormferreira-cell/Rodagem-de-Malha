"""
Base dos Excel de racional (SOC novo e rotas expressas).
Mesmo padrão do Excel da Rodagem (malha/excel_padrao.py): cor na aba, A1 = nº de abas com check FALSE,
A2 = nº de FALSE na linha 3, B1 = o que a aba mostra, B2 = fonte, linha 3 = um check por coluna, linha 4 = cabeçalho,
dados a partir de B5. Nenhum número ou texto digitado dentro de fórmula: tudo aponta para a aba Premissas (nomes P_...).
As fórmulas são gravadas sem valor; quem calcula é o Excel (o script confere abrindo o arquivo no Excel).
"""
import math
import sys
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Optional

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import numpy as np                                    # noqa: E402
import xlsxwriter                                     # noqa: E402
from xlsxwriter.utility import xl_rowcol_to_cell      # noqa: E402

from malha.excel_padrao import COR, L_CAB, L_CHECK, L_DADOS, Formatos, realcar_falso   # noqa: E402

ABA_CHECK, ABA_PREMISSAS, ABA_LEIA = "Check", "Premissas", "Leia-me"
MAX_ABAS = 40
FMT_DATA = "mmm/yy"
SEM_ERRO = "=SUMPRODUCT(--ISERROR({R}))=0"
SEM_ERRO_NEM_NEGATIVO = '=AND(SUMPRODUCT(--ISERROR({R}))=0,COUNTIF({R},"<0")=0)'


def ref(linha, col, aba=None, fixa=True):
    r = xl_rowcol_to_cell(linha, col, row_abs=fixa, col_abs=fixa)
    return f"'{aba}'!{r}" if aba else r


def faixa(l1, c1, l2, c2, aba=None):
    r = f"{xl_rowcol_to_cell(l1, c1, True, True)}:{xl_rowcol_to_cell(l2, c2, True, True)}"
    return f"'{aba}'!{r}" if aba else r


def _vazio(v):
    return v is None or (isinstance(v, float) and math.isnan(v)) or v is np.nan or (
        not isinstance(v, str) and v != v)


class Livro:
    """Um arquivo: cria as abas na ordem pedida e guarda o que cada aba confere (para a aba Check)."""

    def __init__(self, caminho, abas):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.wb = xlsxwriter.Workbook(str(self.caminho), {"use_future_functions": True})
        self.f = Formatos(self.wb)
        self.ws, self.confere, self.descricao = {}, {}, {}
        for nome, cor in abas:
            w = self.wb.add_worksheet(nome)
            w.hide_gridlines(2)
            w.set_column(0, 0, 2.6)
            if cor:
                w.set_tab_color(cor)
            self.ws[nome] = w

    # ---- topo padrão ----
    def topo(self, nome, descricao, fonte, ref_checks=None, confere=""):
        w, f = self.ws[nome], self.f
        w.write_formula(0, 0, f"=COUNTIF('{ABA_CHECK}'!$C$3:$C${3 + MAX_ABAS},FALSE)", f(bold=True, align="center"))
        faixas = [ref_checks] if isinstance(ref_checks, str) else list(ref_checks or [])   # uma faixa por tabela da aba
        w.write_formula(1, 0, "=" + ("+".join(f"COUNTIF({r},FALSE)" for r in faixas) or "0"), f(bold=True, align="center"))
        w.conditional_format(0, 0, 1, 0, {"type": "cell", "criteria": ">", "value": 0,
                                          "format": f(bold=True, font_color=COR["falso"])})
        w.write(0, 1, descricao, f(italic=True))
        w.write(1, 1, fonte, f.nota())
        self.descricao[nome] = descricao
        if confere:
            self.confere[nome] = confere
        return w

    def check(self, nome, linha, col, formula):
        """Um check solto (fora de tabela), em cinza itálico; vermelho se FALSE."""
        w = self.ws[nome]
        w.write_formula(linha, col, formula, self.f.check())
        realcar_falso(w, self.f, linha, col, linha, col)

    def escrever(self, w, linha, col, v, fmt):
        if _vazio(v):
            w.write_blank(linha, col, None, fmt)
        elif isinstance(v, str) and v.startswith("="):
            w.write_formula(linha, col, v, fmt)
        elif isinstance(v, str):
            w.write_string(linha, col, v, fmt)
        elif isinstance(v, (bool, np.bool_)):
            w.write_boolean(linha, col, bool(v), fmt)
        elif isinstance(v, (datetime, date)):
            w.write_datetime(linha, col, v, fmt)
        else:
            w.write_number(linha, col, float(v), fmt)

    # ---- aba Premissas: valores com nome (P_...) ----
    def premissas(self, lista, fonte, blocos=()):
        """
        lista: [(nome, premissa, valor ou "=fórmula", formato, onde é usada)].
        blocos: tabelas pequenas à direita: [(titulo das colunas, linhas, formatos, {nome: (coluna, l1, l2)})].
        """
        w, f = self.ws[ABA_PREMISSAS], self.f
        n = len(lista)
        self.topo(ABA_PREMISSAS, "Premissas usadas nas fórmulas e nos checks do arquivo (mudar aqui muda todas as contas).",
                  fonte, faixa(L_CHECK, 1, L_CHECK, 3), "Nenhuma premissa vazia")
        w.write_formula(L_CHECK, 2, f"=COUNTBLANK({faixa(L_DADOS, 2, L_DADOS + n - 1, 2)})=0", f.check())
        realcar_falso(w, f, L_CHECK, 1, L_CHECK, 3)
        w.write_row(L_CAB, 1, ["Premissa", "Valor", "Onde é usada", "Nome na fórmula"], f.cabecalho(COR["cab_premissa"]))
        caixa = {"border": 1, "border_color": COR["separador"], "align": "center"}
        for i, (nome, rotulo, valor, fmt, uso) in enumerate(lista):
            w.write(L_DADOS + i, 1, rotulo, f.dado())
            self.escrever(w, L_DADOS + i, 2, valor, f(num_format=fmt, **caixa) if fmt else f(**caixa))
            w.write(L_DADOS + i, 3, uso, f.dado(italic=True))
            w.write(L_DADOS + i, 4, nome, f.dado(font_color=COR["nota"]))
            self.wb.define_name(nome, f"='{ABA_PREMISSAS}'!{ref(L_DADOS + i, 2)}")
        w.set_column(1, 1, 52)
        w.set_column(2, 2, 22)
        w.set_column(3, 3, 78)
        w.set_column(4, 4, 22)
        col = 6
        for titulos, linhas, fmts, nomes in blocos:
            w.write_row(L_CAB, col, titulos, f.cabecalho(COR["cab_premissa"], centro=True))
            for i, linha in enumerate(linhas):
                for j, v in enumerate(linha):
                    self.escrever(w, L_DADOS + i, col + j, v,
                                  f(num_format=fmts[j], **caixa) if fmts[j] else f(**caixa))
            for nome, j in nomes.items():
                self.wb.define_name(nome, f"='{ABA_PREMISSAS}'!"
                                    f"{faixa(L_DADOS, col + j, L_DADOS + len(linhas) - 1, col + j)}")
            w.set_column(col, col + len(titulos) - 1, 16)
            col += len(titulos) + 1
        w.freeze_panes(L_DADOS, 0)

    # ---- aba Check ----
    def aba_check(self, ordem):
        w, f = self.ws[ABA_CHECK], self.f
        w.set_column(1, 1, 30)
        w.set_column(2, 2, 10)
        w.set_column(3, 3, 110)
        w.write_formula(0, 0, f"=COUNTIF(C3:C{3 + MAX_ABAS},FALSE)", f(bold=True, align="center"))
        w.conditional_format(0, 0, 0, 0, {"type": "cell", "criteria": ">", "value": 0,
                                          "format": f(bold=True, font_color=COR["falso"])})
        w.write(0, 1, "Check: uma linha por aba. A1 = nº de abas com algum check FALSE (0 = tudo certo).", f(italic=True))
        w.write_row(1, 1, ["Aba", "Check", "O que confere"], f.cabecalho(COR["cab_check"]))
        abas = [a for a in ordem if a in self.confere]
        for i, nome in enumerate(abas):
            w.write_url(2 + i, 1, f"internal:'{nome}'!A1", f.dado(underline=1), string=nome)
            w.write_formula(2 + i, 2, f"='{nome}'!A2=0", f.dado(italic=True, font_color=COR["check"], align="center"))
            w.write(2 + i, 3, self.confere[nome], f.dado())
        realcar_falso(w, f, 2, 2, 2 + len(abas), 2)
        w.freeze_panes(2, 0)

    # ---- capa ----
    def leia_me(self, titulo, pergunta, respostas, passos, ordem, avisos=()):
        """respostas: [(rótulo, "=fórmula", formato, nota)]; passos: [texto]; avisos: [texto]."""
        w, f = self.ws[ABA_LEIA], self.f
        self.topo(ABA_LEIA, titulo, pergunta)
        w.set_column(1, 1, 46)
        w.set_column(2, 2, 16)
        w.set_column(3, 3, 120)
        linha = 3
        w.write_row(linha, 1, ["Resposta (em fórmula)", "Valor", "Como ler"], f.cabecalho(COR["cab_formula"]))
        for rotulo, formula, fmt, nota in respostas:
            linha += 1
            w.write(linha, 1, rotulo, f.dado())
            w.write_formula(linha, 2, formula, f.dado(num_format=fmt, bold=True, align="center") if fmt
                            else f.dado(bold=True, align="center"))
            w.write(linha, 3, nota, f.dado(italic=True))
        linha += 2
        w.write_row(linha, 1, ["Como a conta é feita", "", ""], f.cabecalho(COR["cab_formula"]))
        for i, texto in enumerate(passos, 1):
            linha += 1
            w.write(linha, 1, f"Passo {i}", f.dado())
            w.write(linha, 2, "", f.dado())
            w.write(linha, 3, texto, f.dado())
        if avisos:
            linha += 2
            w.write_row(linha, 1, ["Cuidados ao usar", "", ""], f.cabecalho(COR["cab_check"]))
            for texto in avisos:
                linha += 1
                w.write(linha, 1, "Atenção", f.dado())
                w.write(linha, 2, "", f.dado())
                w.write(linha, 3, texto, f.dado())
        linha += 2
        w.write_row(linha, 1, ["Aba (clique para abrir)", "", "O que tem"], f.cabecalho(COR["cab_formula"]))
        for nome in ordem:
            if nome == ABA_LEIA:
                continue
            linha += 1
            w.write_url(linha, 1, f"internal:'{nome}'!A1", f.dado(underline=1), string=nome)
            w.write(linha, 2, "", f.dado())
            w.write(linha, 3, self.descricao.get(nome, ""), f.dado())
        linha += 2
        w.write_row(linha, 1, ["Legenda", "", ""], f.cabecalho(COR["cab_formula"]))
        for cor, nome, texto in [
                (COR["cab_input"], "Cabeçalho verde", "Coluna que vem pronta de uma base (input). Aba verde = aba de base."),
                (COR["cab_formula"], "Cabeçalho cinza escuro", "Coluna calculada por fórmula no Excel."),
                (COR["cab_premissa"], "Cabeçalho azul", "Premissa: valor que pode ser mudado (aba Premissas)."),
                (COR["cab_check"], "Cabeçalho dourado", "Check: TRUE = fechou; FALSE fica vermelho. A1 de toda aba = nº "
                                                         "de abas com problema; A2 = nº de checks FALSE da aba.")]:
            linha += 1
            w.write(linha, 1, nome, f.cabecalho(cor))
            w.write(linha, 2, "", f.dado())
            w.write(linha, 3, texto, f.dado())

    def fechar(self):
        self.wb.close()
        return self.caminho


@dataclass
class Col:
    campo: str
    titulo: str
    tipo: str = "input"            # input | formula | check
    fmt: Optional[str] = None
    largura: float = 13
    valores: Optional[list] = None
    formula: Optional[Callable] = None   # função (c, i) → "=..."; c(campo) = célula da mesma linha; i = nº da linha (0..)
    check: Optional[str] = "auto"        # fórmula do check da linha 3 ({R} = faixa da coluna); None = sem check
    negativo: bool = False               # a coluna pode ter número negativo


class Tabela:
    """Tabela padrão numa aba (cabeçalho na linha 4, dados da linha 5), começando na coluna col0 (B = 1)."""

    def __init__(self, livro, aba, n, colunas, col0=1):
        self.L, self.aba, self.n, self.colunas, self.col0 = livro, aba, n, colunas, col0
        self.pos = {c.campo: col0 + j for j, c in enumerate(colunas)}
        self.ultima = L_DADOS + max(n, 1) - 1

    def R(self, campo, aba=True):
        c = self.pos[campo]
        return faixa(L_DADOS, c, self.ultima, c, self.aba if aba else None)

    def cel(self, campo, i, aba=True):
        return ref(L_DADOS + i, self.pos[campo], self.aba if aba else None)

    def checks_ref(self):
        return faixa(L_CHECK, self.col0, L_CHECK, self.col0 + len(self.colunas) - 1)

    def escrever(self, filtro=True):
        w, f = self.L.ws[self.aba], self.L.f
        for j, c in enumerate(self.colunas):
            col = self.col0 + j
            texto = c.fmt is None and c.tipo != "check"
            cor = {"formula": COR["cab_formula"], "check": COR["cab_check"]}.get(c.tipo, COR["cab_input"])
            if c.titulo.startswith("="):   # cabeçalho de mês: data de verdade (âncora + EDATE)
                w.write_formula(L_CAB, col, c.titulo, f.cabecalho(cor, True, num_format=FMT_DATA))
            else:
                w.write(L_CAB, col, c.titulo, f.cabecalho(cor, centro=not texto))
            w.set_column(col, col, c.largura)
            modelo = c.check
            if modelo == "auto":
                if c.tipo == "check":
                    modelo = "=COUNTIF({R},FALSE)=0"
                elif c.fmt and c.fmt != FMT_DATA and not c.negativo:
                    modelo = SEM_ERRO_NEM_NEGATIVO
                else:
                    modelo = SEM_ERRO
            if modelo and self.n:
                w.write_formula(L_CHECK, col, modelo.replace("{R}", self.R(c.campo, aba=False)), f.check())
            if c.tipo == "check":
                fmt = f.dado(italic=True, font_color=COR["check"], align="center")
            elif c.fmt:
                fmt = f.dado(num_format=c.fmt, align="left") if c.fmt == FMT_DATA else f.dado(num_format=c.fmt)
            else:
                fmt = f.dado()
            for i in range(self.n):
                linha = L_DADOS + i
                if c.formula is not None:
                    w.write_formula(linha, col, c.formula(lambda campo, _l=linha: ref(_l, self.pos[campo], fixa=False), i), fmt)
                else:
                    self.L.escrever(w, linha, col, c.valores[i], fmt)
            if c.tipo == "check" and self.n:
                realcar_falso(w, f, L_DADOS, col, self.ultima, col)
        w.set_row(L_CAB, 30)
        realcar_falso(w, f, L_CHECK, self.col0, L_CHECK, self.col0 + len(self.colunas) - 1)
        if filtro and self.n:
            w.autofilter(L_CAB, self.col0, self.ultima, self.col0 + len(self.colunas) - 1)
        return self


def conferir_no_excel(caminho, celulas=()):
    """
    Abre o arquivo no Excel (precisa do Excel instalado), recalcula tudo, salva e devolve:
    A1 da aba Check, abas com A2 > 0, nº de células com erro por aba e o valor das células pedidas ("Aba!C5").
    """
    import json
    import subprocess
    import tempfile
    pedidos = ";".join(celulas)
    ps = f"""
$ErrorActionPreference = 'Stop'
$x = New-Object -ComObject Excel.Application
$x.Visible = $false; $x.DisplayAlerts = $false
try {{
  $wb = $x.Workbooks.Open('{Path(caminho).resolve()}')
  $x.CalculateFull()
  $r = [ordered]@{{}}
  $r['check_a1'] = $wb.Worksheets.Item('{ABA_CHECK}').Range('A1').Value2
  $falsos = @{{}}; $erros = @{{}}
  foreach ($s in $wb.Worksheets) {{
    $a2 = $s.Range('A2').Value2
    if ($a2 -ne $null -and $a2 -ne 0) {{ $falsos[$s.Name] = $a2 }}
    try {{ $e = $s.UsedRange.SpecialCells(-4123, 16); $erros[$s.Name] = $e.Count }} catch {{ }}
  }}
  $r['abas_com_falso'] = $falsos; $r['celulas_com_erro'] = $erros
  $v = [ordered]@{{}}
  foreach ($p in '{pedidos}'.Split(';')) {{
    if ($p) {{ $i = $p.LastIndexOf('!'); $v[$p] = $wb.Worksheets.Item($p.Substring(0,$i)).Range($p.Substring($i+1)).Value2 }}
  }}
  $r['valores'] = $v
  $wb.Save(); $wb.Close($true)
  $r | ConvertTo-Json -Depth 4
}} finally {{ $x.Quit() }}
"""
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8-sig") as arq:
        arq.write(ps)
    saida = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", arq.name],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    Path(arq.name).unlink(missing_ok=True)
    if saida.returncode != 0:
        raise RuntimeError(saida.stderr or saida.stdout)
    return json.loads(saida.stdout[saida.stdout.index("{"):])
