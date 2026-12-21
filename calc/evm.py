"""Controle EVM (aba 07). Todos os valores são acumulados até ao fim do período."""

from dataclasses import dataclass

ACOES = {
    "Sem registro": "Registar AC e o avanço do período.",
    "Dados inválidos": "Corrigir os dados do período antes de analisar.",
    "Custo e prazo dentro do plano": "Manter o plano e a monitorização.",
    "Acima do custo, prazo em dia": "Rever custos, produtividade e uso da reserva.",
    "Dentro do custo, atrasado": "Recuperar prazo: rever caminho crítico e recursos.",
    "Acima do custo e atrasado": "Plano de recuperação de custo e prazo; escalar ao patrocinador.",
}


@dataclass
class MedicaoEntrada:
    periodo: int
    metodo: str  # AVANCO ou EV_INFORMADO
    ac_acumulado: float | None
    ev_informado: float | None = None
    avanco_validado_pct: float | None = None  # 0 a 100


@dataclass
class MedicaoCalculada:
    periodo: int
    pv: float
    ev: float | None
    ac: float | None
    cv: float | None
    sv: float | None
    cpi: float | None
    spi: float | None
    eac: float | None
    vac: float | None
    valido: bool
    validacao: str  # "OK", "Sem registro" ou o campo a rever
    leitura: str
    acao_sugerida: str


def _r2(v: float) -> float:
    return round(v + 0.0, 2)


def calcular_evm(bac: float, pv_acumulado: list[float], medicoes: list[MedicaoEntrada]) -> list[MedicaoCalculada]:
    """``pv_acumulado[0]`` é o PV acumulado do período 1."""
    resultado: list[MedicaoCalculada] = []
    anterior: tuple[float, float] | None = None  # (ev, ac)

    for m in sorted(medicoes, key=lambda x: x.periodo):
        if 0 < m.periodo <= len(pv_acumulado):
            pv = _r2(pv_acumulado[m.periodo - 1])
        else:
            pv = _r2(pv_acumulado[-1] if pv_acumulado else 0)
        ac = m.ac_acumulado
        if m.metodo == "EV_INFORMADO":
            ev = m.ev_informado
        else:
            ev = None if m.avanco_validado_pct is None else bac * m.avanco_validado_pct / 100

        validacao = "OK"
        if ac is None and ev is None:
            validacao = "Sem registro"
        elif ac is None:
            validacao = "Informe o AC acumulado"
        elif ev is None:
            validacao = "Informe o EV" if m.metodo == "EV_INFORMADO" else "Informe o avanço validado"
        elif ac < 0:
            validacao = "AC não pode ser negativo"
        elif ev < 0 or ev > bac + 0.005:
            validacao = "EV deve estar entre 0 e o BAC"
        elif m.metodo == "AVANCO" and not 0 <= m.avanco_validado_pct <= 100:
            validacao = "Avanço deve estar entre 0% e 100%"
        elif anterior and (ac < anterior[1] or ev < anterior[0]):
            validacao = "Valores acumulados não podem diminuir"

        valido = validacao == "OK"
        cpi = ev / ac if valido and ac > 0 else None
        spi = ev / pv if valido and pv > 0 else None
        eac = bac / cpi if cpi is not None and cpi > 0 else None

        if validacao == "Sem registro":
            leitura = "Sem registro"
        elif not valido:
            leitura = "Dados inválidos"
        else:
            custo_mal = cpi is not None and _r2(cpi) < 1
            prazo_mal = spi is not None and _r2(spi) < 1
            if custo_mal and prazo_mal:
                leitura = "Acima do custo e atrasado"
            elif custo_mal:
                leitura = "Acima do custo, prazo em dia"
            elif prazo_mal:
                leitura = "Dentro do custo, atrasado"
            else:
                leitura = "Custo e prazo dentro do plano"

        resultado.append(
            MedicaoCalculada(
                periodo=m.periodo, pv=pv,
                ev=None if ev is None else _r2(ev), ac=None if ac is None else _r2(ac),
                cv=_r2(ev - ac) if valido else None, sv=_r2(ev - pv) if valido else None,
                cpi=cpi, spi=spi, eac=eac, vac=None if eac is None else bac - eac,
                valido=valido, validacao=validacao, leitura=leitura, acao_sugerida=ACOES[leitura],
            )
        )
        if valido:
            anterior = (ev, ac)
    return resultado


def ultimo_valido(medicoes: list[MedicaoCalculada]) -> MedicaoCalculada | None:
    """O resumo e o painel usam sempre o último período válido."""
    return next((m for m in reversed(medicoes) if m.valido), None)
