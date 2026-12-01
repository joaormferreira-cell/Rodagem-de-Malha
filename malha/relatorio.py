"""
Excel único da rodagem, para quem vai usar o resultado (não precisa abrir código).
Arquitetura (excel_padrao.SECOES), na ordem "resposta primeiro":
  Start here: README (capa com resultado, índice e legenda) · Checks · Run Checks · Assumptions
  Output: By Step BR · By Step SPM (with Channel selector) · Legacy Steps BR · Legacy Steps SPM · Run vs BWT Targets
  Model: Station Times · Target Factors · New SOC Curve          (só no modo real × BWT Targets)
  Inputs: New SOC Curve - Data · raw_by_step · raw_legacy_steps   (+ CSV por caminho ao lado)
Padrão visual e de checks das planilhas de BWT do time: excel_padrao.py. Nomes das abas: excel_padrao.ABA.
"""
import pandas as pd

from .calculo.bwt import COLUNAS_SAIDA as COLUNAS_BWT
from .excel_by_step import AbaByStep, escrever_aba, preparar_abas
from .excel_capa import escrever_capa, escrever_divisoria
from .excel_padrao import (ABA, ABA_PREMISSAS, COR_ABA_FIXA, COR_SECAO, SECOES, Formatos, escrever_check,
                           escrever_premissas)
from .excel_targets import abas_targets
from .excel_tabelas import tabela_checagens

FIXAS = {"leia_me", "check", "premissas"}   # abas que não vêm de tabela (sempre existem)


def gerar_excel(resultados, arquivo):
    """Excel no padrão das planilhas de BWT do time; o detalhe por caminho vai num CSV ao lado."""
    caminhos = resultados["bwt_caminhos"]
    caminhos[COLUNAS_BWT].to_csv(arquivo.with_name("BWT por caminho - todos os meses.csv"), index=False,
                                 encoding="utf-8-sig", sep=";", decimal=",")
    by_step, (raw_meta, raw_antiga) = preparar_abas(resultados)
    chave_de = {nome: chave for chave, nome in ABA.items()}
    checagens = resultados.get("checagens", pd.DataFrame(columns=["fase", "input", "checagem", "nivel", "qtd",
                                                                  "exemplos", "o_que_fazer"]))
    abas = {"checagens": tabela_checagens(checagens), "raw_meta": raw_meta, "raw_antiga": raw_antiga,
            **{chave_de[a.nome]: a for a in by_step}}
    abas.update(abas_targets(resultados))   # modo real × BWT Targets (vazio no modo metas das áreas)

    ordem = [(divisoria, descricao, [k for k in chaves if k in abas or k in FIXAS]) for divisoria, descricao, chaves, _
             in SECOES]
    linhas_check = []
    for _, _, chaves in ordem:
        for k in chaves:
            if k == "premissas":
                linhas_check.append((ABA_PREMISSAS, True, "All assumptions filled in"))
            elif k not in FIXAS:
                linhas_check.append((abas[k].nome, abas[k].n_falso == 0, abas[k].o_que_confere))
    mestre = sum(not ok for _, ok, _ in linhas_check)
    presentes = {k for _, _, chaves in ordem for k in chaves}

    with pd.ExcelWriter(arquivo, engine="xlsxwriter") as xl:
        livro = xl.book
        f = Formatos(livro)
        for divisoria, descricao, chaves in ordem:
            if divisoria and chaves:
                escrever_divisoria(livro, f, mestre, divisoria, descricao, chaves)
            for k in chaves:
                if k == "leia_me":
                    escrever_capa(livro, f, mestre, presentes, raw_antiga)
                elif k == "check":
                    escrever_check(livro, f, linhas_check, mestre)
                elif k == "premissas":
                    escrever_premissas(livro, f, mestre)
                elif isinstance(abas[k], AbaByStep):
                    escrever_aba(livro, abas[k], by_step, f, mestre)
                else:
                    abas[k].escrever(livro, f, mestre)
        for _, _, chaves, tipo in SECOES:   # cor da aba pelo tipo da seção (output roxo, modelo sem cor, input verde)
            for k in chaves:
                ws = livro.get_worksheet_by_name(ABA[k])
                cor = COR_ABA_FIXA[k] if k in COR_ABA_FIXA else COR_SECAO[tipo]
                if ws is not None and cor:
                    ws.set_tab_color(cor)
    return arquivo
