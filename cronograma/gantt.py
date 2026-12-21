"""Gantt desenhado no servidor (SVG) a partir das datas calculadas e gravadas."""

from datetime import date, timedelta

ALTURA = 26
ROTULOS = 260
TOPO = 30
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def desenhar(linhas, calc) -> dict | None:
    com_datas = [(l, calc[l.id_exibicao]) for l in linhas if l.id_exibicao in calc and calc[l.id_exibicao].inicio
                 and calc[l.id_exibicao].termino]
    if not com_datas:
        return None
    inicio = min(c.inicio for _, c in com_datas)
    fim = max(c.termino for _, c in com_datas) + timedelta(days=1)
    dias = (fim - inicio).days
    px = max(3.0, min(28.0, 900 / dias))
    largura = ROTULOS + dias * px + 20
    altura = TOPO + len(linhas) * ALTURA + 10

    def x(d: date) -> float:
        return round(ROTULOS + (d - inicio).days * px, 1)

    def n(v: float) -> str:
        """Número para atributos SVG: sempre com ponto decimal, independente da língua da página."""
        return f"{v:.1f}"

    meses = []
    m = inicio.replace(day=1)
    while m < fim:
        xm = x(max(m, inicio))
        meses.append({"x": n(xm), "tx": n(xm + 4), "rotulo": f"{MESES[m.month - 1]} {str(m.year)[2:]}"})
        m = date(m.year + 1, 1, 1) if m.month == 12 else date(m.year, m.month + 1, 1)

    barras = []
    for i, l in enumerate(linhas):
        y = TOPO + i * ALTURA
        c = calc.get(l.id_exibicao)
        nivel = len(l.edt.split("."))
        nome = f"{l.edt} {l.nome}"
        b = {"y": y, "ty": y + 17, "tx": 4 + (nivel - 1) * 12, "nome": nome if len(nome) <= 34 else nome[:33] + "…",
             "resumo": c is not None and c.tipo == "RESUMO", "tipo": None}
        if c and c.inicio and c.termino:
            x1, x2 = x(c.inicio), x(c.termino + timedelta(days=1))
            folga = f" · folga {c.folga} d" if c.folga is not None else ""
            larg = max(2.0, x2 - x1)
            b |= {"tipo": c.tipo, "x1": n(x1), "larg": n(larg), "critica": c.critica,
                  "titulo": f"{l.nome}: {c.inicio:%d/%m/%Y} a {c.termino:%d/%m/%Y}{folga}", "y5": y + 5, "y9": y + 9,
                  "marco": f"M{x1} {y + 5} l7 8 l-7 8 l-7 -8 z"}
            try:
                pct = min(100.0, max(0.0, float(l.pct_concluido or 0)))
            except ValueError:
                pct = 0.0
            b["larg_pct"] = n(larg * pct / 100)
        barras.append(b)
    return {"largura": str(round(largura)), "altura": str(altura), "meses": meses, "barras": barras, "topo": str(TOPO - 8)}
