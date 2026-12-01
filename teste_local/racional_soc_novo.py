"""
Excel do racional do SOC novo: de onde vem o fator 1,4 / 1,3 / 1,2 da regra "SOC sem meta própria".

  - base: tempo real por SOC e mês (dados_reais/pronto/tempo_real/estacoes.csv, consulta historico_3);
  - aba Exemplo: a conta do começo ao fim com um SOC de verdade, em fórmula sobre a base (de onde vem o fator e como
    ele entra na meta);
  - aba Fator por idade: tempo do SOC novo ÷ média dos antigos no mesmo mês, por idade → fator arredondado, comparado
    com o fator da ferramenta (premissas.toml [soc_novo]);
  - aba Onde entra na meta: os SOCs sem meta própria na [T] 4.0 / 4.2 nos meses da rodada e quanto o fator pesa no BWT;
  - abas de conta e de base: SOC x mês, raw_tempo_real_soc e raw_metas_soc.

Uso: python teste_local/racional_soc_novo.py   (precisa de dados_reais/pronto e da pasta saida da última rodada)
Saída: saida/Racional - SOC novo.xlsx
"""
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from racional_base import (ABA_CHECK, ABA_PREMISSAS, COR, FMT_DATA, L_CAB, L_CHECK, L_DADOS, RAIZ,  # noqa: E402
                           Col, Livro, Tabela, conferir_no_excel, faixa, ref)

from malha.calculo.variacao import STEP_META, _nome_aba, _num, _onde   # noqa: E402
from malha.configuracao import premissas                               # noqa: E402

SAIDA = RAIZ / "saida" / "Racional - SOC novo.xlsx"
CHAVES_SOC = {"meta_4_0": "[T] 4.0", "meta_4_2": "[T] 4.2"}
H, H1, N0, PCT = "0.00", "0.0", "#,##0", "0.0%"

A_EXEMPLO, A_CURVA, A_APLIC = "Exemplo", "Fator por idade", "Onde entra na meta"
A_MODELO, A_RAW, A_METAS = "SOC x mês", "raw_tempo_real_soc", "raw_metas_soc"
ORDEM = [(A_EXEMPLO, None), (A_CURVA, None), (A_APLIC, None), (ABA_CHECK, COR["aba_check"]),
         (ABA_PREMISSAS, COR["aba_premissa"]), (A_MODELO, None), (A_RAW, COR["aba_input"]), (A_METAS, COR["aba_input"])]
MIN_PACOTES = 50000   # mínimo de pacotes no mês para o SOC novo entrar na conta do fator


# ---------------- dados ----------------
def ler_bases():
    real = pd.read_csv(RAIZ / "dados_reais" / "pronto" / "tempo_real" / "estacoes.csv", encoding="utf-8-sig")
    real = real[real["tipo"] == "SOC"].copy()
    real["mes"] = pd.to_datetime(real["mes"])
    real = real.sort_values(["estacao", "mes"]).reset_index(drop=True)

    metas = pd.read_parquet(RAIZ / "saida" / "metas_estacoes.parquet")
    metas["valor"] = pd.to_numeric(metas["valor"], errors="coerce")
    caminhos = pd.read_parquet(RAIZ / "saida" / "bwt_caminhos.parquet")
    return real, metas, caminhos


def socs_sem_meta(caminhos, metas):
    """SOC × aba × mês sem meta própria na [T] 4.0 / 4.2 (SPX + FBS, sem CB), com o tempo que a ferramenta usou."""
    c = caminhos
    base = ((_num(c["spx_flag"]) == 1) | (_num(c["fbs_flag"]) == 1)) & (_num(c["cb_flag"]) != 1)
    x = c[base]
    mes, ado = x["period_start"].astype(str).str[:10], _num(x["ADO"])
    total = ado.groupby(mes).sum()
    propria = set(zip(metas["chave"], metas["mes"], metas["code"]))
    linhas = []
    for step, chaves in STEP_META.items():
        if chaves[0] not in CHAVES_SOC:
            continue
        horas = _num(x[step])
        passa = horas > 0
        onde = _onde(x, step).str.replace(r"-X$", "", regex=True)
        d = pd.DataFrame({"mes": mes, "soc": onde, "ped": ado, "hp": horas * ado})[passa]
        for (m, soc), r in d.groupby(["mes", "soc"]).sum().iterrows():
            if soc.startswith("SOC-") and r.ped > 0 and not any((k, m, soc) in propria for k in chaves):
                linhas.append({"mes": m, "soc": soc, "aba": CHAVES_SOC[chaves[0]], "ped": r.ped, "hp": r.hp})
    t = pd.DataFrame(linhas).groupby(["mes", "soc", "aba"], as_index=False).sum()
    t["usado"] = t["hp"] / t["ped"]
    t["mes"] = pd.to_datetime(t["mes"])
    total.index = pd.to_datetime(total.index)
    return t.sort_values(["mes", "aba", "ped"], ascending=[True, True, False]).reset_index(drop=True), total


# ---------------- arquivo ----------------
def escolher_exemplos(real, codigo, sem_meta, mt):
    """Exemplo 2 = SOC sem meta própria com mais pedidos em que o fator pesou; exemplo 1 = o mesmo SOC e mês, se ele
    tem tempo real com volume no mês (senão SOC-SP10 em jul/26)."""
    media = mt.groupby(["mes", "aba"])["valor"].mean().rename("media").reset_index()
    x = sem_meta.merge(media, on=["mes", "aba"])
    com_fator = x[x["usado"] / x["media"] > 1.05]
    ex2 = (com_fator if len(com_fator) else x).sort_values(["mes", "ped"], ascending=False).iloc[0]
    tem_real = real[(codigo == ex2["soc"]) & (real["mes"] == ex2["mes"]) & (real["pacotes"] >= MIN_PACOTES)]
    ex1 = (ex2["soc"], ex2["mes"]) if len(tem_real) else ("SOC-SP10", pd.Timestamp("2026-07-01"))
    return ex1, (ex2["soc"], ex2["mes"], ex2["aba"])


def arquivo_livre(arquivo):
    """Se o Excel está aberto (o Windows não deixa gravar por cima), salva com a hora no nome."""
    if arquivo.exists():
        try:
            with open(arquivo, "a+b"):
                pass
        except PermissionError:
            novo = arquivo.with_name(f"{arquivo.stem} {datetime.now():%Hh%M}{arquivo.suffix}")
            print(f"{arquivo.name} está aberto no Excel: salvando como {novo.name}")
            return novo
    return arquivo


def gerar():
    real, metas, caminhos = ler_bases()
    sem_meta, total_mes = socs_sem_meta(caminhos, metas)
    meses_rodada = sorted(total_mes.index)
    fatores = premissas()["soc_novo"]["fatores_por_mes"]
    n = len(real)
    codigo = real["estacao"].str.replace(r"\[.*?\]$", "", regex=True).str.strip()

    mt = metas[metas["chave"].isin(CHAVES_SOC) & metas["mes"].isin([str(x)[:10] for x in meses_rodada])].copy()
    mt["aba"] = mt["chave"].map(CHAVES_SOC)
    mt["mes"] = pd.to_datetime(mt["mes"])
    mt = mt.sort_values(["mes", "aba", "code"]).reset_index(drop=True)
    (ex_soc, ex_mes), (ex2_soc, ex2_mes, ex2_aba) = escolher_exemplos(real, codigo, sem_meta, mt)

    L = Livro(arquivo_livre(SAIDA), ORDEM)
    nomes = [a for a, _ in ORDEM]

    # ----- tabelas (posições primeiro; as fórmulas usam as faixas umas das outras) -----
    raw = Tabela(L, A_RAW, n, [
        Col("estacao", "Estação", valores=real["estacao"].tolist(), largura=16),
        Col("mes", "Mês", fmt=FMT_DATA, valores=real["mes"].tolist(), largura=10),
        Col("pacotes", "Pacotes (estimativa)", fmt=N0, valores=real["pacotes"].tolist()),
        Col("embalados", "Pacotes embalados", fmt=N0, valores=real["pacotes_embalados"].tolist()),
        Col("amostra", "Pacotes na amostra (5%)", fmt=N0, valores=real["pacotes_na_amostra"].tolist()),
        Col("rec_emb", "Recebido → embalado (h)", fmt=H1, valores=real["recebido_embalado_h"].tolist()),
        Col("emb_saida", "Embalado → saída (h)", fmt=H1, valores=real["embalado_saida_h"].tolist()),
        Col("rec_saida", "Recebido → saída (h)", fmt=H1, valores=real["recebido_saida_h"].tolist()),
        Col("mediana", "Recebido → saída, mediana (h)", fmt=H1, valores=real["recebido_saida_mediana_h"].tolist()),
    ])

    def do_raw(campo):
        return lambda c, i: f"={raw.cel(campo, i).replace('$', '')}"

    m = Tabela(L, A_MODELO, n, [
        Col("estacao", "Estação", "formula", formula=do_raw("estacao"), largura=16),
        Col("mes", "Mês", "formula", FMT_DATA, 10, formula=do_raw("mes")),
        Col("pac", "Pacotes", "formula", N0, formula=do_raw("pacotes")),
        Col("tempo", "Tempo real: recebido → saída (h)", "formula", H1, 14, formula=do_raw("rec_saida")),
        Col("cod", "Código do SOC", "formula", largura=14,
            formula=lambda c, i: f'=TRIM(IFERROR(LEFT({c("estacao")},FIND(P_ABRE_COLCHETE,{c("estacao")})-1),{c("estacao")}))'),
        Col("entra", "É SOC com volume?", "formula", largura=11, check=None,
            formula=lambda c, i: f'=AND(LEFT({c("cod")},LEN(P_PREFIXO_SOC))=P_PREFIXO_SOC,{c("pac")}>0)'),
        Col("prim", "1º mês do SOC com volume", "formula", FMT_DATA, 12,
            formula=lambda c, i: f'=IF({c("entra")},MINIFS({m.R("mes", False)},{m.R("cod", False)},{c("cod")},'
                                 f'{m.R("entra", False)},TRUE),"")'),
        Col("tipo", "Novo ou antigo?", "formula", largura=10,
            formula=lambda c, i: f'=IF({c("entra")},IF({c("prim")}=P_INICIO_BASE,P_ANTIGO,P_NOVO),"")'),
        Col("idade", "Idade do SOC (mês de vida)", "formula", "0", 11,
            formula=lambda c, i: f'=IF({c("tipo")}=P_NOVO,DATEDIF({c("prim")},{c("mes")},"m")+1,"")'),
        Col("pxt", "Pacotes × tempo", "formula", N0, 14,
            formula=lambda c, i: f'=IF({c("entra")},{c("pac")}*{c("tempo")},0)'),
        Col("media_ant", "Média dos SOCs antigos no mês (h)", "formula", H, 14,
            formula=lambda c, i: f'=IF({c("entra")},SUMIFS({m.R("pxt", False)},{m.R("mes", False)},{c("mes")},'
                                 f'{m.R("tipo", False)},P_ANTIGO)/SUMIFS({m.R("pac", False)},{m.R("mes", False)},'
                                 f'{c("mes")},{m.R("tipo", False)},P_ANTIGO),"")'),
        Col("razao", "Razão: tempo do SOC novo ÷ antigos", "formula", H, 14,
            formula=lambda c, i: f'=IF({c("tipo")}=P_NOVO,{c("tempo")}/{c("media_ant")},"")'),
        Col("curva", "Entra na conta do fator?", "formula", largura=10, check=None,
            formula=lambda c, i: f'=AND({c("tipo")}=P_NOVO,{c("pac")}>=P_MIN_PACOTES)'),
        Col("grupo", "Grupo de idade", "formula", largura=14,
            formula=lambda c, i: f'=IF({c("curva")},INDEX(GRUPO_NOME,MATCH({c("idade")},GRUPO_DE,1)),"")'),
        Col("rxp", "Razão × pacotes (na conta)", "formula", N0, 14,
            formula=lambda c, i: f'=IF({c("curva")},{c("razao")}*{c("pac")},0)'),
        Col("pcurva", "Pacotes (na conta)", "formula", N0, 13,
            formula=lambda c, i: f'=IF({c("curva")},{c("pac")},0)'),
    ])
    M = lambda campo: m.R(campo)   # noqa: E731  faixa do modelo com o nome da aba

    grupos = [("meses 1 a 4", 1, 4), ("meses 5 e 6", 5, 6), ("mês 7", 7, 7), ("mês 8 em diante", 8, 99)]
    p_grupo = lambda j, i: ref(L_DADOS + i, 6 + j, ABA_PREMISSAS)   # noqa: E731  bloco de grupos na aba Premissas
    curva = Tabela(L, A_CURVA, len(grupos), [
        Col("grupo", "Idade do SOC", "formula", largura=16, formula=lambda c, i: f"={p_grupo(0, i)}"),
        Col("de", "Do mês", "formula", "0", 8, formula=lambda c, i: f"={p_grupo(1, i)}"),
        Col("ate", "Até o mês", "formula", "0", 8, formula=lambda c, i: f"={p_grupo(2, i)}"),
        Col("socs", "SOCs novos na conta", "formula", "0", 10,
            formula=lambda c, i: f'=SUMPRODUCT(({M("grupo")}={c("grupo")})/COUNTIFS({M("cod")},{M("cod")},'
                                 f'{M("grupo")},{M("grupo")}))'),
        Col("obs", "Linhas na conta (SOC × mês)", "formula", "0", 12,
            formula=lambda c, i: f'=COUNTIFS({M("grupo")},{c("grupo")})'),
        Col("pac", "Pacotes", "formula", N0, 14, formula=lambda c, i: f'=SUMIFS({M("pcurva")},{M("grupo")},{c("grupo")})'),
        Col("razao", "Tempo do SOC novo ÷ antigos (média ponderada por pacotes)", "formula", "0.000", 16,
            formula=lambda c, i: f'=SUMIFS({M("rxp")},{M("grupo")},{c("grupo")})/{c("pac")}'),
        Col("sugerido", "Fator que sai da conta (arredondado)", "formula", H1, 13,
            formula=lambda c, i: f'=MROUND({c("razao")},P_ARRED)'),
        Col("ferr", "Fator usado na ferramenta", "formula", H1, 12, formula=lambda c, i: f"={p_grupo(3, i)}"),
        Col("igual", "Conta = ferramenta?", "check", largura=11,
            formula=lambda c, i: f'=ABS({c("sugerido")}-{c("ferr")})<=P_TOL'),
    ])

    rm = Tabela(L, A_METAS, len(mt), [
        Col("mes", "Mês", fmt=FMT_DATA, valores=mt["mes"].tolist(), largura=10),
        Col("aba", "Aba da meta", valores=mt["aba"].tolist(), largura=10),
        Col("cod", "Estação", valores=mt["code"].tolist(), largura=14),
        Col("valor", "Meta (h)", fmt=H, valores=mt["valor"].tolist(), largura=10),
    ])

    ap = Tabela(L, A_APLIC, len(sem_meta), [
        Col("mes", "Mês", fmt=FMT_DATA, valores=sem_meta["mes"].tolist(), largura=10),
        Col("soc", "SOC sem meta própria", valores=sem_meta["soc"].tolist(), largura=13),
        Col("aba", "Aba da meta", valores=sem_meta["aba"].tolist(), largura=10),
        Col("ped", "Pedidos/dia que passam", fmt=N0, valores=sem_meta["ped"].tolist(), largura=13),
        Col("media", "Média da aba no mês (h)", "formula", H, 12,
            formula=lambda c, i: f'=AVERAGEIFS({rm.R("valor")},{rm.R("aba")},{c("aba")},{rm.R("mes")},{c("mes")})'),
        Col("prim", "1º mês com volume real", "formula", FMT_DATA, 12,
            formula=lambda c, i: f'=IF(COUNTIFS({M("cod")},{c("soc")},{M("entra")},TRUE)=0,"",'
                                 f'MINIFS({M("mes")},{M("cod")},{c("soc")},{M("entra")},TRUE))'),
        Col("tipo", "Novo ou antigo?", "formula", largura=10,
            formula=lambda c, i: f'=IF({c("prim")}="",P_NOVO,IF({c("prim")}=P_INICIO_BASE,P_ANTIGO,P_NOVO))'),
        Col("idade", "Idade no mês (mês de vida)", "formula", "0", 11,
            formula=lambda c, i: f'=IF({c("tipo")}=P_ANTIGO,"",IF(OR({c("prim")}="",{c("prim")}>{c("mes")}),1,'
                                 f'DATEDIF({c("prim")},{c("mes")},"m")+1))'),
        Col("fator", "Fator", "formula", H1, 8,
            formula=lambda c, i: f'=IF({c("tipo")}=P_ANTIGO,P_FATOR_DEPOIS,IF({c("idade")}<=ROWS(FATORES),'
                                 f'INDEX(FATORES,{c("idade")}),P_FATOR_DEPOIS))'),
        Col("aplicada", "Tempo usado: média × fator (h)", "formula", H, 13,
            formula=lambda c, i: f'={c("media")}*{c("fator")}'),
        Col("ferr", "Tempo usado pela ferramenta (h)", fmt=H, valores=sem_meta["usado"].tolist(), largura=13),
        Col("igual", "Conta = ferramenta?", "check", largura=11,
            formula=lambda c, i: f'=ABS({c("aplicada")}-{c("ferr")})<=P_TOL_H'),
        Col("efeito", "Quanto o fator sobe o BWT do mês (h)", "formula", "0.000", 13,
            formula=lambda c, i: f'={c("ped")}*({c("aplicada")}-{c("media")})/XLOOKUP({c("mes")},{tot.R("mes")},{tot.R("ped")})'),
    ])
    tot = Tabela(L, A_APLIC, len(meses_rodada), [
        Col("mes", "Mês", fmt=FMT_DATA, valores=list(meses_rodada), largura=10),
        Col("ped", "Pedidos/dia do mês (SPX + FBS, sem CB)", fmt=N0, valores=[total_mes[x] for x in meses_rodada], largura=14),
        Col("linhas", "SOC × aba sem meta", "formula", "0", 10,
            formula=lambda c, i: f'=COUNTIFS({ap.R("mes", False)},{c("mes")})'),
        Col("efeito", "Quanto o fator sobe o BWT do mês (h)", "formula", "0.000", 12,
            formula=lambda c, i: f'=SUMIFS({ap.R("efeito", False)},{ap.R("mes", False)},{c("mes")})'),
    ], col0=1 + 13 + 1)

    # ----- Premissas -----
    L.premissas([
        ("P_EX_SOC", "Exemplo, parte 1: SOC", ex_soc, None, "Aba Exemplo (pode trocar por outro SOC novo)"),
        ("P_EX_MES", "Exemplo, parte 1: mês", ex_mes, FMT_DATA,
         "Aba Exemplo (pode trocar por outro mês em que o SOC teve volume)"),
        ("P_EX2_SOC", "Exemplo, parte 2: SOC sem meta própria", ex2_soc, None,
         "Aba Exemplo (pode trocar por outra linha da aba Onde entra na meta)"),
        ("P_EX2_MES", "Exemplo, parte 2: mês", ex2_mes, FMT_DATA, "Aba Exemplo"),
        ("P_EX2_ABA", "Exemplo, parte 2: aba da meta", ex2_aba, None, "Aba Exemplo ([T] 4.0 ou [T] 4.2)"),
        ("P_PREFIXO_SOC", "Começo do código de um SOC", "SOC-", None,
         "Aba SOC x mês: só estação com esse começo entra na conta (a base também traz FBS com tipo SOC)"),
        ("P_ABRE_COLCHETE", "Sinal que abre o sufixo do nome da estação", "[", None,
         "Aba SOC x mês: tira o sufixo do nome (ex.: 'SOC-SP8[DC]' vira 'SOC-SP8'), como a ferramenta faz"),
        ("P_INICIO_BASE", "1º mês da base do real (calculado)", f'=MINIFS({M("mes")},{M("entra")},TRUE)', FMT_DATA,
         "SOC que já tinha volume neste mês = antigo (não dá para saber a idade)"),
        ("P_ANTIGO", "Nome do SOC que já existia no 1º mês da base", "antigo", None, "Coluna 'Novo ou antigo?'"),
        ("P_NOVO", "Nome do SOC que abriu depois do 1º mês da base", "novo", None, "Coluna 'Novo ou antigo?'"),
        ("P_MIN_PACOTES", "Mínimo de pacotes no mês para o SOC novo entrar na conta do fator", MIN_PACOTES, N0,
         "Tira mês de teste com volume muito baixo. A ferramenta NÃO usa esse mínimo para dizer se o SOC é novo; "
         "ele só vale para medir o fator"),
        ("P_ARRED", "Arredondamento do fator", 0.1, "0.0", "Aba Fator por idade: fator = razão arredondada para este múltiplo"),
        ("P_FATOR_DEPOIS", "Fator depois do último mês da lista (e de SOC antigo)", 1.0, "0.0",
         "SOC antigo ou com mais meses de vida que a lista: usa só a média da aba"),
        ("P_TOL", "Tolerância para comparar fatores", 0.001, "0.000", "Check 'Conta = ferramenta?' do fator"),
        ("P_TOL_H", "Tolerância para comparar horas", 0.005, "0.000", "Check 'Conta = ferramenta?' da meta"),
        ("P_CASAS", "Casas decimais na coluna 'A conta com os números'", 2, "0", "Aba Exemplo"),
        ("P_DIV", "Sinal de dividir", " ÷ ", None, "Aba Exemplo, coluna 'A conta com os números'"),
        ("P_VEZES", "Sinal de multiplicar", " × ", None, "Aba Exemplo, coluna 'A conta com os números'"),
        ("P_IGUAL", "Sinal de igual", " = ", None, "Aba Exemplo, coluna 'A conta com os números'"),
    ], "Fonte: malha/config/premissas.toml, bloco [soc_novo] (fatores), e regra de malha/calculo/bwt.py",
        blocos=[
            (["Grupo de idade", "Do mês", "Até o mês", "Fator na ferramenta"],
             [[g, de, ate, f"=IF({ref(L_DADOS + i, 7, fixa=False)}<=ROWS(FATORES),INDEX(FATORES,"
                           f"{ref(L_DADOS + i, 7, fixa=False)}),P_FATOR_DEPOIS)"] for i, (g, de, ate) in enumerate(grupos)],
             [None, "0", "0", "0.0"], {"GRUPO_NOME": 0, "GRUPO_DE": 1, "GRUPO_ATE": 2, "GRUPO_FATOR": 3}),
            (["Mês de vida do SOC", "Fator da ferramenta"], [[k + 1, v] for k, v in enumerate(fatores)],
             ["0", "0.0"], {"MES_VIDA": 0, "FATORES": 1}),
        ])

    # ----- escrita das abas -----
    def topo(tab, descricao, fonte, confere, extras=()):
        refs = [tab.checks_ref()] + [t.checks_ref() for t in extras]
        L.topo(tab.aba, descricao, fonte, refs, confere)
        tab.escrever()
        for t in extras:
            t.escrever(filtro=False)
        L.ws[tab.aba].freeze_panes(L_DADOS, 2)

    topo(curva, "De onde vem o fator do SOC novo: tempo real do SOC novo ÷ média dos SOCs antigos no mesmo mês, juntando "
                "os SOCs novos por idade. A razão arredondada é o fator.",
         f"Fonte: aba '{A_MODELO}' (uma linha por SOC e mês) e aba Premissas (fator usado na ferramenta)",
         "O fator que sai da conta é igual ao da ferramenta; sem erro nem negativo")
    topo(ap, "Onde o fator entrou na meta: SOCs sem meta própria na [T] 4.0 / 4.2 nos meses da rodada. Tempo usado = "
             "média da aba no mês × fator pela idade do SOC. À direita, quanto isso sobe o BWT de cada mês.",
         f"Fonte: saída da última rodada (BWT por caminho), aba '{A_METAS}' e aba '{A_MODELO}'",
         "O tempo calculado aqui (média × fator) é igual ao que a ferramenta usou em cada SOC", extras=[tot])
    topo(m, "A conta, linha a linha: uma linha por SOC e mês. Lê a base, diz se o SOC é novo ou antigo, a idade no mês, "
            "a média dos antigos no mesmo mês e a razão entre os dois.",
         f"Fonte: aba '{A_RAW}' (as 4 primeiras colunas só copiam a base)",
         "Sem erro nem negativo; todo SOC novo tem idade e razão")
    L.check(A_MODELO, L_CHECK, m.pos["entra"], f'=COUNTIFS({m.R("tipo", False)},P_NOVO,{m.R("razao", False)},"")=0')
    topo(raw, "Base: tempo real dentro de cada SOC, por mês (do recebimento até sair). Amostra de 5% dos pacotes.",
         "Source: consultas/historico_3_tempo_real_por_estacao.sql (Data Studio) → dados_reais/tempo_real_estacoes.csv. "
         "Atualizar: rodar a consulta de novo a cada rodada. Owner: BWT / Rodagem de Malha",
         "Sem erro nem negativo; nenhuma linha repetida (estação × mês)")
    L.check(A_RAW, L_CHECK, 1, f'=SUMPRODUCT(--(COUNTIFS({raw.R("estacao", False)},{raw.R("estacao", False)},'
                               f'{raw.R("mes", False)},{raw.R("mes", False)})>1))=0')
    topo(rm, "Base: metas de SOC ([T] 4.0 recebido → embalado e [T] 4.2 embalado → saída) nos meses da rodada. "
             "Só estação com meta preenchida (zero vale como vazio).",
         "Source: planilha Inputs Rodagem, abas [T] 4.0 e [T] 4.2, como a ferramenta leu na última rodada "
         "(saida/metas_estacoes.parquet). Atualizar: a cada rodada. Owner: donos das abas [T] 4.0 / 4.2",
         "Sem erro nem negativo")

    # ----- Exemplo -----
    w, f = L.ws[A_EXEMPLO], L.f
    regra = Tabela(L, A_EXEMPLO, len(grupos), [   # a regra pronta, ao lado do exemplo
        Col("grupo", "Idade do SOC", "formula", largura=18, formula=lambda c, i: f"={curva.cel('grupo', i)}"),
        Col("fator", "Fator", "formula", H1, 9, formula=lambda c, i: f"={curva.cel('sugerido', i)}"),
        Col("socs", "SOCs novos na conta", "formula", "0", 11, formula=lambda c, i: f"={curva.cel('socs', i)}"),
    ], col0=6)
    L.topo(A_EXEMPLO, "A regra em um exemplo. SOC novo roda mais devagar que SOC antigo; então SOC SEM meta própria recebe "
                      "a média da aba × um fator pela idade dele. Parte 1 = de onde vem o fator. Parte 2 = como ele "
                      "entra na meta. Troque o SOC e o mês na aba Premissas.",
           f"Fonte: tudo em fórmula sobre as abas '{A_MODELO}', '{A_CURVA}', '{A_APLIC}' e '{A_METAS}'",
           [faixa(L_CHECK, 2, L_CHECK, 2), regra.checks_ref()],
           "Parte 1: SOC novo com volume no mês. Parte 2: SOC sem meta própria e conta igual à da ferramenta")
    w.write_row(L_CAB, 1, ["Passo", "Valor", "A conta com os números", "Como sai o número"], f.cabecalho(COR["cab_formula"]))
    c1 = f'{M("cod")},P_EX_SOC,{M("mes")},P_EX_MES'
    c2 = f'{ap.R("soc")},P_EX2_SOC,{ap.R("mes")},P_EX2_MES,{ap.R("aba")},P_EX2_ABA'
    n_ = lambda x: f"FIXED({x},P_CASAS)"   # noqa: E731
    passos = [   # (chave, passo, fórmula, formato, a conta com os números, como sai o número); {chave} = célula do passo
        (None, "PARTE 1 · De onde vem o fator (um SOC novo, no tempo real)", None, None, None, None),
        ("soc", "SOC do exemplo", "=P_EX_SOC", None, None, "Vem da aba Premissas."),
        ("mes", "Mês do exemplo", "=P_EX_MES", FMT_DATA, None, "Vem da aba Premissas."),
        ("prim", "1. 1º mês do SOC com volume real", f'=MINIFS({M("mes")},{M("cod")},P_EX_SOC,{M("entra")},TRUE)', FMT_DATA,
         None, "O mês mais antigo em que o SOC aparece na base do real com pacotes."),
        ("tipo", "2. Novo ou antigo?", "=IF({prim}=P_INICIO_BASE,P_ANTIGO,P_NOVO)", None, None,
         "Antigo = já tinha volume no 1º mês da base. Novo = abriu depois."),
        ("idade", "3. Idade do SOC no mês (mês de vida)", '=DATEDIF({prim},{mes},"m")+1', "0", None,
         "Meses entre o 1º mês do SOC e o mês do exemplo, + 1 (o mês de abertura é o mês 1)."),
        ("tempo", "4. Tempo real do SOC no mês (h)", f"=SUMIFS({M('tempo')},{c1})", H, None,
         "Do recebimento até sair do SOC, média do mês (aba SOC x mês)."),
        ("ant", "5. Tempo médio dos SOCs antigos no mesmo mês (h)", f"=SUMIFS({M('media_ant')},{c1})", H, None,
         "Média dos SOCs antigos, ponderada pelos pacotes. No mesmo mês, para tirar a sazonalidade."),
        ("razao", "6. Razão = passo 4 ÷ passo 5", "={tempo}/{ant}", H,
         f"={n_('{tempo}')}&P_DIV&{n_('{ant}')}&P_IGUAL&{n_('{razao}')}",
         "Quantas vezes esse SOC novo foi mais lento que os antigos naquele mês."),
        ("grupo", "7. Grupo de idade", "=INDEX(GRUPO_NOME,MATCH({idade},GRUPO_DE,1))", None, None,
         "A idade do passo 3 cai em um dos grupos da tabela à direita."),
        ("rgrupo", "8. Razão média de todos os SOCs novos desse grupo",
         f'=XLOOKUP({{grupo}},{curva.R("grupo")},{curva.R("razao")})', H, None,
         "A mesma conta do passo 6 para todos os SOCs novos dessa idade, média ponderada pelos pacotes (aba Fator por idade)."),
        ("fator", "9. Fator do grupo = passo 8 arredondado",
         f'=XLOOKUP({{grupo}},{curva.R("grupo")},{curva.R("sugerido")})', H1, None,
         "É o número que a ferramenta multiplica pela média da aba quando um SOC dessa idade não tem meta própria."),
        (None, "PARTE 2 · Como o fator entra na meta (um SOC sem meta própria)", None, None, None, None),
        ("soc2", "SOC do exemplo", "=P_EX2_SOC", None, None, "Vem da aba Premissas."),
        ("mes2", "Mês do exemplo", "=P_EX2_MES", FMT_DATA, None, "Vem da aba Premissas."),
        ("aba2", "Aba da meta", "=P_EX2_ABA", None, None,
         "[T] 4.0 = recebido → embalado; [T] 4.2 = embalado → saída. Vem da aba Premissas."),
        ("tem", "10. Metas próprias do SOC nessa aba, nesse mês",
         f'=COUNTIFS({rm.R("cod")},P_EX2_SOC,{rm.R("aba")},P_EX2_ABA,{rm.R("mes")},P_EX2_MES)', "0", None,
         "Zero = sem meta própria: entra na regra. SOC com meta própria usa a própria meta, novo ou antigo."),
        ("media", "11. Média da aba no mês (h)",
         f'=AVERAGEIFS({rm.R("valor")},{rm.R("aba")},P_EX2_ABA,{rm.R("mes")},P_EX2_MES)', H, None,
         "Média simples das metas dos SOCs que têm meta nessa aba no mês (aba raw_metas_soc)."),
        ("idade2", "12. Idade do SOC no mês (mês de vida)", f"=SUMIFS({ap.R('idade')},{c2})", "0", None,
         "Mesma conta do passo 3. SOC que não aparece na base do real conta como mês 1."),
        ("fator2", "13. Fator pela idade", f"=SUMIFS({ap.R('fator')},{c2})", H1, None,
         "O fator do grupo de idade (tabela à direita). SOC antigo ou com 8 meses ou mais: 1,0."),
        ("usado", "14. Tempo usado na meta = passo 11 × passo 13 (h)", "={media}*{fator2}", H,
         f"={n_('{media}')}&P_VEZES&{n_('{fator2}')}&P_IGUAL&{n_('{usado}')}",
         "É a meta que esse SOC recebe na rodada."),
        ("ferr", "15. Tempo que a ferramenta usou (h)", f"=SUMIFS({ap.R('ferr')},{c2})", H, None,
         "Saída da última rodada. Tem que ser igual ao passo 14."),
        ("ped", "16. Pedidos/dia que passam por esse SOC", f"=SUMIFS({ap.R('ped')},{c2})", N0, None,
         "Da última rodada (SPX + FBS, sem CB)."),
        ("efeito", "17. Quanto o fator desse SOC sobe o BWT do mês (h)", f"=SUMIFS({ap.R('efeito')},{c2})", "0.000", None,
         "Pedidos do SOC × (passo 14 − passo 11) ÷ pedidos do mês inteiro."),
        ("efeito_mes", "18. Todos os SOCs sem meta: quanto o fator sobe o BWT do mês (h)",
         f'=XLOOKUP(P_EX2_MES,{tot.R("mes")},{tot.R("efeito")})', "0.000", None,
         "Soma do passo 17 para todos os SOCs sem meta própria no mês (aba Onde entra na meta)."),
    ]
    cel = {k: ref(L_DADOS + i, 2, fixa=False) for i, (k, *_) in enumerate(passos) if k}
    for i, (chave, rotulo, formula, fmt, conta, texto) in enumerate(passos):
        linha = L_DADOS + i
        if chave is None:
            w.write_row(linha, 1, [rotulo, "", "", ""], f.cabecalho(COR["cab_formula"]))
            continue
        w.write(linha, 1, rotulo, f.dado(bold=chave in ("fator", "usado")))
        w.write_formula(linha, 2, formula.format(**cel), f.dado(num_format=fmt, align="center", bold=True) if fmt
                        else f.dado(align="center", bold=True))
        if conta:
            w.write_formula(linha, 3, conta.format(**cel), f.dado(align="center"))
        else:
            w.write(linha, 3, "", f.dado())
        w.write(linha, 4, texto, f.dado())
    L.check(A_EXEMPLO, L_CHECK, 2,
            f'=AND({cel["tipo"]}=P_NOVO,COUNTIFS({c1},{M("entra")},TRUE)=1,{cel["tem"]}=0,COUNTIFS({c2})=1,'
            f'ABS({cel["usado"]}-{cel["ferr"]})<=P_TOL_H)')
    regra.escrever(filtro=False)
    w.set_column(1, 1, 58)
    w.set_column(2, 2, 14)
    w.set_column(3, 3, 30)
    w.set_column(4, 4, 100)
    w.freeze_panes(L_DADOS, 0)

    L.aba_check(nomes)
    return L.fechar(), cel


if __name__ == "__main__":
    caminho, cel = gerar()
    print("Gerado:", caminho)
    print(conferir_no_excel(caminho, [f"{A_EXEMPLO}!{c}" for c in cel.values()]
                            + [f"{A_EXEMPLO}!D13", f"{A_EXEMPLO}!D26"] + [f"{A_CURVA}!{c}{5 + i}" for i in range(4) for c in "EHI"]))
