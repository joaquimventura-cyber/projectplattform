"""Controlo EVM (aba 07): medições por período comparadas com a linha de base activa."""

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db import transaction

from calc import MedicaoEntrada, calcular_evm, ultimo_valido
from calc.evm import MedicaoCalculada
from projetos.models import MedicaoEvm, Projeto

from .linhas import ler_numero
from .models import LinhaBase
from .planeamento import meses_linha_base


@dataclass
class Periodo:
    numero: int
    mes: date
    fim: date
    pv: float
    ac: str = ""
    ev: str = ""
    avanco: str = ""
    acao: str = ""
    erros: list[str] | None = None
    calc: MedicaoCalculada | None = None


def linha_base_activa(projeto: Projeto) -> LinhaBase | None:
    return projeto.linhas_base.filter(ativa=True).first()


def _texto(v: Decimal | None) -> str:
    return "" if v is None else format(v.normalize(), "f")


def periodos(projeto: Projeto, lb: LinhaBase) -> list[Periodo]:
    """Um período por mês da linha de base, com o PV acumulado e o que já foi registado."""
    gravadas = {m.periodo: m for m in projeto.medicoes_evm.all()}
    resultado = []
    for k, m in enumerate(meses_linha_base(lb), start=1):
        g = gravadas.get(k)
        fim = m["mes"].replace(day=calendar.monthrange(m["mes"].year, m["mes"].month)[1])
        resultado.append(Periodo(
            numero=k, mes=m["mes"], fim=fim, pv=m["financeiro_acum"],
            ac=_texto(g.ac_acumulado) if g else "", ev=_texto(g.ev_informado) if g else "",
            avanco=_texto(g.avanco_validado_pct) if g else "", acao=g.acao_manual if g else "",
        ))
    return resultado


def ler_formulario(dados, lista: list[Periodo]) -> None:
    for p in lista:
        pref = f"p-{p.numero}-"
        p.ac = (dados.get(pref + "ac") or "").strip()[:30]
        p.ev = (dados.get(pref + "ev") or "").strip()[:30]
        p.avanco = (dados.get(pref + "avanco") or "").strip().replace("%", "")[:10]
        p.acao = (dados.get(pref + "acao") or "").strip()[:500]


def _numero(v: str) -> float | None | str:
    return ler_numero(v)


def calcular(projeto: Projeto, lb: LinhaBase, lista: list[Periodo]) -> tuple[list[Periodo], MedicaoCalculada | None]:
    """Valida os números escritos e calcula os indicadores de cada período."""
    entradas = []
    for p in lista:
        p.erros = []
        valores = {}
        for campo, rotulo in (("ac", "AC"), ("ev", "EV"), ("avanco", "Avanço")):
            n = _numero(getattr(p, campo))
            if n == "invalido":
                p.erros.append(f"{rotulo}: número inválido")
                n = None
            valores[campo] = n
        entradas.append(MedicaoEntrada(
            periodo=p.numero, metodo=projeto.metodo_ev, ac_acumulado=valores["ac"],
            ev_informado=valores["ev"], avanco_validado_pct=valores["avanco"], acao_manual=p.acao,
        ))
    calc = calcular_evm(float(lb.custo_total), [p.pv for p in lista], entradas)
    for p, c in zip(lista, calc, strict=True):
        p.calc = c
    return lista, ultimo_valido(calc)


def guardar(projeto: Projeto, lista: list[Periodo]) -> bool:
    """Grava as medições; números ilegíveis impedem a gravação. Os avisos do EVM não impedem (como no Excel)."""
    if any(p.erros for p in lista):
        return False

    def dec(v: str, casas: int) -> Decimal | None:
        n = ler_numero(v)
        return None if not isinstance(n, float) else Decimal(str(round(n, casas)))

    with transaction.atomic():
        projeto.medicoes_evm.all().delete()
        MedicaoEvm.objects.bulk_create([
            MedicaoEvm(projeto=projeto, periodo=p.numero, metodo=projeto.metodo_ev, ac_acumulado=dec(p.ac, 4),
                       ev_informado=dec(p.ev, 4), avanco_validado_pct=dec(p.avanco, 4), acao_manual=p.acao,
                       data_medicao=p.fim)
            for p in lista if p.ac or p.ev or p.avanco or p.acao
        ])
    return True


def avanco_do_cronograma(projeto: Projeto, lb: LinhaBase) -> float | None:
    """% concluída das tarefas do cronograma, ponderada pelo custo na linha de base (sugestão para o avanço validado)."""
    if not lb.custo_total:
        return None
    pct = dict(projeto.atividades.values_list("id", "pct_concluido"))
    total = sum(
        float(it.custo or 0) * float(pct.get(it.atividade_id, 0) or 0)
        for it in lb.itens.filter(tipo__in=("ATIVIDADE", "MARCO"))
    )
    return round(total / float(lb.custo_total), 2)


# ── Curva S ──

def _n(v: float) -> str:
    return f"{v:.1f}"


def curva_s(lista: list[Periodo], bac: float) -> dict | None:
    """Geometria do gráfico PV × EV × AC (acumulados). Números como texto com ponto para o SVG."""
    if not lista:
        return None
    largura, altura, esq, dir_, topo, base = 760, 280, 64, 56, 16, 36
    pw, ph = largura - esq - dir_, altura - topo - base
    validos = [p for p in lista if p.calc and p.calc.valido]
    maximo = max([bac, *(p.calc.ac for p in validos), *(p.pv for p in lista)] or [1]) or 1
    passo = 10 ** max(0, len(str(int(maximo))) - 1)
    for mult in (1, 2, 2.5, 5, 10):
        if maximo / (passo * mult) <= 5:
            passo *= mult
            break
    teto = passo * -(-maximo // passo)
    n = len(lista)
    x = lambda i: esq + (pw * (i + 0.5) / n)  # noqa: E731
    y = lambda v: topo + ph - ph * v / teto  # noqa: E731

    def serie(pontos):
        return " ".join(f"{_n(x(i))},{_n(y(v))}" for i, v in pontos)

    pv = [(i, p.pv) for i, p in enumerate(lista)]
    idx = {p.numero: i for i, p in enumerate(lista)}
    ev = [(idx[p.numero], p.calc.ev) for p in validos]
    ac = [(idx[p.numero], p.calc.ac) for p in validos]
    grelha = []
    v = 0.0
    while v <= teto + 0.001:
        grelha.append({"y": _n(y(v)), "rotulo": f"{v:,.0f}".replace(",", " ")})
        v += passo
    rotulos_x = [{"x": _n(x(i)), "texto": p.mes.strftime("%m/%y")} for i, p in enumerate(lista)
                 if n <= 12 or i % -(-n // 12) == 0]
    colunas = [{"x": _n(esq + pw * i / n), "largura": _n(pw / n), "p": p} for i, p in enumerate(lista)]

    def fim(pontos, nome):
        if not pontos:
            return None
        i, val = pontos[-1]
        return {"x": _n(x(i) + 6), "y": _n(y(val) + 4), "nome": nome}

    rotulos = [r for r in (fim(pv, "PV"), fim(ev, "EV"), fim(ac, "AC")) if r]
    # Afasta rótulos de fim de linha que ficariam sobrepostos.
    rotulos.sort(key=lambda r: float(r["y"]))
    for a, b in zip(rotulos, rotulos[1:], strict=False):
        if float(b["y"]) - float(a["y"]) < 12:
            b["y"] = _n(float(a["y"]) + 12)
    return {
        "largura": largura, "altura": altura, "esq": esq, "dir": largura - dir_, "base": _n(topo + ph),
        "pv": serie(pv), "ev": serie(ev), "ac": serie(ac), "grelha": grelha, "rotulos_x": rotulos_x,
        "rotulos": rotulos, "colunas": colunas, "bac_y": _n(y(bac)), "rotulo_x_y": _n(topo + ph + 18),
        "pontos_ev": [{"x": _n(x(i)), "y": _n(y(v))} for i, v in ev],
        "pontos_ac": [{"x": _n(x(i)), "y": _n(y(v))} for i, v in ac],
    }


def curva_indices(lista: list[Periodo]) -> dict | None:
    """CPI e SPI por período válido, numa escala comum de índice, com a referência 1,00."""
    validos = [(k, p) for k, p in enumerate(lista) if p.calc and p.calc.valido]
    if not validos:
        return None
    largura, altura, esq, dir_, topo, base = 760, 220, 64, 56, 16, 36
    pw, ph = largura - esq - dir_, altura - topo - base
    valores = [v for _, p in validos for v in (p.calc.cpi, p.calc.spi) if v is not None]
    lo = min([0.5, *valores])
    hi = max([1.5, *valores])
    lo, hi = (int(lo * 4) / 4), (-int(-hi * 4) / 4)  # múltiplos de 0,25
    n = len(lista)
    x = lambda i: esq + pw * (i + 0.5) / n  # noqa: E731
    y = lambda v: topo + ph - ph * (v - lo) / (hi - lo)  # noqa: E731

    def serie(attr):
        pts = [(k, getattr(p.calc, attr)) for k, p in validos if getattr(p.calc, attr) is not None]
        return pts, " ".join(f"{_n(x(k))},{_n(y(v))}" for k, v in pts)

    cpi_pts, cpi = serie("cpi")
    spi_pts, spi = serie("spi")
    grelha, v = [], lo
    while v <= hi + 1e-9:
        grelha.append({"y": _n(y(v)), "rotulo": f"{v:.2f}".replace(".", ",")})
        v += 0.25
    rotulos = []
    for pts, nome in ((cpi_pts, "CPI"), (spi_pts, "SPI")):
        if pts:
            k, val = pts[-1]
            rotulos.append({"x": _n(x(k) + 6), "y": _n(y(val) + 4), "nome": nome})
    rotulos.sort(key=lambda r: float(r["y"]))
    for a, b in zip(rotulos, rotulos[1:], strict=False):
        if float(b["y"]) - float(a["y"]) < 12:
            b["y"] = _n(float(a["y"]) + 12)
    return {
        "largura": largura, "altura": altura, "esq": esq, "dir": largura - dir_, "base": _n(topo + ph),
        "cpi": cpi, "spi": spi, "grelha": grelha, "um": _n(y(1)), "rotulos": rotulos,
        "rotulo_x_y": _n(topo + ph + 18),
        "rotulos_x": [{"x": _n(x(i)), "texto": p.mes.strftime("%m/%y")} for i, p in enumerate(lista)
                      if n <= 12 or i % -(-n // 12) == 0],
        "pontos_cpi": [{"x": _n(x(k)), "y": _n(y(v))} for k, v in cpi_pts],
        "pontos_spi": [{"x": _n(x(k)), "y": _n(y(v))} for k, v in spi_pts],
        "colunas": [{"x": _n(esq + pw * i / n), "largura": _n(pw / n), "p": p} for i, p in enumerate(lista)],
    }
