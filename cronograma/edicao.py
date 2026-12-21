"""Operações de edição da tabela do cronograma (sem acesso à base de dados).

As linhas estão pela ordem do EDT; o ID de exibição nunca muda, por isso
as predecessoras continuam válidas quando o EDT é renumerado.
"""

from dataclasses import replace

from calc import escrever_predecessoras, ler_predecessoras

from .linhas import Linha


def novo_id(linhas: list[Linha]) -> int:
    return max((l.id_exibicao for l in linhas), default=0) + 1


def _seg(edt: str) -> list[str]:
    return edt.strip().split(".")


def _na_subarvore(edt: str, raiz: str) -> bool:
    return edt == raiz or edt.startswith(raiz + ".")


def _fim_subarvore(linhas: list[Linha], i: int) -> int:
    """Índice a seguir à última descendente da linha i."""
    raiz = linhas[i].edt.strip()
    j = i + 1
    while j < len(linhas) and _na_subarvore(linhas[j].edt.strip(), raiz):
        j += 1
    return j


def _int(s: str) -> int | None:
    return int(s) if s.isdigit() else None


def _deslocar(linhas: list[Linha], pai: list[str], nivel: int, desde: int, delta: int) -> list[Linha]:
    """Soma delta ao segmento ``nivel`` das linhas sob o prefixo ``pai`` cujo segmento é >= ``desde``."""
    out = []
    for l in linhas:
        s = _seg(l.edt)
        n = _int(s[nivel]) if len(s) > nivel else None
        if n is None or s[:nivel] != pai or n < desde:
            out.append(l)
            continue
        s[nivel] = str(n + delta)
        out.append(replace(l, edt=".".join(s)))
    return out


def adicionar_no_fim(linhas: list[Linha]) -> list[Linha]:
    topo = [n for n in (_int(_seg(l.edt)[0]) for l in linhas) if n is not None]
    return [*linhas, Linha(novo_id(linhas), str(max(topo, default=0) + 1))]


def inserir_abaixo(linhas: list[Linha], i: int) -> list[Linha]:
    """Insere uma tarefa irmã a seguir à linha i (e às suas subtarefas), renumerando as seguintes."""
    s = _seg(linhas[i].edt)
    nivel = len(s) - 1
    n = _int(s[nivel])
    if n is None:
        return adicionar_no_fim(linhas)
    pai = s[:nivel]
    fim = _fim_subarvore(linhas, i)
    depois = _deslocar(linhas[fim:], pai, nivel, n + 1, 1)
    return [*linhas[:fim], Linha(novo_id(linhas), ".".join([*pai, str(n + 1)])), *depois]


def adicionar_subtarefa(linhas: list[Linha], i: int) -> list[Linha]:
    """Acrescenta uma subtarefa como último filho da linha i."""
    raiz = linhas[i].edt.strip()
    nivel = len(_seg(raiz))
    fim = _fim_subarvore(linhas, i)
    filhos = [_int(s[nivel]) or 0 for s in (_seg(l.edt) for l in linhas[i + 1:fim]) if len(s) == nivel + 1]
    edt = f"{raiz}.{max(filhos, default=0) + 1}"
    return [*linhas[:fim], Linha(novo_id(linhas), edt), *linhas[fim:]]


def apagar_linha(linhas: list[Linha], i: int) -> list[Linha]:
    """Apaga a linha i e as subtarefas, renumera as irmãs seguintes e limpa as predecessoras que apontavam para elas."""
    s = _seg(linhas[i].edt)
    nivel = len(s) - 1
    n = _int(s[nivel])
    fim = _fim_subarvore(linhas, i)
    apagados = {l.id_exibicao for l in linhas[i:fim]}
    resto = [*linhas[:i], *linhas[fim:]]
    if n is not None:
        resto = [*resto[:i], *_deslocar(resto[i:], s[:nivel], nivel, n + 1, -1)]
    out = []
    for l in resto:
        p = ler_predecessoras(l.predecessoras)
        if p.ok and any(d.predecessora in apagados for d in p.valor):
            l = replace(l, predecessoras=escrever_predecessoras([d for d in p.valor if d.predecessora not in apagados]))
        out.append(l)
    return out


def avancar_nivel(linhas: list[Linha], i: int) -> list[Linha]:
    """Desce a linha i (e subtarefas) um nível: passa a ser filha da irmã anterior."""
    s = _seg(linhas[i].edt)
    nivel = len(s) - 1
    n = _int(s[nivel])
    if n is None or n <= 1:
        return linhas
    pai = s[:nivel]
    irma = ".".join([*pai, str(n - 1)])
    if not any(l.edt.strip() == irma for l in linhas):
        return linhas
    filhos = [_int(_seg(l.edt)[nivel + 1]) or 0 for l in linhas
              if len(_seg(l.edt)) == nivel + 2 and _na_subarvore(l.edt.strip(), irma)]
    nova_raiz = f"{irma}.{max(filhos, default=0) + 1}"
    raiz = linhas[i].edt.strip()
    fim = _fim_subarvore(linhas, i)
    movidas = [replace(l, edt=nova_raiz + l.edt.strip()[len(raiz):]) for l in linhas[i:fim]]
    return [*linhas[:i], *movidas, *_deslocar(linhas[fim:], pai, nivel, n + 1, -1)]


def recuar_nivel(linhas: list[Linha], i: int) -> list[Linha]:
    """Sobe a linha i (e subtarefas) um nível: passa a ser a irmã seguinte do pai."""
    s = _seg(linhas[i].edt)
    if len(s) < 2:
        return linhas
    nivel = len(s) - 1
    n = _int(s[nivel])
    pai_edt = ".".join(s[:nivel])
    if n is None or not any(l.edt.strip() == pai_edt for l in linhas):
        return linhas
    raiz = linhas[i].edt.strip()
    fim = _fim_subarvore(linhas, i)
    movidas = linhas[i:fim]
    resto = [*linhas[:i], *linhas[fim:]]
    resto = [*resto[:i], *_deslocar(resto[i:], s[:nivel], nivel, n + 1, -1)]
    sp = _seg(pai_edt)
    nivel_pai = len(sp) - 1
    np_ = int(sp[nivel_pai])
    i_pai = next(k for k, l in enumerate(resto) if l.edt.strip() == pai_edt)
    fim_pai = _fim_subarvore(resto, i_pai)
    nova_raiz = ".".join([*sp[:nivel_pai], str(np_ + 1)])
    depois = _deslocar(resto[fim_pai:], sp[:nivel_pai], nivel_pai, np_ + 1, 1)
    novas = [replace(l, edt=nova_raiz + l.edt.strip()[len(raiz):]) for l in movidas]
    return [*resto[:fim_pai], *novas, *depois]
