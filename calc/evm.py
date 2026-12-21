"""Controle EVM (aba 07). Todos os valores são acumulados até ao fim do período.

Segue as regras do template: a validação vem antes da leitura dos índices; a leitura e as cores
usam os índices arredondados a 2 casas; CV e SV mantêm os cêntimos; EAC = BAC / CPI.
"""

from dataclasses import dataclass

ACOES = {
    "Orçamento zero: índices n.a.": "Acompanhar entregas; os índices de custo são n.a.",
    "Sem execução prevista": "Confirmar o plano e acompanhar o início.",
    "Execução não iniciada": "Confirmar mobilização e recuperar o trabalho.",
    "Custo sem valor agregado": "Verificar custos e medição do trabalho aceite.",
    "AC zero: confirmar custo": "Confirmar o custo real; CPI e EAC são n.a.",
    "Sem PV para comparar prazo": "Confirmar antecipação e coerência do plano.",
    "Custo acima e atraso": "Priorizar tarefas críticas e rever os custos.",
    "Custo acima; prazo em linha": "Rever custos sem prejudicar o prazo.",
    "Custo em linha; atraso": "Reprogramar tarefas críticas e recursos.",
    "Pequeno desvio; acompanhar": "Acompanhar CV e SV e confirmar a medição.",
    "No custo e no prazo": "Manter o plano e validar a próxima medição.",
    "Desempenho favorável": "Manter o desempenho e confirmar a qualidade.",
}
# Para as cores: bom, atenção ou crítico.
SITUACAO_LEITURA = {
    "No custo e no prazo": "ok", "Desempenho favorável": "ok", "Sem execução prevista": "ok",
    "Pequeno desvio; acompanhar": "atencao", "Custo acima; prazo em linha": "atencao",
    "Custo em linha; atraso": "atencao", "Sem PV para comparar prazo": "atencao",
    "AC zero: confirmar custo": "atencao", "Orçamento zero: índices n.a.": "atencao",
    "Custo acima e atraso": "critico", "Execução não iniciada": "critico", "Custo sem valor agregado": "critico",
}


@dataclass
class MedicaoEntrada:
    periodo: int
    metodo: str  # AVANCO ou EV_INFORMADO
    ac_acumulado: float | None
    ev_informado: float | None = None
    avanco_validado_pct: float | None = None  # 0 a 100
    acao_manual: str = ""


@dataclass
class MedicaoCalculada:
    periodo: int
    pv: float | None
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

    @property
    def situacao(self) -> str:
        if self.validacao == "Sem registro":
            return ""
        return SITUACAO_LEITURA.get(self.leitura, "atencao") if self.valido else "erro"


def _r2(v: float) -> float:
    return round(v + 0.0, 2)


def _leitura(bac: float, pv: float, ev: float, ac: float, cpi: float | None, spi: float | None) -> str:
    cv, sv = _r2(ev - ac), _r2(ev - pv)
    if bac == 0:
        return "Orçamento zero: índices n.a."
    if ev == 0 and ac == 0:
        return "Sem execução prevista" if pv == 0 else "Execução não iniciada"
    if ev == 0:
        return "Custo sem valor agregado"
    if ac == 0:
        return "AC zero: confirmar custo"
    if pv == 0:
        return "Sem PV para comparar prazo"
    c, s = _r2(cpi), _r2(spi)
    if c < 1 and s < 1:
        return "Custo acima e atraso"
    if c < 1:
        return "Custo acima; prazo em linha"
    if s < 1:
        return "Custo em linha; atraso"
    if c == 1 and s == 1 and (cv != 0 or sv != 0):
        return "Pequeno desvio; acompanhar"
    if cv == 0 and sv == 0:
        return "No custo e no prazo"
    return "Desempenho favorável"


def calcular_evm(bac: float, pv_acumulado: list[float], medicoes: list[MedicaoEntrada]) -> list[MedicaoCalculada]:
    """``pv_acumulado[0]`` é o PV acumulado do período 1. Um período sem dados fica "Sem registro"."""
    bac = _r2(bac)
    resultado: list[MedicaoCalculada] = []
    max_ev = max_ac = None

    for m in sorted(medicoes, key=lambda x: x.periodo):
        dentro = 0 < m.periodo <= len(pv_acumulado)
        pv = _r2(pv_acumulado[m.periodo - 1]) if dentro else None
        ac = None if m.ac_acumulado is None else _r2(m.ac_acumulado)
        if m.metodo == "EV_INFORMADO":
            valor_metodo = m.ev_informado
            ev = None if m.ev_informado is None else _r2(m.ev_informado)
        else:
            valor_metodo = m.avanco_validado_pct
            ev = None if m.avanco_validado_pct is None else _r2(bac * m.avanco_validado_pct / 100)
        tem_dados = ac is not None or valor_metodo is not None

        if not dentro:
            validacao = "Período fora do cronograma" if tem_dados else "Sem registro"
        elif not tem_dados:
            validacao = "Sem registro"
        elif m.metodo == "AVANCO" and m.avanco_validado_pct is None:
            validacao = "Preencher avanço validado"
        elif m.metodo == "AVANCO" and not 0 <= m.avanco_validado_pct <= 100:
            validacao = "Avanço entre 0% e 100%"
        elif m.metodo == "EV_INFORMADO" and m.ev_informado is None:
            validacao = "Preencher EV"
        elif m.metodo == "EV_INFORMADO" and m.ev_informado < 0:
            validacao = "EV não pode ser negativo"
        elif ev > bac:
            validacao = "EV superior ao BAC"
        elif ac is None:
            validacao = "Preencher AC"
        elif ac < 0:
            validacao = "AC não pode ser negativo"
        elif max_ev is not None and ev < max_ev:
            validacao = "EV acumulado diminuiu"
        elif max_ac is not None and ac < max_ac:
            validacao = "AC acumulado diminuiu"
        else:
            validacao = "OK"

        valido = validacao == "OK"
        cpi = spi = eac = vac = cv = sv = None
        if valido:
            cv, sv = _r2(ev - ac), _r2(ev - pv)
            cpi = ev / ac if ac else None
            spi = ev / pv if pv else None
            eac = _r2(bac / cpi) if cpi is not None and cpi > 0 else None
            vac = _r2(bac - eac) if eac is not None else None
            leitura = _leitura(bac, pv, ev, ac, cpi, spi)
        else:
            leitura = validacao
        if validacao == "Sem registro":
            acao = ""
        elif m.acao_manual.strip():
            acao = m.acao_manual.strip()
        elif valido:
            acao = ACOES[leitura]
        elif validacao.startswith("Preencher"):
            acao = "Registar os dados reais do período."
        else:
            acao = "Corrigir os campos assinalados no período."

        resultado.append(MedicaoCalculada(
            periodo=m.periodo, pv=pv, ev=ev, ac=ac, cv=cv, sv=sv, cpi=cpi, spi=spi, eac=eac, vac=vac,
            valido=valido, validacao=validacao, leitura=leitura, acao_sugerida=acao,
        ))
        # Como no Excel, a comparação usa o máximo dos períodos anteriores com valor, válidos ou não.
        if ev is not None:
            max_ev = ev if max_ev is None else max(max_ev, ev)
        if ac is not None:
            max_ac = ac if max_ac is None else max(max_ac, ac)
    return resultado


def ultimo_valido(medicoes: list[MedicaoCalculada]) -> MedicaoCalculada | None:
    """O resumo e o painel usam sempre o último período válido."""
    return next((m for m in reversed(medicoes) if m.valido), None)
