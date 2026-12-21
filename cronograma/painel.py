"""Painel de Controle: indicadores do projecto com meta, limite crítico, situação e alertas por e-mail."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import number_format

from calc.indicadores import LETRA_METODOLOGIA, aplica_a, situacao
from projetos.catalogo import FORMATOS
from projetos.models import AlertaEnviado, MetaIndicador, Projeto

from . import evm as evm_servico

NOMES_METODOLOGIA = {"P": "Preditiva", "S": "Scrum", "K": "Kanban", "H": "Híbrida"}
# Indicadores cujos dados vêm de módulos ainda por construir (fase 2).
FASE_2 = {
    "VELOCIDADE": "ágil", "PREVISIBILIDADE": "ágil", "BURNUP": "ágil", "SPRINTS_ADICIONAIS": "ágil",
    "VARIACAO_ESCOPO": "ágil", "THROUGHPUT": "ágil", "LEAD_TIME": "ágil", "CYCLE_TIME": "ágil", "WIP": "ágil",
    "BLOQUEADOS": "ágil", "RISCOS_ALTOS": "riscos",
}
RE_EMAIL = re.compile(r"^[^@\s;,]+@[^@\s;,]+\.[^@\s;,]+$")


@dataclass
class LinhaPainel:
    meta: MetaIndicador
    aplica: bool
    valor: float | None
    situacao: str
    disparado: bool
    nota: str = ""

    @property
    def indicador(self):
        return self.meta.indicador

    @property
    def formato(self) -> str:
        return FORMATOS.get(self.indicador.codigo, "d")

    def formatar(self, v) -> str:
        if v is None:
            return "—"
        v = float(v)
        f = self.formato
        if f == "r":
            return number_format(v, 2)
        if f == "p":
            return number_format(v * 100, 1) + "%"
        if f == "i":
            return number_format(v, 0)
        return number_format(v, 1)

    @property
    def valor_txt(self) -> str:
        return self.formatar(self.valor)

    @property
    def meta_txt(self) -> str:
        return self.formatar(self.meta.meta)

    @property
    def limite_txt(self) -> str:
        return self.formatar(self.meta.limite_critico)

    @property
    def aplica_txt(self) -> str:
        letras = self.indicador.metodologias
        return "Todas" if len(letras) == 4 else ", ".join(NOMES_METODOLOGIA[c] for c in letras)

    @property
    def classe(self) -> str:
        return {"OK": "ok", "Atenção": "atencao", "Crítico": "critico"}.get(self.situacao, "")

    @property
    def meta_form(self) -> str:
        return self.__dict__.get("_meta_form") or self.valor_formulario(self.meta.meta)

    @property
    def limite_form(self) -> str:
        return self.__dict__.get("_limite_form") or self.valor_formulario(self.meta.limite_critico)

    def valor_formulario(self, v) -> str:
        """Percentagens editam-se em % (10 = 10%); o resto como está."""
        if v is None:
            return ""
        n = float(v) * (100 if self.formato == "p" else 1)
        return format(Decimal(str(round(n, 4))).normalize(), "f")


def data_referencia(projeto: Projeto) -> date:
    return projeto.data_referencia or timezone.localdate()


def valores(projeto: Projeto, hoje: date) -> dict[str, float | None]:
    """Valores actuais dos indicadores que a plataforma já consegue medir."""
    v: dict[str, float | None] = {}
    lb = evm_servico.linha_base_activa(projeto)
    if lb is not None:
        lista, ultimo = evm_servico.calcular(projeto, lb, evm_servico.periodos(projeto, lb))
        bac = float(lb.custo_total)
        if ultimo is not None:
            v["CPI"], v["SPI"] = ultimo.cpi, ultimo.spi
            if bac:
                v["AVANCO_VS_PLANO"] = (ultimo.ev - ultimo.pv) / bac
                v["VAC_PCT"] = ultimo.vac / bac if ultimo.vac is not None else None
    atividades = list(projeto.atividades.all())
    if atividades:
        v["MARCOS_ATRASADOS"] = sum(
            1 for a in atividades
            if (a.calc_tipo == "MARCO" or a.marco) and a.calc_termino and a.calc_termino < hoje and a.pct_concluido < 100
        )
        tap = getattr(projeto, "termo_abertura", None)
        terminos = [a.calc_termino for a in atividades if a.calc_termino]
        if tap and tap.data_entrega_comprometida and terminos:
            v["ATRASO_ENTREGA"] = max(0, (max(terminos) - tap.data_entrega_comprometida).days)
    return v


def calcular(projeto: Projeto, hoje: date | None = None) -> list[LinhaPainel]:
    hoje = hoje or data_referencia(projeto)
    letra = LETRA_METODOLOGIA.get(projeto.metodologia, "P")
    vals = valores(projeto, hoje)
    linhas = []
    metas = projeto.metas.select_related("indicador").order_by("indicador__codigo")
    ordem = {c: i for i, c in enumerate(FORMATOS)}
    for m in sorted(metas, key=lambda m: ordem.get(m.indicador_id, 99)):
        ind = m.indicador
        aplica = aplica_a(ind.metodologias, letra)
        valor = vals.get(ind.codigo)
        if m.meta is None or m.limite_critico is None:
            sit = "n.a." if not aplica else ("Sem dados" if valor is None else "Sem meta")
        else:
            sit = situacao(valor, float(m.meta), float(m.limite_critico), ind.sentido, aplica)
        nota = ""
        if aplica and ind.codigo in FASE_2:
            nota = f"Depende do módulo de {FASE_2[ind.codigo]} (fase 2)."
        elif aplica and valor is None and ind.codigo in ("CPI", "SPI", "AVANCO_VS_PLANO", "VAC_PCT"):
            nota = "Registe uma medição EVM válida."
        elif aplica and valor is None and ind.codigo == "ATRASO_ENTREGA":
            nota = "Indique a data de entrega comprometida no TAP."
        linhas.append(LinhaPainel(m, aplica, valor, sit, aplica and m.alerta_email and sit == "Crítico", nota))
    return linhas


# ── Destinatários e envio ──

def emails_extra(texto: str) -> tuple[list[str], list[str]]:
    """Separa por ; , ou mudança de linha. Devolve (válidos, inválidos)."""
    partes = [p.strip() for p in re.split(r"[;,\n]", texto or "") if p.strip()]
    return [p for p in partes if RE_EMAIL.match(p)], [p for p in partes if not RE_EMAIL.match(p)]


def destinatarios(projeto: Projeto) -> list[str]:
    membros = projeto.membros.filter(recebe_alertas=True, utilizador__is_active=True).values_list(
        "utilizador__email", flat=True)
    vistos, lista = set(), []
    for e in [*membros, *emails_extra(projeto.alertas_emails_extra)[0]]:
        if e.lower() not in vistos:
            vistos.add(e.lower())
            lista.append(e)
    return lista


def mensagem(projeto: Projeto, linhas: list[LinhaPainel], hoje: date) -> tuple[str, str]:
    """Assunto e corpo do e-mail, como as células DA_Assunto e DA_Corpo do template."""
    disparados = [l for l in linhas if l.disparado]
    data = hoje.strftime("%d/%m/%Y")
    assunto = f"[Gestão de Projectos] {projeto.nome} — {len(disparados)} alerta(s) — {data}"
    metodologia = projeto.get_metodologia_display()
    corpo = [f"Projecto: {projeto.nome}", f"Metodologia: {metodologia}", f"Data de referência: {data}", ""]
    if not disparados:
        corpo.append("Nenhum indicador crítico nesta data.")
    for l in disparados:
        corpo.append(f"• {l.indicador.nome}: {l.valor_txt} (meta {l.meta_txt}; limite crítico {l.limite_txt})")
    corpo += ["", f"Painel: {settings.PLATAFORMA_URL}{reverse('projetos:painel', args=[projeto.id])}"]
    return assunto, "\n".join(corpo)


@dataclass
class ResultadoEnvio:
    enviado: bool
    texto: str
    alertas: int = 0


def enviar_alertas(projeto: Projeto, hoje: date | None = None) -> ResultadoEnvio:
    """Envia num só e-mail os alertas críticos que ainda não foram enviados nesta data.

    Cada (indicador, data) só é enviado uma vez: o registo em AlertaEnviado impede repetições
    quando o envio diário e o botão do painel correm no mesmo dia.
    """
    hoje = hoje or data_referencia(projeto)
    linhas = calcular(projeto, hoje)
    ja = set(AlertaEnviado.objects.filter(projeto=projeto, data=hoje).values_list("indicador_id", flat=True))
    novos = [l for l in linhas if l.disparado and l.indicador.codigo not in ja]
    if not novos:
        return ResultadoEnvio(False, "Não há alertas críticos por enviar nesta data.")
    para = destinatarios(projeto)
    if not para:
        return ResultadoEnvio(False, "Há alertas críticos, mas nenhum destinatário. Escolha quem recebe os alertas.",
                              len(novos))
    a_enviar = [l if l in novos else LinhaPainel(l.meta, l.aplica, l.valor, l.situacao, False) for l in linhas]
    assunto, corpo = mensagem(projeto, a_enviar, hoje)
    try:
        with transaction.atomic():
            AlertaEnviado.objects.bulk_create([
                AlertaEnviado(projeto=projeto, indicador=l.indicador, data=hoje,
                              valor=None if l.valor is None else Decimal(str(round(l.valor, 4))),
                              situacao=l.situacao, destinatarios="; ".join(para))
                for l in novos
            ])
            send_mail(assunto, corpo, None, para)
    except IntegrityError:  # outro envio registou os mesmos alertas ao mesmo tempo
        return ResultadoEnvio(False, "Estes alertas já foram enviados hoje.")
    return ResultadoEnvio(True, f"{len(novos)} alerta(s) enviados para {', '.join(para)}.", len(novos))


def guardar_configuracao(projeto: Projeto, dados, linhas: list[LinhaPainel]) -> list[str]:
    """Metas, limites, alertas e destinatários. Devolve os erros (nada é gravado se houver erros)."""
    from cronograma.linhas import ler_numero

    erros, novos = [], []
    for l in linhas:
        cod = l.indicador.codigo
        valores = {}
        for campo, rotulo in (("meta", "meta"), ("limite", "limite crítico")):
            n = ler_numero(dados.get(f"i-{cod}-{campo}", ""))
            if n == "invalido":
                erros.append(f"{l.indicador.nome}: {rotulo} inválido.")
                n = None
            if isinstance(n, float) and l.formato == "p":
                n /= 100
            valores[campo] = None if n is None else Decimal(str(round(n, 4)))
        m, lim = valores["meta"], valores["limite"]
        if m is not None and lim is not None:
            mau = (lim > m) if l.indicador.sentido == "MAIOR_MELHOR" else (lim < m)
            if mau:
                erros.append(f"{l.indicador.nome}: o limite crítico tem de ficar do lado pior da meta.")
        novos.append((l.meta, m, lim, dados.get(f"i-{cod}-alerta") == "on"))
    validos, invalidos = emails_extra(dados.get("emails_extra", ""))
    if invalidos:
        erros.append("E-mails inválidos: " + ", ".join(invalidos[:5]) + ".")
    if erros:
        return erros
    with transaction.atomic():
        for meta, m, lim, alerta in novos:
            meta.meta, meta.limite_critico, meta.alerta_email = m, lim, alerta
            meta.save(update_fields=["meta", "limite_critico", "alerta_email"])
        for membro in projeto.membros.all():
            recebe = dados.get(f"m-{membro.id}-alertas") == "on"
            if membro.recebe_alertas != recebe:
                membro.recebe_alertas = recebe
                membro.save(update_fields=["recebe_alertas"])
        projeto.alertas_emails_extra = "; ".join(validos)
        projeto.save(update_fields=["alertas_emails_extra"])
    return []
