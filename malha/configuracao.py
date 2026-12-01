"""Lê as premissas e o mapa de fontes (arquivos .toml em malha/config/)."""
import tomllib
from contextlib import contextmanager
from functools import cache
from pathlib import Path

import pandas as pd

PASTA_CONFIG = Path(__file__).resolve().parent / "config"


@cache
def premissas():
    with open(PASTA_CONFIG / "premissas.toml", "rb") as f:
        return tomllib.load(f)


def zero_e_vazio():
    """Não existe tempo zero: 0 digitado vale como vazio (premissa [entradas] zero_e_vazio)."""
    return bool(premissas().get("entradas", {}).get("zero_e_vazio", False))


def tempo(s):
    """Tempo digitado → número; com zero_e_vazio, 0 (ou negativo) vira vazio."""
    v = pd.to_numeric(s, errors="coerce")
    return v.where(v > 0) if zero_e_vazio() else v


def xd_com_recebido_embalado():
    """SOC de transbordo (XD) tem o recebido→embalado do próprio SOC (premissa [bwt] xd_com_recebido_embalado)."""
    return bool(premissas().get("bwt", {}).get("xd_com_recebido_embalado", False))


# regras que o software antigo não tem: (seção, chave, valor que desliga)
_REGRAS_NOVAS = [("entradas", "zero_e_vazio", False), ("bwt", "xd_com_recebido_embalado", False),
                 ("soc_novo", "fatores_por_mes", []), ("targets", "fonte_tempos", "metas_areas")]


@contextmanager
def paridade_com_o_antigo():
    """Desliga as regras que o software antigo não tem (zero = vazio, XD com tempo, curva de SOC novo), para
    comparar os dois com os mesmos dados."""
    antes = []
    for secao, chave, desligado in _REGRAS_NOVAS:
        s = premissas().setdefault(secao, {})
        antes.append((s, chave, chave in s, s.get(chave)))
        s[chave] = desligado
    try:
        yield
    finally:
        for s, chave, tinha, valor in antes:
            if tinha:
                s[chave] = valor
            else:
                s.pop(chave, None)


@cache
def fontes():
    with open(PASTA_CONFIG / "fontes.toml", "rb") as f:
        return tomllib.load(f)
