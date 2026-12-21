from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from contas.acesso import SemPermissao, projeto_com_permissao
from contas.models import Utilizador
from contas.permissoes import pode, ve_todos_os_projetos

from .forms import FormMembro, FormNovoProjeto, FormTap
from .models import EstadoProjeto, Indicador, MembroProjeto, MetaIndicador, PapelProjeto, Projeto, TermoAbertura


def lista(request):
    u = request.user
    qs = Projeto.objects.filter(organizacao_id=u.organizacao_id).exclude(estado=EstadoProjeto.ARQUIVADO)
    if not ve_todos_os_projetos(u.papel_org):
        qs = qs.filter(membros__utilizador=u).distinct()
    projetos = qs.select_related("termo_abertura").order_by("-atualizado_em")
    return render(request, "projetos/lista.html", {"projetos": projetos})


def novo(request):
    form = FormNovoProjeto(request.POST or None)
    if request.method == "POST" and form.is_valid():
        u, d = request.user, form.cleaned_data
        with transaction.atomic():
            p = Projeto.objects.create(
                organizacao_id=u.organizacao_id, nome=d["nome"], metodologia=d["metodologia"],
                moeda_projeto=d["moeda_projeto"], moeda_reporte=d["moeda_reporte"],
                calendario_id=u.organizacao.calendario_padrao_id,
            )
            MembroProjeto.objects.create(projeto=p, utilizador=u, papel=PapelProjeto.GERENTE, recebe_alertas=True)
            TermoAbertura.objects.create(projeto=p, inicio_referencia=d["inicio_referencia"])
            MetaIndicador.objects.bulk_create([
                MetaIndicador(projeto=p, indicador=i, meta=i.meta_padrao, limite_critico=i.limite_padrao,
                              alerta_email=i.alerta_padrao)
                for i in Indicador.objects.all()
            ])
        return redirect("projetos:detalhe", projeto_id=p.id)
    return render(request, "projetos/novo.html", {"form": form})


def detalhe(request, projeto_id):
    projeto, papeis = projeto_com_permissao(request.user, projeto_id, "ver_projeto")
    pode_editar = pode("editar_projeto", request.user.papel_org, papeis)
    tap, _ = TermoAbertura.objects.get_or_create(projeto=projeto)
    form_tap = FormTap(instance=tap, initial={"nome": projeto.nome})
    if request.method == "POST":
        if not pode_editar:
            messages.error(request, SemPermissao.mensagem)
        else:
            form_tap = FormTap(request.POST, instance=tap)
            if form_tap.is_valid():
                with transaction.atomic():
                    form_tap.save()
                    projeto.nome = form_tap.cleaned_data["nome"]
                    projeto.save(update_fields=["nome", "atualizado_em"])
                messages.success(request, "Termo de Abertura guardado.")
                return redirect("projetos:detalhe", projeto_id=projeto.id)
    if not pode_editar:
        for f in form_tap.fields.values():
            f.disabled = True
    return render(request, "projetos/detalhe.html", _contexto_membros(request, projeto, pode_editar) | {
        "form_tap": form_tap, "pode_editar": pode_editar,
    })


def _contexto_membros(request, projeto, pode_editar, form_membro=None):
    membros = projeto.membros.select_related("utilizador").order_by("papel", "criado_em")
    pessoas = Utilizador.objects.filter(organizacao_id=request.user.organizacao_id, is_active=True).order_by("nome")
    gerentes = sum(1 for m in membros if m.papel == PapelProjeto.GERENTE)
    return {
        "projeto": projeto,
        "membros": [(m, pode_editar and not (m.papel == PapelProjeto.GERENTE and gerentes <= 1)) for m in membros],
        "form_membro": form_membro or (FormMembro(pessoas=pessoas) if pode_editar else None),
    }


@require_POST
def adicionar_membro(request, projeto_id):
    try:
        projeto, _ = projeto_com_permissao(request.user, projeto_id, "editar_projeto")
    except SemPermissao:
        messages.error(request, "Sem permissão para gerir os membros deste projecto.")
        return redirect("projetos:detalhe", projeto_id=projeto_id)
    pessoas = Utilizador.objects.filter(organizacao_id=request.user.organizacao_id, is_active=True)
    form = FormMembro(request.POST, pessoas=pessoas)
    if form.is_valid():
        pessoa = pessoas.get(id=form.cleaned_data["utilizador"])
        _, criado = MembroProjeto.objects.get_or_create(
            projeto=projeto, utilizador=pessoa, papel=form.cleaned_data["papel"],
            defaults={"recebe_alertas": form.cleaned_data["recebe_alertas"]},
        )
        if criado:
            messages.success(request, f"{pessoa.nome} adicionado.")
        else:
            messages.error(request, "Esta pessoa já tem este papel no projecto.")
    else:
        messages.error(request, "Escolha uma pessoa e um papel.")
    return redirect(f"/projetos/{projeto.id}/#membros")


@require_POST
def remover_membro(request, projeto_id, membro_id):
    try:
        projeto, _ = projeto_com_permissao(request.user, projeto_id, "editar_projeto")
    except SemPermissao:
        messages.error(request, "Sem permissão para gerir os membros deste projecto.")
        return redirect("projetos:detalhe", projeto_id=projeto_id)
    membro = get_object_or_404(MembroProjeto, id=membro_id, projeto=projeto)
    if membro.papel == PapelProjeto.GERENTE and projeto.membros.filter(papel=PapelProjeto.GERENTE).count() <= 1:
        messages.error(request, "O projecto precisa de pelo menos um gerente.")
    else:
        membro.delete()
        messages.success(request, "Membro removido.")
    return redirect(f"/projetos/{projeto.id}/#membros")
