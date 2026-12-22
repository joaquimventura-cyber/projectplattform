"""Cronograma (aba 02): hierarquia pelo EDT, método do caminho crítico em dias úteis e resumos.

Convenção interna: cada atividade ocupa os dias úteis [ES, EF), em índices do eixo.
Uma atividade de duração d que começa no índice s termina no dia s + d − 1.
Um marco tem duração 0 e a sua data é a do dia s.
"""

import math
import re
from collections import deque
from dataclasses import dataclass, field
from datetime import date

from .calendario import Calendario, EixoUteis

RE_EDT = re.compile(r"^\d+(\.\d+)*$")


@dataclass
class DependenciaEntrada:
    predecessora: int  # ID de exibição da predecessora
    tipo: str = "TI"  # TI, II, TT ou IT
    defasagem_dias: int = 0


def _inteiro_se_possivel(v: float) -> float | int:
    return int(v) if v == int(v) else round(v, 2)


@dataclass
class AtividadeEntrada:
    id: int  # "Id" visível (coluna A do Excel)
    edt: str
    nome: str
    duracao_dias: float | None = None  # dias úteis; aceita fracções (2,5)
    inicio_minimo: date | None = None
    termino_informado: date | None = None
    marco: bool = False
    pct_concluido: float | None = None
    custo: float | None = None
    predecessoras: list[DependenciaEntrada] = field(default_factory=list)


@dataclass
class AtividadeCalculada:
    id: int
    edt: str
    nivel: int
    edt_pai: str | None
    tipo: str  # RESUMO, ATIVIDADE ou MARCO
    inicio: date | None
    termino: date | None
    duracao: float | None  # dias úteis (a informada, que pode ter fracção)
    custo: float
    pct_concluido: float
    folga: int | None  # folga total em dias úteis (só atividades e marcos)
    critica: bool


@dataclass
class ErroCronograma:
    id: int | None
    mensagem: str


@dataclass
class ResultadoCronograma:
    atividades: list[AtividadeCalculada]
    erros: list[ErroCronograma]
    inicio: date | None
    termino: date | None
    prazo_dias_uteis: int | None
    custo_total: float  # soma dos custos das atividades-folha (BAC do cronograma)


def normalizar_edt(edt: str) -> str:
    return edt.strip().replace(",", ".")


def edt_pai(edt: str) -> str | None:
    i = edt.rfind(".")
    return None if i < 0 else edt[:i]


def chave_edt(edt: str) -> tuple[int, ...]:
    """Chave de ordenação natural: 1.2 < 1.10 < 2."""
    return tuple(int(p) if p.isdigit() else -1 for p in edt.split("."))


@dataclass
class _Dep:
    de: int
    para: int
    tipo: str
    lag: int


def calcular_cronograma(
    entrada: list[AtividadeEntrada], inicio_projeto: date, calendario: Calendario | None = None
) -> ResultadoCronograma:
    cal = calendario or Calendario()
    eixo = EixoUteis(cal, inicio_projeto)
    erros: list[ErroCronograma] = []

    # ── Validação de identificação e hierarquia ──
    por_id: dict[int, AtividadeEntrada] = {}
    por_edt: dict[str, AtividadeEntrada] = {}
    for a in entrada:
        edt = normalizar_edt(a.edt)
        if not isinstance(a.id, int) or a.id <= 0:
            erros.append(ErroCronograma(a.id, "ID da tarefa inválido"))
        elif a.id in por_id:
            erros.append(ErroCronograma(a.id, "ID da tarefa duplicado"))
        else:
            por_id[a.id] = a
        if not edt:
            erros.append(ErroCronograma(a.id, "Falta código EDT"))
        elif not RE_EDT.match(edt):
            erros.append(ErroCronograma(a.id, f"Código EDT inválido: {a.edt}"))
        elif edt in por_edt:
            erros.append(ErroCronograma(a.id, "Código EDT duplicado"))
        else:
            por_edt[edt] = a

    filhas: dict[str, list[str]] = {}
    for edt in por_edt:
        pai = edt_pai(edt)
        if pai is None:
            continue
        if pai not in por_edt:
            erros.append(ErroCronograma(por_edt[edt].id, f"EDT {edt} sem pai {pai}"))
            continue
        filhas.setdefault(pai, []).append(edt)

    def e_resumo(edt: str) -> bool:
        return bool(filhas.get(edt))

    for edt, a in por_edt.items():
        if e_resumo(edt) and a.custo not in (None, 0):
            erros.append(ErroCronograma(a.id, "Apague o custo do resumo"))
        if not e_resumo(edt) and a.custo is not None and a.custo < 0:
            erros.append(ErroCronograma(a.id, "Informe custo numérico >= 0"))

    # ── Folhas: atividades e marcos que entram no CPM ──
    folhas = [a for edt, a in por_edt.items() if not e_resumo(edt)]
    folha_por_id = {a.id: a for a in folhas}

    def inicio_minimo_herdado(edt: str) -> int:
        """O maior início mínimo entre o da própria atividade e os dos antepassados."""
        m = 0
        e: str | None = edt
        while e is not None:
            im = por_edt[e].inicio_minimo if e in por_edt else None
            if im:
                m = max(m, eixo.indice(im))
            e = edt_pai(e)
        return m

    deps: list[_Dep] = []
    for a in folhas:
        for p in a.predecessoras:
            if p.predecessora == a.id:
                erros.append(ErroCronograma(a.id, "A atividade não pode ser predecessora de si própria"))
            elif p.predecessora not in por_id:
                erros.append(ErroCronograma(a.id, f"Predecessora {p.predecessora} não existe"))
            elif p.predecessora not in folha_por_id:
                erros.append(ErroCronograma(a.id, f"Predecessora {p.predecessora} é um resumo"))
            else:
                deps.append(_Dep(p.predecessora, a.id, p.tipo or "TI", p.defasagem_dias or 0))

    # Ordenação topológica (Kahn) e detecção de ciclos.
    grau = {a.id: 0 for a in folhas}
    saidas: dict[int, list[_Dep]] = {}
    chegadas: dict[int, list[_Dep]] = {}
    for d in deps:
        grau[d.para] += 1
        saidas.setdefault(d.de, []).append(d)
        chegadas.setdefault(d.para, []).append(d)
    fila = deque(a.id for a in folhas if grau[a.id] == 0)
    ordem: list[int] = []
    while fila:
        ident = fila.popleft()
        ordem.append(ident)
        for d in saidas.get(ident, []):
            grau[d.para] -= 1
            if grau[d.para] == 0:
                fila.append(d.para)
    na_ordem = set(ordem)
    for a in folhas:
        if a.id not in na_ordem:
            erros.append(ErroCronograma(a.id, "Dependência circular"))

    # ── Passagem para a frente ──
    es_: dict[int, int] = {}
    ef_: dict[int, int] = {}
    dur: dict[int, int] = {}  # dias úteis ocupados no calendário (inteiro)
    dur_informada: dict[int, float] = {}  # duração mostrada (pode ter fracção)
    for ident in ordem:
        a = folha_por_id[ident]
        es = inicio_minimo_herdado(normalizar_edt(a.edt))
        # Uma duração com fracção ocupa o dia útil em que termina: 2,5 dias ocupam 3 dias do calendário.
        duracao_real = 0.0 if a.marco else max(0.0, float(a.duracao_dias or 0))
        duracao_base = math.ceil(round(duracao_real, 6))
        for d in chegadas.get(ident, []):
            p_es, p_ef = es_[d.de], ef_[d.de]
            lim = {
                "TI": p_ef + d.lag,
                "II": p_es + d.lag,
                "TT": p_ef + d.lag - duracao_base,
                "IT": p_es + d.lag - duracao_base,
            }[d.tipo]
            es = max(es, lim)
        duracao = duracao_base
        informada = duracao_real
        if not a.marco and a.termino_informado:
            # O término informado prevalece sobre a duração.
            fim = eixo.indice(a.termino_informado)
            if fim < es:
                erros.append(ErroCronograma(ident, "Término informado anterior ao início calculado"))
            else:
                duracao = fim - es + 1
                informada = float(duracao)
        if not a.marco and duracao == 0 and not a.termino_informado:
            erros.append(ErroCronograma(ident, "Informe a duração ou o término"))
        es_[ident] = es
        dur[ident] = duracao
        dur_informada[ident] = informada
        ef_[ident] = es + duracao

    # ── Passagem para trás (folga e caminho crítico) ──
    fim_projeto = max((ef_[i] for i in ordem), default=0)
    lf_: dict[int, int] = {}
    for ident in reversed(ordem):
        d0 = dur[ident]
        lf = fim_projeto
        for d in saidas.get(ident, []):
            s_lf = lf_[d.para]
            s_ls = s_lf - dur[d.para]
            lim = {
                "TI": s_ls - d.lag,
                "II": s_ls - d.lag + d0,
                "TT": s_lf - d.lag,
                "IT": s_lf - d.lag + d0,
            }[d.tipo]
            lf = min(lf, lim)
        lf_[ident] = lf

    # ── Resultado por atividade, com agregação dos resumos ──
    calculadas: dict[str, AtividadeCalculada] = {}

    def calcular(edt: str) -> AtividadeCalculada:
        if edt in calculadas:
            return calculadas[edt]
        a = por_edt[edt]
        nivel = len(edt.split("."))
        if e_resumo(edt):
            fs = [calcular(f) for f in filhas[edt]]
            inicios = [f.inicio for f in fs if f.inicio]
            terminos = [f.termino for f in fs if f.termino]
            inicio = min(inicios) if inicios else None
            termino = max(terminos) if terminos else None
            peso_total = sum(f.duracao or 0 for f in fs)
            if peso_total > 0:
                pct = sum(f.pct_concluido * (f.duracao or 0) for f in fs) / peso_total
            else:
                pct = sum(f.pct_concluido for f in fs) / len(fs) if fs else 0
            r = AtividadeCalculada(
                id=a.id, edt=edt, nivel=nivel, edt_pai=edt_pai(edt), tipo="RESUMO", inicio=inicio, termino=termino,
                duracao=cal.contar_uteis(inicio, termino) if inicio and termino else None,
                custo=sum(f.custo for f in fs), pct_concluido=round(pct, 2), folga=None,
                critica=any(f.critica for f in fs),
            )
        else:
            ok = a.id in es_
            folga = lf_[a.id] - ef_[a.id] if ok else None
            termino = None
            if ok:
                termino = eixo.data(es_[a.id] if dur[a.id] == 0 else ef_[a.id] - 1)
            r = AtividadeCalculada(
                id=a.id, edt=edt, nivel=nivel, edt_pai=edt_pai(edt), tipo="MARCO" if a.marco else "ATIVIDADE",
                inicio=eixo.data(es_[a.id]) if ok else None, termino=termino,
                duracao=_inteiro_se_possivel(dur_informada[a.id]) if ok else None,
                custo=a.custo or 0, pct_concluido=min(100, max(0, a.pct_concluido or 0)),
                folga=folga, critica=folga == 0,
            )
        calculadas[edt] = r
        return r

    for edt in por_edt:
        calcular(edt)

    atividades = sorted(calculadas.values(), key=lambda x: chave_edt(x.edt))
    com_datas = [a for a in atividades if a.tipo != "RESUMO"]
    inicios = [a.inicio for a in com_datas if a.inicio]
    terminos = [a.termino for a in com_datas if a.termino]
    inicio = min(inicios) if inicios else None
    termino = max(terminos) if terminos else None
    return ResultadoCronograma(
        atividades=atividades,
        erros=erros,
        inicio=inicio,
        termino=termino,
        prazo_dias_uteis=cal.contar_uteis(inicio, termino) if inicio and termino else None,
        custo_total=sum(a.custo for a in com_datas),
    )
