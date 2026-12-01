"""Arquivo '<principal> - Paths.xlsx': padrão "Do it right" (topo, check em toda coluna, aba Checks) e números iguais
à base da rodagem."""
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

import openpyxl

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from malha.excel_caminhos import ABA, COLUNAS, gerar_excel_caminhos  # noqa: E402
from malha.pipeline import calcular, ler_inputs  # noqa: E402


def _gerar(tmp_path):
    with redirect_stdout(io.StringIO()):
        resultados = calcular(ler_inputs(RAIZ / "teste_local" / "dados_exemplo"))
    arquivo = gerar_excel_caminhos(resultados, tmp_path / "Rodagem de Malha teste.xlsx")
    return arquivo, openpyxl.load_workbook(arquivo), openpyxl.load_workbook(arquivo, data_only=True)


def test_arquivo_paths_no_padrao(tmp_path):
    arquivo, wf, wv = _gerar(tmp_path)
    assert arquivo.name == "Rodagem de Malha teste - Paths.xlsx"
    assert wf.sheetnames == [ABA[k] for k in ["leia_me", "check", "premissas", "mes", "caminhos", "blocos", "raw"]]
    no_check = [wf[ABA["check"]].cell(row=r, column=2).value for r in range(3, 3 + len(wf.sheetnames))]
    for nome in wf.sheetnames[2:]:
        ws = wf[nome]
        assert nome in no_check, nome                                              # toda aba tem linha na Checks
        assert ws["A1"].value.startswith(f"=COUNTIF('{ABA['check']}'!"), nome      # indicador geral
        assert ws["A2"].value.startswith("=COUNTIF("), nome                         # FALSE desta aba
        cab = [c for c in range(2, ws.max_column + 1) if ws.cell(row=4, column=c).value]
        assert all(str(ws.cell(row=3, column=c).value).startswith("=") for c in cab), nome   # check em toda coluna
    caminhos = wf[ABA["caminhos"]]
    assert [caminhos.cell(row=4, column=2 + j).value for j in range(len(COLUNAS))] == [c[0] for c in COLUNAS]
    assert caminhos["H5"].value.startswith("=SUM(I5:")                              # BWT = soma dos blocos


def test_paths_bate_com_a_base_da_rodagem(tmp_path):
    _, wf, wv = _gerar(tmp_path)
    mes = wv[ABA["mes"]]
    linhas = [r for r in range(5, mes.max_row + 1) if mes.cell(row=r, column=2).value is not None]
    assert linhas
    for r in linhas:
        assert mes.cell(row=r, column=11).value is True                            # Same as run?
        assert abs(mes.cell(row=r, column=5).value - mes.cell(row=r, column=10).value) < 1e-6
    # checks que não dependem do cadastro de estações: todos TRUE
    caminhos = wv[ABA["caminhos"]]
    titulos = {caminhos.cell(row=4, column=c).value: c for c in range(2, caminhos.max_column + 1)}
    for titulo, col in titulos.items():
        if titulo not in ("Destination state", "Destination region"):
            assert caminhos.cell(row=3, column=col).value is True, titulo
    for nome in (ABA["mes"], ABA["blocos"], ABA["raw"]):
        ws = wv[nome]
        assert all(ws.cell(row=3, column=c).value is not False for c in range(2, ws.max_column + 1)), nome
