LETRA_METODOLOGIA = {"PREDITIVA": "P", "SCRUM": "S", "KANBAN": "K", "HIBRIDA": "H"}


def situacao(valor: float | None, meta: float, limite: float, sentido: str, aplicavel: bool = True) -> str:
    """Situação de um indicador (Painel de Controle, coluna H).

    ↑ OK se valor ≥ meta, Crítico se valor ≤ limite, senão Atenção; ↓ ao contrário.
    """
    if not aplicavel:
        return "n.a."
    if valor is None or valor != valor:  # NaN
        return "Sem dados"
    if sentido == "MAIOR_MELHOR":
        if valor >= meta:
            return "OK"
        return "Crítico" if valor <= limite else "Atenção"
    if valor <= meta:
        return "OK"
    return "Crítico" if valor >= limite else "Atenção"


def aplica_a(metodologias: str, letra: str) -> bool:
    return letra in metodologias
