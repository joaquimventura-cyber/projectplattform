from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .convites import VALIDADE_CONVITE, hash_token, novo_token
from .forms import FormConvite, FormEntrar, FormRegistar, FormSenhaNova
from .models import Calendario, Convite, Organizacao, PapelOrg, Utilizador
from .permissoes import pode_gerir_organizacao


def _destino(request) -> str:
    seguinte = request.POST.get("seguinte") or request.GET.get("seguinte") or ""
    if seguinte and url_has_allowed_host_and_scheme(seguinte, {request.get_host()}, request.is_secure()):
        return seguinte
    return "/projetos/"


def entrar(request):
    if request.user.is_authenticated:
        return redirect("projetos:lista")
    form = FormEntrar(request.POST or None)
    erro = None
    if request.method == "POST" and form.is_valid():
        u = authenticate(request, username=form.cleaned_data["email"], password=form.cleaned_data["senha"])
        if u is None:
            erro = "E-mail ou palavra-passe incorrectos."
        else:
            login(request, u)
            return redirect(_destino(request))
    return render(request, "contas/entrar.html", {"form": form, "erro": erro, "seguinte": request.GET.get("seguinte", "")})


def registar(request):
    if request.user.is_authenticated:
        return redirect("projetos:lista")
    form = FormRegistar(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            org = Organizacao.objects.create(nome=d["organizacao"])
            cal = Calendario.objects.create(organizacao=org, nome="Segunda a sexta")
            org.calendario_padrao = cal
            org.save(update_fields=["calendario_padrao"])
            u = Utilizador.objects.create_user(
                d["email"], d["senha"], organizacao=org, nome=d["nome"], papel_org=PapelOrg.ADMIN
            )
        login(request, u, backend="django.contrib.auth.backends.ModelBackend")
        return redirect("projetos:lista")
    return render(request, "contas/registar.html", {"form": form})


@require_POST
def sair(request):
    logout(request)
    return redirect("entrar")


def aceitar_convite(request, token: str):
    convite = Convite.objects.filter(token_hash=hash_token(token)).select_related("organizacao").first()
    valido = convite is not None and convite.estado(timezone.now()) == "pendente"
    form = FormSenhaNova(request.POST or None)
    erro = None
    if valido and request.method == "POST" and form.is_valid():
        if Utilizador.objects.filter(email=convite.email).exists():
            erro = "Já existe uma conta com este e-mail. Entre com ela."
        else:
            with transaction.atomic():
                # Marca o convite como aceite só se ainda estiver pendente (evita uso duplo em paralelo).
                marcado = Convite.objects.filter(id=convite.id, aceite_em=None, revogado_em=None).update(
                    aceite_em=timezone.now()
                )
                u = None
                if marcado == 1:
                    u = Utilizador.objects.create_user(
                        convite.email, form.cleaned_data["senha"], organizacao=convite.organizacao,
                        nome=form.cleaned_data["nome"], papel_org=convite.papel_org,
                    )
            if u is None:
                erro = "Este convite já foi usado."
            else:
                login(request, u, backend="django.contrib.auth.backends.ModelBackend")
                return redirect("projetos:lista")
    return render(request, "contas/convite.html", {"convite": convite, "valido": valido, "form": form, "erro": erro})


# ── Organização (só administradores) ──

def _admin(request):
    return pode_gerir_organizacao(request.user.papel_org)


def _contar_admins(org_id) -> int:
    return Utilizador.objects.filter(organizacao_id=org_id, papel_org=PapelOrg.ADMIN, is_active=True).count()


def organizacao(request):
    u = request.user
    admin = _admin(request)
    form = FormConvite(request.POST or None) if admin else None
    link = None
    if request.method == "POST":
        if not admin:
            return HttpResponseForbidden("Só o administrador pode convidar pessoas.")
        if form.is_valid():
            email = form.cleaned_data["email"]
            existente = Utilizador.objects.filter(email=email).first()
            if existente:
                form.add_error("email", "Esta pessoa já é membro da organização." if existente.organizacao_id == u.organizacao_id
                               else "Este e-mail já tem conta noutra organização.")
            else:
                token, h = novo_token()
                agora = timezone.now()
                with transaction.atomic():
                    # Um convite novo substitui os pendentes para o mesmo e-mail.
                    Convite.objects.filter(organizacao_id=u.organizacao_id, email=email, aceite_em=None,
                                           revogado_em=None).update(revogado_em=agora)
                    Convite.objects.create(organizacao_id=u.organizacao_id, email=email,
                                           papel_org=form.cleaned_data["papel_org"], token_hash=h,
                                           expira_em=agora + VALIDADE_CONVITE, criado_por=u)
                link = request.build_absolute_uri(f"/convite/{token}/")
                messages.success(request, f"Convite criado para {email}. Envie-lhe o link abaixo (só é mostrado agora).")
                form = FormConvite()
    pessoas = Utilizador.objects.filter(organizacao_id=u.organizacao_id).order_by("nome")
    agora = timezone.now()
    convites = [c for c in Convite.objects.filter(organizacao_id=u.organizacao_id)[:50] if c.estado(agora) == "pendente"]
    return render(request, "contas/organizacao.html", {
        "admin": admin, "form": form, "link": link, "pessoas": pessoas, "convites": convites,
        "papeis": PapelOrg.choices, "organizacao": u.organizacao,
    })


@require_POST
def revogar_convite(request, convite_id):
    if not _admin(request):
        return HttpResponseForbidden()
    Convite.objects.filter(id=convite_id, organizacao_id=request.user.organizacao_id, aceite_em=None,
                           revogado_em=None).update(revogado_em=timezone.now())
    messages.success(request, "Convite revogado.")
    return redirect("organizacao")


@require_POST
def mudar_papel(request, utilizador_id):
    if not _admin(request):
        return HttpResponseForbidden()
    alvo = get_object_or_404(Utilizador, id=utilizador_id, organizacao_id=request.user.organizacao_id)
    novo = request.POST.get("papel_org")
    if novo not in PapelOrg.values:
        messages.error(request, "Papel inválido.")
    elif alvo.papel_org == PapelOrg.ADMIN and novo != PapelOrg.ADMIN and _contar_admins(alvo.organizacao_id) <= 1:
        messages.error(request, "A organização precisa de pelo menos um administrador activo.")
    else:
        alvo.papel_org = novo
        alvo.save(update_fields=["papel_org", "atualizado_em"])
        messages.success(request, f"Papel de {alvo.nome} actualizado.")
    return redirect("organizacao")


@require_POST
def alternar_ativo(request, utilizador_id):
    if not _admin(request):
        return HttpResponseForbidden()
    alvo = get_object_or_404(Utilizador, id=utilizador_id, organizacao_id=request.user.organizacao_id)
    if alvo.id == request.user.id:
        messages.error(request, "Não pode desactivar a sua própria conta.")
    elif alvo.is_active and alvo.papel_org == PapelOrg.ADMIN and _contar_admins(alvo.organizacao_id) <= 1:
        messages.error(request, "A organização precisa de pelo menos um administrador activo.")
    else:
        alvo.is_active = not alvo.is_active
        alvo.save(update_fields=["is_active", "atualizado_em"])
        messages.success(request, f"{alvo.nome} {'reactivado' if alvo.is_active else 'desactivado'}.")
    return redirect("organizacao")
