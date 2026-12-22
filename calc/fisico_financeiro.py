"""Cronograma físico-financeiro (aba 02c)."""

from dataclasses import dataclass
from datetime import date

from .calendario import UM_DIA, Calendario


@dataclass
class ItemDistribuicao:
    id: int
    inicio: date | None
    termino: date | None
    duracao: float | None  # dias úteis; 0 = marco
    custo: float


@dataclass
class CelulaDistribuicao:
    id: int
    mes: date
    fisico_pct: float
    financeiro: float


@dataclass
class LinhaMensal:
    mes: date  # primeiro dia do mês
    fisico_pct: float
    fisico_acum_pct: float
    financeiro: float
    financeiro_acum: float


def inicio_do_mes(d: date) -> date:
    return d.replace(day=1)


def proximo_mes(m: date) -> date:
    return date(m.year + 1, 1, 1) if m.month == 12 else date(m.year, m.month + 1, 1)


def distribuir_por_mes(
    folhas: list[ItemDistribuicao], cal: Calendario
) -> tuple[list[CelulaDistribuicao], list[LinhaMensal]]:
    """Reparte custo e peso físico de cada atividade-folha pelos meses, na proporção dos dias úteis.

    O peso físico de uma atividade é a sua duração sobre a soma das durações.
    Um marco põe o custo inteiro no mês da sua data e não tem peso físico.
    """
    validas = [f for f in folhas if f.inicio and f.termino and f.duracao is not None]
    peso_total = sum(f.duracao or 0 for f in validas)
    celulas: list[CelulaDistribuicao] = []

    for f in validas:
        if f.duracao == 0:
            celulas.append(CelulaDistribuicao(f.id, inicio_do_mes(f.inicio), 0, f.custo))
            continue
        por_mes: dict[date, int] = {}
        d = f.inicio
        while d <= f.termino:
            if cal.e_util(d):
                m = inicio_do_mes(d)
                por_mes[m] = por_mes.get(m, 0) + 1
            d += UM_DIA
        dias = sum(por_mes.values()) or 1
        for mes, n in por_mes.items():
            celulas.append(
                CelulaDistribuicao(f.id, mes, n / peso_total * 100 if peso_total > 0 else 0, f.custo * n / dias)
            )

    agregado: dict[date, list[float]] = {}
    for c in celulas:
        a = agregado.setdefault(c.mes, [0.0, 0.0])
        a[0] += c.fisico_pct
        a[1] += c.financeiro

    meses: list[LinhaMensal] = []
    if agregado:
        # Preenche os meses sem atividade para a curva S ser contínua.
        fis_acum = fin_acum = 0.0
        m, ultimo = min(agregado), max(agregado)
        while m <= ultimo:
            fis, fin = agregado.get(m, (0.0, 0.0))
            fis_acum += fis
            fin_acum += fin
            meses.append(LinhaMensal(m, fis, fis_acum, fin, fin_acum))
            m = proximo_mes(m)
    return celulas, meses
