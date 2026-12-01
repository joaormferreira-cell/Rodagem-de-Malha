"""
Especificação das abas de tabela do Excel de saída (excel_padrao.Tabela): quais colunas são número da rodagem
(input, cabeçalho verde), quais são fórmula (cabeçalho cinza escuro) e o check de cada coluna na linha 3.
Regra: o que dá para calcular no Excel a partir de outras células vira fórmula; a célula só fica com número quando a
fórmula não reproduz a rodagem (exceção da regra), e a descrição da aba avisa.
"""
import pandas as pd

from .excel_padrao import ABA, COR, VALOR_PREMISSA, Coluna, Tabela


def _num(df, colunas):
    for c in colunas:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _menos(a, b):
    return lambda r: None if r[a] is None or r[b] is None else r[a] - r[b]


def _divide(n, d):
    return lambda r: r[n] / r[d] if r[n] is not None and r[d] else None


def num(titulo, campo, fmt="#,##0.00", largura=12, **kw):
    return Coluna(titulo, campo, "input", fmt=fmt, largura=largura, **kw)


def txt(titulo, campo, largura=14):
    return Coluna(titulo, campo, "texto", largura=largura)


def fx(titulo, campo, formula, py=None, fmt="#,##0.00", largura=12, **kw):
    return Coluna(titulo, campo, "formula", formula=formula, py=py, fmt=fmt, largura=largura, **kw)


# ---------------- Checagens ----------------
def tabela_checagens(chk):
    d = _num(chk.copy(), ["qtd"])
    sem_erro = not (d["nivel"] == VALOR_PREMISSA["nivel_erro"]).any()
    return Tabela(ABA["checagens"], d, [
        txt("Phase", "fase", 11), txt("Input", "input", 20), txt("Check", "checagem", 44),
        Coluna("Level", "nivel", "texto", largura=8, check="=COUNTIF({R},{P:nivel_erro})=0", check_valor=sem_erro),
        num("Qty", "qtd", fmt="#,##0", largura=8), txt("Examples", "exemplos", 60), txt("What to do", "o_que_fazer", 80),
    ], "Checks of the inputs and of the results made by the run. ERROR stops the run; WARNING is a point of attention.",
       "Source: Rodagem de Malha 2.0 (malha/checagens.py)", COR["aba_checagens"], congelar=3,
       o_que_confere="No check with ERROR")
