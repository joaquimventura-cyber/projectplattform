"""Carregar e gravar o cronograma de um projecto, recalculando-o com o motor de cálculo."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import CharField, F, Value
from django.db.models.functions import Cast, Concat
from django.utils import timezone

from calc import (
    AtividadeEntrada,
    Calendario,
    calcular_cronograma,
    chave_edt,
    escrever_predecessoras,
    ler_predecessoras,
    normalizar_edt,
)
from calc.cronograma import DependenciaEntrada
from projetos.models import Projeto

from .linhas import Linha, ler_numero
from .models import Atividade, ColunaCronograma, Dependencia

RE_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BLOQUEANTES = re.compile(r"duplicado|Falta código EDT|EDT inválido|sem pai")


@dataclass
class Calculado:
    inicio: date | None
    termino: date | None
    duracao: float | None
    custo: float
    tipo: str
    folga: int | None
    critica: bool


@dataclass
class Mensagem:
    id_exibicao: int | None
    mensagem: str


def _iso(d: date | None) -> str:
    return d.isoformat() if d else ""


def _decimal(v: float | None) -> Decimal | None:
    return None if v is None else Decimal(str(round(v, 2)))


def _inteiro(v: Decimal) -> float | int:
    return int(v) if v == int(v) else float(v)


def _num(v: Decimal | None) -> str:
    if v is None:
        return ""
    t = format(v.normalize(), "f")
    return t


def contexto_calculo(projeto: Projeto) -> tuple[Calendario, date]:
    cal = projeto.calendario
    calendario = Calendario(
        dias_uteis=cal.dias_uteis if cal else None,
        feriados=list(cal.feriados.values_list("data", flat=True)) if cal else None,
    )
    tap = getattr(projeto, "termo_abertura", None)
    inicio = (tap.inicio_referencia if tap else None) or timezone.localdate()
    return calendario, inicio


def carregar(projeto: Projeto) -> tuple[list[Linha], dict[int, Calculado], list[ColunaCronograma]]:
    atividades = list(projeto.atividades.all())
    deps = Dependencia.objects.filter(sucessora__projeto=projeto).values_list(
        "sucessora_id", "predecessora__id_exibicao", "tipo", "defasagem_dias"
    )
    por_sucessora: dict = {}
    for suc, pred, tipo, lag in deps:
        por_sucessora.setdefault(suc, []).append(DependenciaEntrada(pred, tipo, lag))
    atividades.sort(key=lambda a: chave_edt(a.edt))
    linhas, calc = [], {}
    for a in atividades:
        linhas.append(Linha(
            id=str(a.id), id_exibicao=a.id_exibicao, edt=a.edt, nome=a.nome,
            duracao_dias=_num(a.duracao_dias),
            inicio_minimo=_iso(a.inicio_minimo), termino_informado=_iso(a.termino_informado),
            predecessoras=escrever_predecessoras(sorted(por_sucessora.get(a.id, []), key=lambda d: d.predecessora)),
            recursos=a.recursos, custo=_num(a.custo_informado), marco=a.marco, pct_concluido=_num(a.pct_concluido),
            extras=dict(a.extras or {}),
        ))
        calc[a.id_exibicao] = Calculado(
            inicio=a.calc_inicio, termino=a.calc_termino,
            duracao=None if a.calc_duracao is None else _inteiro(a.calc_duracao),
            custo=float(a.calc_custo or 0), tipo=a.calc_tipo or "ATIVIDADE", folga=a.calc_folga,
            critica=a.calc_folga == 0 and a.calc_tipo != "RESUMO",
        )
    return linhas, calc, list(projeto.colunas.all())


def guardar(projeto: Projeto, linhas: list[Linha]) -> tuple[bool, list[Mensagem], list[Mensagem]]:
    """Valida, recalcula e grava tudo numa transacção.

    Erros de identificação (ID/EDT duplicado ou em falta, predecessora mal escrita, campo inválido)
    impedem a gravação; os restantes ficam como avisos, como no Excel.
    """
    erros: list[Mensagem] = []
    colunas = {str(c.id): c for c in projeto.colunas.all()}
    entrada: list[AtividadeEntrada] = []
    vistos: set[int] = set()

    for l in linhas:
        def e(m: str, l=l) -> None:
            erros.append(Mensagem(l.id_exibicao, m))

        if not l.nome:
            e("Falta o nome da tarefa")
        if l.id_exibicao in vistos:
            e("ID da tarefa duplicado")
        vistos.add(l.id_exibicao)
        duracao = ler_numero(l.duracao_dias)
        if duracao == "invalido" or (duracao is not None and (duracao < 0 or duracao > 99999)):
            e("Duração deve ser um número de dias úteis >= 0 (pode ter decimais, ex.: 2,5)")
        elif isinstance(duracao, float) and round(duracao, 2) != duracao:
            e("Duração: use no máximo 2 casas decimais")
        custo = ler_numero(l.custo)
        if custo == "invalido" or (custo is not None and custo < 0):
            e("Informe custo numérico >= 0")
        pct = ler_numero(l.pct_concluido)
        if pct == "invalido" or (pct is not None and not 0 <= pct <= 100):
            e("% concluída deve estar entre 0 e 100")
        datas: dict[str, date | None] = {}
        for campo, rotulo in (("inicio_minimo", "Início mínimo"), ("termino_informado", "Término informado")):
            v = getattr(l, campo)
            datas[campo] = None
            if v:
                try:
                    if not RE_DATA.match(v):
                        raise ValueError
                    datas[campo] = date.fromisoformat(v)
                except ValueError:
                    e(f"{rotulo}: data inválida")
        for cid, v in l.extras.items():
            c = colunas.get(cid)
            if not c or not v:
                continue
            if c.tipo == "NUMERO" and ler_numero(v) == "invalido":
                e(f"{c.nome}: número inválido")
            if c.tipo == "DATA" and not RE_DATA.match(v):
                e(f"{c.nome}: data inválida")
            if c.tipo == "LISTA" and v not in c.opcoes:
                e(f"{c.nome}: opção inválida")
        preds = ler_predecessoras(l.predecessoras)
        if not preds.ok:
            e(preds.erro)
        entrada.append(AtividadeEntrada(
            id=l.id_exibicao, edt=l.edt, nome=l.nome,
            duracao_dias=duracao if isinstance(duracao, float) and duracao >= 0 else None,
            inicio_minimo=datas["inicio_minimo"], termino_informado=datas["termino_informado"], marco=l.marco,
            pct_concluido=pct if isinstance(pct, float) else 0,
            custo=custo if isinstance(custo, float) else None,
            predecessoras=preds.valor if preds.ok else [],
        ))

    calendario, inicio = contexto_calculo(projeto)
    resultado = calcular_cronograma(entrada, inicio, calendario)
    for er in resultado.erros:
        if BLOQUEANTES.search(er.mensagem):
            erros.append(Mensagem(er.id, er.mensagem))
    avisos = [Mensagem(er.id, er.mensagem) for er in resultado.erros if not BLOQUEANTES.search(er.mensagem)]
    if erros:
        return False, erros, avisos

    calc_por_id = {a.id: a for a in resultado.atividades}
    existentes = {str(i) for i in projeto.atividades.values_list("id", flat=True)}
    manter = [l.id for l in linhas if l.id in existentes]

    with transaction.atomic():
        projeto.atividades.exclude(id__in=manter).delete()
        # Liberta ID e EDT das linhas mantidas para evitar colisões de unicidade durante a troca.
        Atividade.objects.filter(projeto=projeto).update(
            id_exibicao=F("id_exibicao") + 1_000_000, edt=Concat(Value("tmp-"), Cast("id", CharField())), pai=None
        )
        uuid_por_edt: dict[str, object] = {}
        for ordem, (l, ent) in enumerate(zip(linhas, entrada, strict=True)):
            c = calc_por_id[l.id_exibicao]
            dados = {
                "id_exibicao": l.id_exibicao, "edt": normalizar_edt(l.edt), "nome": l.nome, "ordem": ordem,
                "duracao_dias": _decimal(ent.duracao_dias), "inicio_minimo": ent.inicio_minimo,
                "termino_informado": ent.termino_informado, "marco": l.marco,
                "pct_concluido": Decimal(str(round(ent.pct_concluido or 0, 2))),
                "custo_informado": None if c.tipo == "RESUMO" or ent.custo is None else Decimal(str(ent.custo)),
                "recursos": l.recursos,
                "extras": {k: v for k, v in l.extras.items() if v and k in colunas},
                "calc_inicio": c.inicio, "calc_termino": c.termino, "calc_duracao": _decimal(c.duracao),
                "calc_custo": Decimal(str(round(c.custo, 4))), "calc_tipo": c.tipo, "calc_folga": c.folga,
            }
            if l.id in existentes:
                Atividade.objects.filter(id=l.id).update(**dados)
                uuid_por_edt[dados["edt"]] = l.id
            else:
                uuid_por_edt[dados["edt"]] = Atividade.objects.create(projeto=projeto, **dados).id
        for edt, ident in uuid_por_edt.items():
            if "." in edt:
                Atividade.objects.filter(id=ident).update(pai_id=uuid_por_edt.get(edt.rsplit(".", 1)[0]))
        Dependencia.objects.filter(sucessora__projeto=projeto).delete()
        uuid_por_exibicao = {l.id_exibicao: uuid_por_edt[normalizar_edt(l.edt)] for l in linhas}
        Dependencia.objects.bulk_create([
            Dependencia(predecessora_id=uuid_por_exibicao[p.predecessora], sucessora_id=uuid_por_exibicao[a.id],
                        tipo=p.tipo, defasagem_dias=p.defasagem_dias)
            for a in entrada for p in a.predecessoras
            if p.predecessora in uuid_por_exibicao and p.predecessora != a.id
        ])
        Projeto.objects.filter(id=projeto.id).update(atualizado_em=timezone.now())
    return True, [], avisos
