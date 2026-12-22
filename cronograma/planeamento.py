"""EAP (02b), dicionário da EAP (02d), orçamento (03 Custos) e linha de base, a partir do cronograma gravado."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from calc import ItemDistribuicao, chave_edt, distribuir_por_mes, normalizar_edt
from projetos.models import Projeto, TaxaCambio

from .linhas import ler_numero
from .models import Atividade, DicionarioEap, DistribuicaoMensal, LinhaBase, LinhaBaseItem, LinhaCusto
from .servico import contexto_calculo

CAMPOS_DICIONARIO = ("descricao", "entregavel", "criterio_aceitacao", "responsavel", "dependencias",
                     "premissas_restricoes", "evidencia", "estado")
ESTADOS_DICIONARIO = ["Não iniciado", "Em curso", "Concluído", "Aceite", "Em atraso", "Cancelado"]


def classificacao(a: Atividade) -> str:
    """Como a coluna "Classificação" da aba 02b."""
    if a.calc_tipo == "RESUMO":
        return "Entregável (resumo)"
    if a.calc_tipo == "MARCO" or a.marco:
        return "Marco"
    return "Pacote de trabalho"


def atividades_ordenadas(projeto: Projeto) -> list[Atividade]:
    atividades = list(projeto.atividades.select_related("dicionario"))
    atividades.sort(key=lambda a: chave_edt(a.edt))
    return atividades


def _tem_dicionario(a: Atividade) -> bool:
    d = getattr(a, "dicionario", None)
    return bool(d and d.descricao.strip())


# ── EAP ──

@dataclass
class No:
    atividade: Atividade
    nivel: int
    classificacao: str
    dicionario: DicionarioEap | None
    filhos: list["No"] = field(default_factory=list)


def eap(projeto: Projeto) -> tuple[list[No], list[No], dict]:
    """Devolve (lista plana, raízes da árvore, resumo) — o resumo tem os mesmos totais do topo da aba 02b."""
    nos: list[No] = []
    por_edt: dict[str, No] = {}
    raizes: list[No] = []
    for a in atividades_ordenadas(projeto):
        no = No(a, len(a.edt.split(".")), classificacao(a), getattr(a, "dicionario", None))
        nos.append(no)
        por_edt[a.edt] = no
        pai = por_edt.get(a.edt.rsplit(".", 1)[0]) if "." in a.edt else None
        (pai.filhos if pai else raizes).append(no)
    pacotes = [n for n in nos if n.classificacao == "Pacote de trabalho"]
    resumo = {
        "entregaveis_nivel1": sum(1 for n in nos if n.nivel == 1),
        "pacotes": len(pacotes),
        "custo_pacotes": sum((n.atividade.calc_custo or Decimal(0)) for n in pacotes),
        "dicionario_pct": round(100 * sum(1 for n in nos if _tem_dicionario(n.atividade)) / len(nos)) if nos else 0,
    }
    return nos, raizes, resumo


def gravar_dicionario(atividade: Atividade, dados: dict[str, str]) -> DicionarioEap:
    d, _ = DicionarioEap.objects.get_or_create(atividade=atividade)
    for c in CAMPOS_DICIONARIO:
        if c in dados:
            setattr(d, c, (dados[c] or "").strip()[: 200 if c in ("responsavel",) else 50 if c == "estado" else 5000])
    d.save()
    return d


def importar_dicionario(projeto: Projeto, entradas: list[dict[str, str]]) -> tuple[int, list[str]]:
    """Grava as entradas lidas do Excel nas tarefas com o mesmo código EAP. Devolve (gravadas, códigos sem tarefa)."""
    por_edt = {a.edt: a for a in projeto.atividades.all()}
    gravadas, em_falta = 0, []
    with transaction.atomic():
        for e in entradas:
            a = por_edt.get(normalizar_edt(e.get("edt", "")))
            if a is None:
                em_falta.append(e.get("edt", ""))
                continue
            gravar_dicionario(a, {c: v for c, v in e.items() if c in CAMPOS_DICIONARIO and v})
            gravadas += 1
    return gravadas, em_falta


# ── Câmbio ──

def taxa_reporte(projeto: Projeto) -> Decimal | None:
    """Quantas unidades da moeda de reporte vale uma unidade da moeda do projecto (aba 00 Moedas, B7)."""
    if projeto.moeda_projeto == projeto.moeda_reporte:
        return Decimal(1)

    def ultima(moeda: str) -> Decimal | None:
        if moeda == "USD":
            return Decimal(1)
        t = TaxaCambio.objects.filter(moeda_id=moeda).order_by("-data_ref").first()
        return t.unidades_por_usd if t and t.unidades_por_usd > 0 else None

    origem, destino = ultima(projeto.moeda_projeto), ultima(projeto.moeda_reporte)
    return destino / origem if origem and destino else None


# ── Orçamento (03 Custos) ──

@dataclass
class LinhaOrcamento:
    edt: str = ""
    categoria: str = ""
    tecnica: str = ""
    custo_base: str = ""
    reserva_pct: str = ""
    premissa: str = ""
    risco: str = ""
    id: str = ""


LIMITES_ORCAMENTO = {"edt": 50, "categoria": 100, "tecnica": 100, "custo_base": 30, "reserva_pct": 10,
                     "premissa": 2000, "risco": 2000}
MAX_LINHAS_ORCAMENTO = 500
CATEGORIAS = ["Mão de obra", "Materiais", "Equipamentos", "Serviços de terceiros", "Software / licenças",
              "Viagens", "Formação", "Infraestrutura", "Outros"]
TECNICAS = ["Análoga", "Paramétrica", "Bottom-up", "Três pontos", "Opinião especializada", "Cotação"]


def _num_texto(v: Decimal | None) -> str:
    return "" if v is None else format(v.normalize(), "f")


def carregar_orcamento(projeto: Projeto) -> list[LinhaOrcamento]:
    return [
        LinhaOrcamento(edt=c.edt, categoria=c.categoria, tecnica=c.tecnica, custo_base=_num_texto(c.custo_base),
                       reserva_pct=_num_texto(c.reserva_pct), premissa=c.premissa, risco=c.risco, id=str(c.id))
        for c in projeto.linhas_custo.all()
    ]


def ler_orcamento_do_formulario(dados) -> list[LinhaOrcamento]:
    try:
        n = min(int(dados.get("n", "0")), MAX_LINHAS_ORCAMENTO)
    except ValueError:
        n = 0
    linhas = []
    for i in range(n):
        p = f"o-{i}-"
        if p + "edt" not in dados:
            continue
        valores = {c: (dados.get(p + c) or "").strip()[:lim] for c, lim in LIMITES_ORCAMENTO.items()}
        linhas.append(LinhaOrcamento(id=(dados.get(p + "id") or "")[:36], **valores))
    return linhas


@dataclass
class LinhaCalculada:
    linha: LinhaOrcamento
    base: float | None
    reserva: float | None
    total: float | None
    total_reporte: float | None
    atividade: Atividade | None
    custo_cronograma: float | None
    diferenca: float | None
    erros: list[str]
    avisos: list[str]


def calcular_orcamento(projeto: Projeto, linhas: list[LinhaOrcamento]) -> tuple[list[LinhaCalculada], dict]:
    """As colunas de cálculo da aba 03: reserva, total, actividade, custo no cronograma, diferença e total em reporte."""
    por_edt = {a.edt: a for a in projeto.atividades.all()}
    taxa = taxa_reporte(projeto)
    resultado: list[LinhaCalculada] = []
    vistos: dict[str, int] = {}
    for l in linhas:
        erros, avisos = [], []
        base = ler_numero(l.custo_base)
        if base == "invalido" or (isinstance(base, float) and base < 0):
            erros.append("Custo base deve ser um número ≥ 0")
            base = None
        elif base is None and (l.edt or l.categoria):
            erros.append("Falta o custo base")
        pct = ler_numero(l.reserva_pct)
        if pct == "invalido" or (isinstance(pct, float) and not 0 <= pct <= 100):
            erros.append("Reserva % deve estar entre 0 e 100")
            pct = None
        atividade = por_edt.get(normalizar_edt(l.edt)) if l.edt else None
        if l.edt and atividade is None:
            avisos.append("⚠ EDT não encontrado no cronograma")
        if atividade is not None and atividade.calc_tipo == "RESUMO":
            avisos.append("Tarefa-resumo: não duplique custos das tarefas filhas")
        if atividade is not None:
            vistos[atividade.edt] = vistos.get(atividade.edt, 0) + 1
        reserva = base * (pct or 0) / 100 if isinstance(base, float) else None
        total = base + reserva if isinstance(base, float) else None
        custo_crono = float(atividade.calc_custo) if atividade is not None and atividade.calc_custo is not None else None
        resultado.append(LinhaCalculada(
            linha=l, base=base if isinstance(base, float) else None, reserva=reserva, total=total,
            total_reporte=total * float(taxa) if total is not None and taxa is not None else None,
            atividade=atividade, custo_cronograma=custo_crono,
            diferenca=base - custo_crono if isinstance(base, float) and custo_crono is not None else None,
            erros=erros, avisos=avisos,
        ))
    soma = lambda campo: sum(getattr(r, campo) or 0 for r in resultado)  # noqa: E731
    totais = {"base": soma("base"), "reserva": soma("reserva"), "total": soma("total"),
              "total_reporte": soma("total_reporte") if taxa is not None else None, "taxa": taxa,
              "custo_cronograma": float(sum((a.calc_custo or 0) for a in por_edt.values() if a.calc_tipo != "RESUMO")),
              "repetidos": sorted(e for e, k in vistos.items() if k > 1)}
    totais["diferenca"] = totais["base"] - totais["custo_cronograma"]
    return resultado, totais


def guardar_orcamento(projeto: Projeto, linhas: list[LinhaOrcamento]) -> tuple[bool, list[LinhaCalculada], dict]:
    vazias = lambda l: not any((l.edt, l.categoria, l.tecnica, l.custo_base, l.reserva_pct, l.premissa, l.risco))  # noqa: E731
    linhas = [l for l in linhas if not vazias(l)]
    calc, totais = calcular_orcamento(projeto, linhas)
    if any(r.erros for r in calc):
        return False, calc, totais
    with transaction.atomic():
        projeto.linhas_custo.all().delete()
        LinhaCusto.objects.bulk_create([
            LinhaCusto(
                projeto=projeto, ordem=i, edt=normalizar_edt(r.linha.edt) if r.linha.edt else "",
                atividade=r.atividade, categoria=r.linha.categoria, tecnica=r.linha.tecnica,
                custo_base=Decimal(str(r.base or 0)), reserva_pct=_decimal(r.linha.reserva_pct),
                premissa=r.linha.premissa, risco=r.linha.risco,
            )
            for i, r in enumerate(calc)
        ])
    linhas = carregar_orcamento(projeto)
    calc, totais = calcular_orcamento(projeto, linhas)
    return True, calc, totais


def _decimal(v: str) -> Decimal:
    n = ler_numero(v)
    try:
        return Decimal(str(round(n, 2))) if isinstance(n, float) else Decimal(0)
    except InvalidOperation:
        return Decimal(0)


# ── Linha de base ──

def _folha(a: Atividade) -> bool:
    return a.calc_tipo in ("ATIVIDADE", "MARCO")


def gravar_linha_base(projeto: Projeto, utilizador, motivo: str, aprovado_por: str) -> LinhaBase:
    """Fotografa o cronograma gravado (datas, custos, peso físico) e a distribuição mensal; passa a ser a activa."""
    atividades = atividades_ordenadas(projeto)
    folhas = [a for a in atividades if _folha(a)]
    peso_total = sum(float(a.calc_duracao or 0) for a in folhas)
    calendario, _ = contexto_calculo(projeto)
    celulas, _ = distribuir_por_mes(
        [ItemDistribuicao(k, a.calc_inicio, a.calc_termino, None if a.calc_duracao is None else float(a.calc_duracao),
                          float(a.calc_custo or 0))
         for k, a in enumerate(folhas)],
        calendario,
    )
    inicios = [a.calc_inicio for a in atividades if a.calc_inicio]
    terminos = [a.calc_termino for a in atividades if a.calc_termino]
    with transaction.atomic():
        versao = (projeto.linhas_base.select_for_update().aggregate(m=Max("versao"))["m"] or 0) + 1
        projeto.linhas_base.update(ativa=False)
        lb = LinhaBase.objects.create(
            projeto=projeto, versao=versao, motivo=motivo.strip()[:2000], aprovado_por=aprovado_por.strip()[:200],
            aprovado_em=timezone.now(), ativa=True, criado_por=utilizador,
            data_inicio=min(inicios, default=None), data_termino=max(terminos, default=None),
            custo_total=sum((a.calc_custo or Decimal(0)) for a in folhas),
        )
        LinhaBaseItem.objects.bulk_create([
            LinhaBaseItem(
                linha_base=lb, atividade=a, edt=a.edt, nome=a.nome, tipo=a.calc_tipo or "ATIVIDADE",
                duracao=a.calc_duracao, inicio=a.calc_inicio, termino=a.calc_termino, custo=a.calc_custo,
                peso_fisico=Decimal(str(round(float(a.calc_duracao or 0) / peso_total, 6))) if _folha(a) and peso_total else None,
            )
            for a in atividades
        ])
        DistribuicaoMensal.objects.bulk_create([
            DistribuicaoMensal(linha_base=lb, atividade=folhas[c.id], edt=folhas[c.id].edt, mes=c.mes,
                               fisico_pct=Decimal(str(round(c.fisico_pct, 6))), financeiro=Decimal(str(round(c.financeiro, 4))))
            for c in celulas
        ])
    return lb


def activar_linha_base(projeto: Projeto, lb: LinhaBase) -> None:
    with transaction.atomic():
        projeto.linhas_base.update(ativa=False)
        LinhaBase.objects.filter(id=lb.id).update(ativa=True)


def _dias(a: date | None, b: date | None) -> int | None:
    return (a - b).days if a and b else None


@dataclass
class Comparacao:
    edt: str
    nome: str
    tipo: str
    item: LinhaBaseItem | None
    atual: Atividade | None
    desvio_inicio: int | None
    desvio_termino: int | None
    variacao_custo: float | None

    @property
    def situacao(self) -> str:
        if self.item is None:
            return "Nova (fora da linha de base)"
        if self.atual is None:
            return "Removida do cronograma"
        if (self.desvio_termino or 0) > 0:
            return "Atrasada"
        if (self.desvio_termino or 0) < 0:
            return "Adiantada"
        return "No prazo"


def comparar(projeto: Projeto, lb: LinhaBase) -> tuple[list[Comparacao], dict]:
    """Linha de base × cronograma actual, tarefa a tarefa (ligação pela tarefa; se apagada e recriada, pelo EDT)."""
    atuais = atividades_ordenadas(projeto)
    por_id = {a.id: a for a in atuais}
    por_edt = {a.edt: a for a in atuais}
    usados: set = set()
    linhas: list[Comparacao] = []
    for it in lb.itens.all():
        a = por_id.get(it.atividade_id) or por_edt.get(it.edt)
        if a is not None and a.id in usados:
            a = None
        if a is not None:
            usados.add(a.id)
        custo_atual = float(a.calc_custo) if a is not None and a.calc_custo is not None else None
        linhas.append(Comparacao(
            edt=a.edt if a is not None else it.edt, nome=a.nome if a is not None else it.nome, tipo=it.tipo, item=it,
            atual=a, desvio_inicio=_dias(a.calc_inicio, it.inicio) if a is not None else None,
            desvio_termino=_dias(a.calc_termino, it.termino) if a is not None else None,
            variacao_custo=custo_atual - float(it.custo) if custo_atual is not None and it.custo is not None else None,
        ))
    for a in atuais:
        if a.id not in usados:
            linhas.append(Comparacao(a.edt, a.nome, a.calc_tipo or "ATIVIDADE", None, a, None, None, None))
    linhas.sort(key=lambda c: chave_edt(c.edt) if all(p.isdigit() for p in c.edt.split(".")) else (10**9,))
    folhas_atuais = [a for a in atuais if _folha(a)]
    terminos = [a.calc_termino for a in atuais if a.calc_termino]
    termino_atual = max(terminos, default=None)
    custo_atual = float(sum((a.calc_custo or Decimal(0)) for a in folhas_atuais))
    resumo = {
        "termino_atual": termino_atual,
        "desvio_termino": _dias(termino_atual, lb.data_termino),
        "custo_atual": custo_atual,
        "variacao_custo": custo_atual - float(lb.custo_total),
        "atrasadas": sum(1 for c in linhas if c.situacao == "Atrasada" and c.tipo != "RESUMO"),
        "novas": sum(1 for c in linhas if c.item is None),
        "removidas": sum(1 for c in linhas if c.atual is None),
    }
    return linhas, resumo


def meses_linha_base(lb: LinhaBase) -> list[dict]:
    """Planeado por mês (físico e financeiro, com acumulados) — a curva S da linha de base."""
    agregado: dict[date, list[float]] = {}
    for mes, fis, fin in lb.distribuicao.values_list("mes", "fisico_pct", "financeiro"):
        a = agregado.setdefault(mes, [0.0, 0.0])
        a[0] += float(fis)
        a[1] += float(fin)
    if not agregado:
        return []
    meses, fis_acum, fin_acum = [], 0.0, 0.0
    m, ultimo = min(agregado), max(agregado)
    while m <= ultimo:
        fis, fin = agregado.get(m, (0.0, 0.0))
        fis_acum += fis
        fin_acum += fin
        meses.append({"mes": m, "fisico": fis, "fisico_acum": fis_acum, "financeiro": fin, "financeiro_acum": fin_acum})
        m = date(m.year + 1, 1, 1) if m.month == 12 else date(m.year, m.month + 1, 1)
    return meses
