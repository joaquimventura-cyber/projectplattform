"""Ecrã do cronograma: tabela editável (linhas e colunas personalizadas), cálculo, Gantt e importação do Excel.

A tabela é um único formulário. Cada botão envia o estado actual da tabela com uma acção
(acrescentar, inserir, apagar, guardar…) e o servidor devolve a tabela actualizada. Com htmx só a
tabela é substituída; sem JavaScript a página inteira é recarregada.
"""

import re
from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import Max
from django.http import HttpResponseForbidden
from django.shortcuts import render
from django.views.decorators.http import require_POST

from calc import normalizar_edt
from contas.acesso import projeto_com_permissao
from contas.permissoes import pode

from . import edicao, gantt, servico
from .excel import ler_ficheiro
from .linhas import Linha, ler_do_formulario
from .models import Atividade, ColunaCronograma, TipoColuna

OPERACOES = {
    "inserir": edicao.inserir_abaixo,
    "sub": edicao.adicionar_subtarefa,
    "recuar": edicao.recuar_nivel,
    "avancar": edicao.avancar_nivel,
    "apagar": edicao.apagar_linha,
}
MAX_COLUNAS = 30
TAMANHO_MAXIMO = 8 * 1024 * 1024


@dataclass
class Estado:
    sujo: bool = False
    importado: bool = False
    mensagem: str = ""
    mensagem_ok: bool = True
    erros: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    painel_colunas: bool = False
    confirmar_coluna: str = ""
    erro_coluna: str = ""


def _opcoes(texto: str) -> list[str]:
    return [o.strip() for o in re.split(r"[;\n]", texto or "") if o.strip()][:50]


def _validar_coluna(nome: str, tipo: str, opcoes: list[str]) -> str:
    if not nome:
        return "Indique o nome da coluna."
    if tipo not in TipoColuna.values:
        return "Tipo de coluna inválido."
    if tipo == TipoColuna.LISTA and not opcoes:
        return "Indique as opções da lista, separadas por ponto e vírgula."
    return ""


def _accao_coluna(projeto, acao: str, dados, linhas: list[Linha], estado: Estado) -> list[Linha]:
    """Criar, editar, mover ou apagar uma coluna personalizada, mantendo as edições por guardar da tabela."""
    estado.painel_colunas = True
    partes = acao.split(":")
    if partes[0] == "coluna-criar":
        nome, tipo = (dados.get("nc-nome") or "").strip()[:60], dados.get("nc-tipo", "TEXTO")
        opcoes = _opcoes(dados.get("nc-opcoes", ""))
        estado.erro_coluna = _validar_coluna(nome, tipo, opcoes)
        if not estado.erro_coluna and projeto.colunas.count() >= MAX_COLUNAS:
            estado.erro_coluna = f"Limite de {MAX_COLUNAS} colunas personalizadas."
        if not estado.erro_coluna:
            ordem = (projeto.colunas.aggregate(m=Max("ordem"))["m"] or 0) + 1
            ColunaCronograma.objects.create(projeto=projeto, nome=nome, tipo=tipo, opcoes=opcoes, ordem=ordem)
        return linhas
    coluna = projeto.colunas.filter(id=partes[1]).first() if len(partes) > 1 else None
    if coluna is None:
        estado.erro_coluna = "Coluna não encontrada."
        return linhas
    cid = str(coluna.id)
    if partes[0] == "coluna-editar":
        nome, tipo = (dados.get(f"c-{cid}-nome") or "").strip()[:60], dados.get(f"c-{cid}-tipo", "TEXTO")
        opcoes = _opcoes(dados.get(f"c-{cid}-opcoes", ""))
        estado.erro_coluna = _validar_coluna(nome, tipo, opcoes)
        if not estado.erro_coluna:
            coluna.nome, coluna.tipo, coluna.opcoes = nome, tipo, opcoes
            coluna.save()
    elif partes[0] == "coluna-mover" and len(partes) == 3:
        cols = list(projeto.colunas.all())
        i = next(k for k, c in enumerate(cols) if c.id == coluna.id)
        j = i + (1 if partes[2] == "1" else -1)
        if 0 <= j < len(cols):
            cols[i], cols[j] = cols[j], cols[i]
            with transaction.atomic():
                for ordem, c in enumerate(cols):
                    ColunaCronograma.objects.filter(id=c.id).update(ordem=ordem)
    elif partes[0] == "coluna-apagar-pedir":
        estado.confirmar_coluna = cid
    elif partes[0] == "coluna-apagar":
        with transaction.atomic():
            coluna.delete()
            # Remove o valor da coluna em todas as tarefas do projecto.
            afetadas = list(Atividade.objects.filter(projeto=projeto, extras__has_key=cid).only("id", "extras"))
            for a in afetadas:
                a.extras.pop(cid, None)
            Atividade.objects.bulk_update(afetadas, ["extras"])
        for l in linhas:
            l.extras.pop(cid, None)
    return linhas


def _contexto(projeto, pode_editar: bool, linhas: list[Linha], calc: dict, colunas, estado: Estado) -> dict:
    com_erro = {e.id_exibicao for e in estado.erros}
    msgs: dict[int, list[str]] = {}
    for e in [*estado.erros, *estado.avisos]:
        if e.id_exibicao is not None:
            msgs.setdefault(e.id_exibicao, []).append(e.mensagem)
    filas = []
    for i, l in enumerate(linhas):
        c = calc.get(l.id_exibicao)
        filas.append({
            "i": i, "l": l, "c": c, "nivel_px": (len(l.edt.split(".")) - 1) * 16,
            "resumo": c is not None and c.tipo == "RESUMO",
            "classe": "com-erro" if l.id_exibicao in com_erro else ("critica" if c and c.critica and not estado.sujo else ""),
            "titulo": "\n".join(msgs.get(l.id_exibicao, [])),
            "extras": [(col, l.extras.get(str(col.id), "")) for col in colunas],
        })
    return {
        "projeto": projeto, "pode_editar": pode_editar, "filas": filas, "n": len(linhas), "colunas": colunas,
        "estado": estado, "tipos_coluna": TipoColuna.choices,
        "gantt": None,
    }


def _responder(request, projeto, pode_editar, linhas, calc, estado, gantt_linhas=None, gantt_calc=None):
    colunas = list(projeto.colunas.all())
    ctx = _contexto(projeto, pode_editar, linhas, calc, colunas, estado)
    if gantt_linhas is None:
        gantt_linhas, gantt_calc, _ = servico.carregar(projeto)
    ctx["gantt"] = gantt.desenhar(gantt_linhas, gantt_calc)
    if request.headers.get("HX-Request"):
        return render(request, "cronograma/_resposta_htmx.html", ctx)
    return render(request, "cronograma/pagina.html", ctx)


def pagina(request, projeto_id):
    projeto, papeis = projeto_com_permissao(request.user, projeto_id, "ver_projeto")
    pode_editar = pode("editar_projeto", request.user.papel_org, papeis)
    linhas_bd, calc, colunas = servico.carregar(projeto)
    estado = Estado()
    if request.method != "POST":
        return _responder(request, projeto, pode_editar, linhas_bd, calc, estado, linhas_bd, calc)
    if not pode_editar:
        return HttpResponseForbidden("Sem permissão para editar o cronograma.")

    dados = request.POST
    acao = dados.get("acao", "")
    linhas = ler_do_formulario(dados, [str(c.id) for c in colunas])
    estado.sujo = dados.get("sujo") == "1"
    estado.importado = dados.get("importado") == "1"
    estado.painel_colunas = dados.get("painel") == "1"
    nome, _, indice = acao.partition(":")

    if acao == "adicionar":
        linhas, estado.sujo = edicao.adicionar_no_fim(linhas), True
    elif nome in OPERACOES and indice.isdigit() and int(indice) < len(linhas):
        linhas, estado.sujo = OPERACOES[nome](linhas, int(indice)), True
    elif acao == "painel":
        estado.painel_colunas = not estado.painel_colunas
    elif acao.startswith("coluna-"):
        linhas = _accao_coluna(projeto, acao, dados, linhas, estado)
    elif acao == "cancelar":
        linhas, estado = linhas_bd, Estado(painel_colunas=estado.painel_colunas)
    elif acao == "guardar":
        ok, estado.erros, estado.avisos = servico.guardar(projeto, linhas)
        estado.mensagem_ok = ok
        if ok:
            estado.mensagem = "Cronograma guardado."
            estado.sujo = estado.importado = False
            linhas, calc, _ = servico.carregar(projeto)
            return _responder(request, projeto, pode_editar, linhas, calc, estado, linhas, calc)
        estado.mensagem = "Corrija os erros assinalados antes de guardar."
    return _responder(request, projeto, pode_editar, linhas, calc, estado)


@require_POST
def importar(request, projeto_id):
    """Lê um Excel com a estrutura do template e mostra as tarefas na tabela para rever antes de guardar."""
    projeto, papeis = projeto_com_permissao(request.user, projeto_id, "ver_projeto")
    if not pode("editar_projeto", request.user.papel_org, papeis):
        return HttpResponseForbidden("Sem permissão para editar o cronograma.")
    linhas_bd, calc, colunas = servico.carregar(projeto)
    estado = Estado(mensagem_ok=False)
    ficheiro = request.FILES.get("ficheiro")
    if not ficheiro or ficheiro.size == 0:
        estado.mensagem = "Escolha um ficheiro Excel (.xlsx)."
    elif ficheiro.size > TAMANHO_MAXIMO:
        estado.mensagem = "O ficheiro tem mais de 8 MB."
    elif not re.search(r"\.(xlsx|xlsm)$", ficheiro.name, re.IGNORECASE):
        estado.mensagem = "Use um ficheiro .xlsx ou .xlsm (o formato antigo .xls não é suportado)."
    else:
        r = ler_ficheiro(ficheiro)
        if not r.ok:
            estado.mensagem = r.erro
        else:
            # Colunas personalizadas: reutiliza as que já existem com o mesmo nome e cria as restantes.
            por_nome = {c.nome.lower(): str(c.id) for c in colunas}
            novas = [c for c in r.colunas if c.nome.lower() not in por_nome][: max(0, MAX_COLUNAS - len(colunas))]
            ordem = max((c.ordem for c in colunas), default=0) + 1
            for k, c in enumerate(novas):
                criada = ColunaCronograma.objects.create(projeto=projeto, nome=c.nome, tipo=c.tipo, ordem=ordem + k)
                por_nome[c.nome.lower()] = str(criada.id)
            # Tarefas com o mesmo EDT continuam a ser a mesma tarefa: mantém dicionário, custos e linha de base.
            id_por_edt = {normalizar_edt(l.edt): l.id for l in linhas_bd}
            for l in r.linhas:
                l.extras = {por_nome[n.lower()]: v for n, v in l.extras.items() if n.lower() in por_nome}
                l.id = id_por_edt.pop(normalizar_edt(l.edt), "")
            partes = [f'{len(r.linhas)} tarefas lidas da folha "{r.folha}".']
            if novas:
                partes.append("Colunas criadas: " + ", ".join(c.nome for c in novas) + ".")
            partes.append("Reveja e carregue em “Guardar e calcular” para substituir o cronograma actual.")
            estado = Estado(sujo=True, importado=True, mensagem=" ".join(partes), mensagem_ok=True,
                            avisos=[servico.Mensagem(None, a) for a in r.avisos])
            return _responder(request, projeto, True, r.linhas, calc, estado, linhas_bd, calc)
    return _responder(request, projeto, True, linhas_bd, calc, estado, linhas_bd, calc)
