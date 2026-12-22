"""Ecrãs da EAP e dicionário (02b/02d), do orçamento (03 Custos) e da linha de base."""

import re

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from contas.acesso import projeto_com_permissao
from contas.permissoes import pode
from projetos.models import Projeto

from . import evm as evm_servico
from . import painel as painel_servico
from . import planeamento
from .excel_planeamento import ler_custos, ler_dicionario
from .exportar import exportar
from .models import Atividade, LinhaBase
from .planeamento import LinhaOrcamento

TAMANHO_MAXIMO = 8 * 1024 * 1024


def _acesso(request, projeto_id):
    projeto, papeis = projeto_com_permissao(request.user, projeto_id, "ver_projeto")
    return projeto, pode("editar_projeto", request.user.papel_org, papeis)


def _ficheiro_valido(ficheiro) -> str:
    if not ficheiro or ficheiro.size == 0:
        return "Escolha um ficheiro Excel (.xlsx)."
    if ficheiro.size > TAMANHO_MAXIMO:
        return "O ficheiro tem mais de 8 MB."
    if not re.search(r"\.(xlsx|xlsm)$", ficheiro.name, re.IGNORECASE):
        return "Use um ficheiro .xlsx ou .xlsm (o formato antigo .xls não é suportado)."
    return ""


# ── EAP e dicionário ──

def eap(request, projeto_id):
    projeto, pode_editar = _acesso(request, projeto_id)
    nos, raizes, resumo = planeamento.eap(projeto)
    return render(request, "cronograma/eap.html", {
        "projeto": projeto, "pode_editar": pode_editar, "nos": nos, "raizes": raizes, "resumo": resumo, "aba": "eap",
    })


def dicionario(request, projeto_id, atividade_id):
    projeto, pode_editar = _acesso(request, projeto_id)
    atividade = get_object_or_404(Atividade, id=atividade_id, projeto=projeto)
    d = getattr(atividade, "dicionario", None)
    if request.method == "POST":
        if not pode_editar:
            return HttpResponseForbidden("Sem permissão para editar o dicionário da EAP.")
        planeamento.gravar_dicionario(atividade, {c: request.POST.get(c, "") for c in planeamento.CAMPOS_DICIONARIO})
        messages.success(request, f"Dicionário de {atividade.edt} {atividade.nome} guardado.")
        return redirect(reverse("projetos:eap", args=[projeto.id]) + f"#eap-{atividade.edt}")
    return render(request, "cronograma/dicionario.html", {
        "projeto": projeto, "pode_editar": pode_editar, "a": atividade, "d": d, "aba": "eap",
        "classificacao": planeamento.classificacao(atividade), "estados": planeamento.ESTADOS_DICIONARIO,
    })


@require_POST
def importar_dicionario(request, projeto_id):
    projeto, pode_editar = _acesso(request, projeto_id)
    if not pode_editar:
        return HttpResponseForbidden("Sem permissão para editar o dicionário da EAP.")
    ficheiro = request.FILES.get("ficheiro")
    erro = _ficheiro_valido(ficheiro)
    r = None if erro else ler_dicionario(ficheiro)
    if r is not None and not r.ok:
        erro = r.erro
    if erro:
        messages.error(request, erro)
    else:
        gravadas, em_falta = planeamento.importar_dicionario(projeto, r.linhas)
        texto = f'Dicionário importado da folha "{r.folha}": {gravadas} pacotes actualizados.'
        if em_falta:
            texto += " Códigos sem tarefa no cronograma: " + ", ".join(e or "(vazio)" for e in em_falta[:10])
            texto += "…" if len(em_falta) > 10 else "."
        messages.success(request, texto)
    return redirect("projetos:eap", projeto.id)


# ── Orçamento ──

def _resposta_custos(request, projeto, pode_editar, linhas, estado):
    calc, totais = planeamento.calcular_orcamento(projeto, linhas)
    return render(request, "cronograma/custos.html", {
        "projeto": projeto, "pode_editar": pode_editar, "calc": calc, "totais": totais, "n": len(linhas),
        "estado": estado, "categorias": planeamento.CATEGORIAS, "tecnicas": planeamento.TECNICAS, "aba": "custos",
        "edts": [(a.edt, a.nome) for a in planeamento.atividades_ordenadas(projeto)],
    })


def custos(request, projeto_id):
    projeto, pode_editar = _acesso(request, projeto_id)
    estado = {"sujo": False, "mensagem": "", "ok": True, "importado": False}
    if request.method != "POST":
        return _resposta_custos(request, projeto, pode_editar, planeamento.carregar_orcamento(projeto), estado)
    if not pode_editar:
        return HttpResponseForbidden("Sem permissão para editar o orçamento.")
    linhas = planeamento.ler_orcamento_do_formulario(request.POST)
    acao = request.POST.get("acao", "")
    estado["sujo"] = request.POST.get("sujo") == "1"
    estado["importado"] = request.POST.get("importado") == "1"
    nome, _, indice = acao.partition(":")
    if acao == "adicionar":
        if len(linhas) < planeamento.MAX_LINHAS_ORCAMENTO:
            linhas.append(LinhaOrcamento())
        estado["sujo"] = True
    elif nome == "apagar" and indice.isdigit() and int(indice) < len(linhas):
        del linhas[int(indice)]
        estado["sujo"] = True
    elif acao == "cancelar":
        linhas, estado["sujo"], estado["importado"] = planeamento.carregar_orcamento(projeto), False, False
    elif acao == "guardar":
        ok, calc, _ = planeamento.guardar_orcamento(projeto, linhas)
        if ok:
            estado.update(sujo=False, importado=False, mensagem="Orçamento guardado.")
            linhas = planeamento.carregar_orcamento(projeto)
        else:
            estado.update(ok=False, mensagem="Corrija os erros assinalados antes de guardar.")
            linhas = [r.linha for r in calc]
    return _resposta_custos(request, projeto, pode_editar, linhas, estado)


@require_POST
def importar_custos(request, projeto_id):
    """Lê a folha "03 Custos" e mostra as linhas no ecrã para rever; só substitui o orçamento ao guardar."""
    projeto, pode_editar = _acesso(request, projeto_id)
    if not pode_editar:
        return HttpResponseForbidden("Sem permissão para editar o orçamento.")
    ficheiro = request.FILES.get("ficheiro")
    erro = _ficheiro_valido(ficheiro)
    r = None if erro else ler_custos(ficheiro)
    if r is not None and not r.ok:
        erro = r.erro
    if erro:
        estado = {"sujo": False, "mensagem": erro, "ok": False, "importado": False}
        return _resposta_custos(request, projeto, True, planeamento.carregar_orcamento(projeto), estado)
    linhas = [LinhaOrcamento(**{c: v[: planeamento.LIMITES_ORCAMENTO[c]] for c, v in l.items()
                                if c in planeamento.LIMITES_ORCAMENTO})
              for l in r.linhas[: planeamento.MAX_LINHAS_ORCAMENTO]]
    estado = {"sujo": True, "importado": True, "ok": True,
              "mensagem": f'{len(linhas)} linhas lidas da folha "{r.folha}". Reveja e carregue em “Guardar orçamento” '
                          "para substituir o orçamento actual."}
    return _resposta_custos(request, projeto, True, linhas, estado)


# ── Linha de base ──

def linha_base(request, projeto_id):
    projeto, pode_editar = _acesso(request, projeto_id)
    if request.method == "POST":
        if not pode_editar:
            return HttpResponseForbidden("Sem permissão para gravar a linha de base.")
        acao = request.POST.get("acao", "")
        if acao == "gravar":
            aprovado_por = request.POST.get("aprovado_por", "").strip()
            if not projeto.atividades.exists():
                messages.error(request, "Grave primeiro o cronograma: a linha de base é uma fotografia dele.")
            elif not aprovado_por:
                messages.error(request, "Indique quem aprovou a linha de base.")
            else:
                lb = planeamento.gravar_linha_base(projeto, request.user, request.POST.get("motivo", ""), aprovado_por)
                messages.success(request, f"Linha de base v{lb.versao} gravada e activa.")
        elif acao.startswith("activar:"):
            lb = projeto.linhas_base.filter(id=acao.partition(":")[2]).first() if len(acao) == 44 else None
            if lb is None:
                raise Http404
            planeamento.activar_linha_base(projeto, lb)
            messages.success(request, f"Linha de base v{lb.versao} passou a ser a activa.")
        return redirect("projetos:linha_base", projeto.id)

    versoes = list(projeto.linhas_base.all())
    escolhida: LinhaBase | None = None
    if v := request.GET.get("versao", ""):
        escolhida = next((lb for lb in versoes if str(lb.versao) == v), None)
    escolhida = escolhida or next((lb for lb in versoes if lb.ativa), None) or (versoes[0] if versoes else None)
    ctx = {"projeto": projeto, "pode_editar": pode_editar, "versoes": versoes, "lb": escolhida, "aba": "linha_base",
           "proxima": (versoes[0].versao + 1) if versoes else 1, "tem_cronograma": projeto.atividades.exists()}
    if escolhida:
        ctx["comparacao"], ctx["resumo"] = planeamento.comparar(projeto, escolhida)
        ctx["meses"] = planeamento.meses_linha_base(escolhida)
    return render(request, "cronograma/linha_base.html", ctx)


# ── Controlo EVM ──

def evm(request, projeto_id):
    projeto, papeis = projeto_com_permissao(request.user, projeto_id, "ver_projeto")
    pode_registar = pode("registar_evm", request.user.papel_org, papeis)
    lb = evm_servico.linha_base_activa(projeto)
    ctx = {"projeto": projeto, "pode_editar": pode_registar, "lb": lb, "aba": "evm",
           "metodos": Projeto._meta.get_field("metodo_ev").choices}
    if lb is None:
        return render(request, "cronograma/evm.html", ctx)
    lista = evm_servico.periodos(projeto, lb)
    estado = {"mensagem": "", "ok": True}
    if request.method == "POST":
        if not pode_registar:
            return HttpResponseForbidden("Sem permissão para registar o EVM.")
        evm_servico.ler_formulario(request.POST, lista)
        metodo = request.POST.get("metodo_ev")
        if metodo in dict(ctx["metodos"]) and metodo != projeto.metodo_ev:
            projeto.metodo_ev = metodo
            projeto.save(update_fields=["metodo_ev"])
        evm_servico.calcular(projeto, lb, lista)
        if request.POST.get("acao") == "guardar":
            if evm_servico.guardar(projeto, lista):
                estado["mensagem"] = "Medições guardadas."
            else:
                estado.update(ok=False, mensagem="Corrija os números assinalados antes de guardar.")
    lista, ultimo = evm_servico.calcular(projeto, lb, lista)
    ctx.update(periodos=lista, ultimo=ultimo, estado=estado, bac=float(lb.custo_total),
               avanco_cronograma=evm_servico.avanco_do_cronograma(projeto, lb),
               grafico=evm_servico.curva_s(lista, float(lb.custo_total)),
               pendentes=[p.numero for p in lista if p.calc and not p.calc.valido and p.calc.validacao != "Sem registro"])
    return render(request, "cronograma/evm.html", ctx)


# ── Painel de controlo e alertas ──

def painel(request, projeto_id):
    projeto, papeis = projeto_com_permissao(request.user, projeto_id, "ver_projeto")
    pode_configurar = pode("configurar_alertas", request.user.papel_org, papeis)
    erros: list[str] = []
    if request.method == "POST":
        if not pode_configurar:
            return HttpResponseForbidden("Sem permissão para configurar os alertas.")
        acao = request.POST.get("acao")
        if acao == "guardar":
            erros = painel_servico.guardar_configuracao(projeto, request.POST, painel_servico.calcular(projeto))
            if not erros:
                messages.success(request, "Configuração do painel guardada.")
                return redirect("projetos:painel", projeto.id)
        elif acao == "enviar":
            r = painel_servico.enviar_alertas(projeto)
            (messages.success if r.enviado else messages.warning)(request, r.texto)
            return redirect("projetos:painel", projeto.id)
    hoje = painel_servico.data_referencia(projeto)
    linhas = painel_servico.calcular(projeto, hoje)
    if erros:  # mostra o que foi escrito, para corrigir
        for l in linhas:
            l._meta_form = request.POST.get(f"i-{l.indicador.codigo}-meta", "")
            l._limite_form = request.POST.get(f"i-{l.indicador.codigo}-limite", "")
            l.meta.alerta_email = request.POST.get(f"i-{l.indicador.codigo}-alerta") == "on"
    assunto, corpo = painel_servico.mensagem(projeto, linhas, hoje)
    return render(request, "cronograma/painel.html", {
        "projeto": projeto, "pode_editar": pode_configurar, "aba": "painel", "linhas": linhas, "hoje": hoje,
        "disparados": [l for l in linhas if l.disparado], "erros": erros,
        "membros": projeto.membros.select_related("utilizador").order_by("utilizador__nome"),
        "destinatarios": painel_servico.destinatarios(projeto), "assunto": assunto, "corpo": corpo,
        "historico": projeto.alertas.select_related("indicador").order_by("-data", "indicador__codigo")[:30],
        "email_configurado": settings.EMAIL_CONFIGURADO,
        "dados": request.POST if erros else None,
    })


# ── Dashboard ──

# Os quatro indicadores principais por metodologia, como a linha 12 da aba Dashboard do template.
PRINCIPAIS = {
    "PREDITIVA": ["CPI", "SPI", "AVANCO_VS_PLANO", "VAC_PCT"],
    "SCRUM": ["VELOCIDADE", "PREVISIBILIDADE", "BURNUP", "SPRINTS_ADICIONAIS"],
    "KANBAN": ["THROUGHPUT", "LEAD_TIME", "CYCLE_TIME", "WIP"],
    "HIBRIDA": ["CPI", "SPI", "VELOCIDADE", "THROUGHPUT"],
}


def dashboard(request, projeto_id):
    projeto, _ = projeto_com_permissao(request.user, projeto_id, "ver_projeto")
    hoje = painel_servico.data_referencia(projeto)
    linhas = painel_servico.calcular(projeto, hoje)
    por_codigo = {l.indicador.codigo: l for l in linhas}
    ctx = {
        "projeto": projeto, "aba": "dashboard", "hoje": hoje,
        "principais": [por_codigo[c] for c in PRINCIPAIS.get(projeto.metodologia, PRINCIPAIS["PREDITIVA"])
                       if c in por_codigo],
        "disparados": [l for l in linhas if l.disparado],
        "outros": [l for l in linhas if l.aplica and l.valor is not None
                   and l.indicador.codigo not in PRINCIPAIS.get(projeto.metodologia, [])],
        "agil": projeto.metodologia in ("SCRUM", "KANBAN"),
    }
    lb = evm_servico.linha_base_activa(projeto)
    if lb is not None:
        lista, ultimo = evm_servico.calcular(projeto, lb, evm_servico.periodos(projeto, lb))
        ctx.update(lb=lb, ultimo=ultimo, grafico=evm_servico.curva_s(lista, float(lb.custo_total)),
                   indices=evm_servico.curva_indices(lista))
    atividades = list(projeto.atividades.all())
    folhas = [a for a in atividades if a.calc_tipo in ("ATIVIDADE", "MARCO")]
    if atividades:
        terminos = [a.calc_termino for a in atividades if a.calc_termino]
        inicios = [a.calc_inicio for a in atividades if a.calc_inicio]
        ctx["cronograma"] = {
            "tarefas": len(folhas), "concluidas": sum(1 for a in folhas if a.pct_concluido >= 100),
            "inicio": min(inicios, default=None), "termino": max(terminos, default=None),
            "criticas": sum(1 for a in folhas if a.calc_folga == 0),
        }
    return render(request, "cronograma/dashboard.html", ctx)


def exportar_excel(request, projeto_id):
    projeto, _ = projeto_com_permissao(request.user, projeto_id, "ver_projeto")
    nome = re.sub(r"[^\w\- ]+", "", projeto.nome, flags=re.UNICODE).strip().replace(" ", "_")[:60] or "projecto"
    resposta = HttpResponse(exportar(projeto),
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resposta["Content-Disposition"] = f'attachment; filename="{nome}_{timezone.localdate():%Y-%m-%d}.xlsx"'
    return resposta
