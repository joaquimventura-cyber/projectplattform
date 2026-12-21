"""Uma linha do cronograma tal como o ecrã a edita (valores em texto, como num formulário)."""

import re
from dataclasses import dataclass, field

CAMPOS_TEXTO = (
    "edt", "nome", "duracao_dias", "inicio_minimo", "termino_informado", "predecessoras", "recursos", "custo",
    "pct_concluido",
)
LIMITES = {"edt": 50, "nome": 300, "duracao_dias": 10, "inicio_minimo": 10, "termino_informado": 10,
           "predecessoras": 200, "recursos": 300, "custo": 30, "pct_concluido": 10}
MAX_LINHAS = 2000


@dataclass
class Linha:
    id_exibicao: int
    edt: str
    nome: str = ""
    duracao_dias: str = ""
    inicio_minimo: str = ""
    termino_informado: str = ""
    predecessoras: str = ""
    recursos: str = ""
    custo: str = ""
    marco: bool = False
    pct_concluido: str = "0"
    extras: dict[str, str] = field(default_factory=dict)
    id: str = ""  # uuid da atividade gravada ("" = nova)


def ler_numero(v: str) -> float | None | str:
    """Número em formato pt ("1.234,56", "1.000") ou en ("1234.56"); "" → None; inválido → "invalido"."""
    t = re.sub(r"\s", "", v or "")
    if not t:
        return None
    # "1.000" e "1.234.567" (sem vírgula, grupos de 3) são milhares, como se escreve em português.
    if "," in t or re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        normal = t.replace(".", "").replace(",", ".")
    else:
        normal = t
    try:
        n = float(normal)
    except ValueError:
        return "invalido"
    return n if n == n and n not in (float("inf"), float("-inf")) else "invalido"


def ler_do_formulario(dados, colunas_ids: list[str]) -> list[Linha]:
    """Lê as linhas enviadas pelo formulário da tabela (campos l-<i>-<campo>)."""
    try:
        n = min(int(dados.get("n", "0")), MAX_LINHAS)
    except ValueError:
        n = 0
    linhas = []
    for i in range(n):
        p = f"l-{i}-"
        try:
            ident = int(dados.get(p + "id_exibicao", ""))
        except ValueError:
            continue
        valores = {c: (dados.get(p + c) or "").strip()[: LIMITES[c]] for c in CAMPOS_TEXTO}
        extras = {cid: (dados.get(f"{p}x-{cid}") or "").strip()[:500] for cid in colunas_ids}
        linhas.append(Linha(
            id_exibicao=ident, marco=dados.get(p + "marco") == "on",
            extras={k: v for k, v in extras.items() if v}, id=(dados.get(p + "id") or "")[:36], **valores,
        ))
    return linhas
