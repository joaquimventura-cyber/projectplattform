import re
from dataclasses import dataclass

from .cronograma import DependenciaEntrada

SINONIMOS = {
    "TI": "TI", "FS": "TI", "FI": "TI", "FC": "TI",
    "II": "II", "SS": "II", "CC": "II",
    "TT": "TT", "FF": "TT",
    "IT": "IT", "SF": "IT",
}

RE_ITEM = re.compile(r"^(\d+)\s*([A-Za-z]{2})?\s*(?:([+-])\s*(\d+)\s*(?:d|dias?|du)?)?$", re.IGNORECASE)


@dataclass
class Resultado:
    ok: bool
    valor: list[DependenciaEntrada]
    erro: str = ""


def ler_predecessoras(texto: str | None) -> Resultado:
    """Lê predecessoras no formato do Excel e do MS Project: "2", "2;3", "3II+1", "4TT-2", "5FS+3d"."""
    t = (texto or "").strip()
    if not t:
        return Resultado(True, [])
    valor: list[DependenciaEntrada] = []
    vistos: set[int] = set()
    for parte in (p.strip() for p in re.split(r"[;,]", t)):
        if not parte:
            continue
        m = RE_ITEM.match(parte)
        if not m:
            return Resultado(False, [], f'Predecessora inválida: "{parte}"')
        tipo = SINONIMOS.get(m[2].upper()) if m[2] else "TI"
        if not tipo:
            return Resultado(False, [], f'Tipo de ligação desconhecido: "{m[2]}" (use TI, II, TT ou IT)')
        ident = int(m[1])
        if ident in vistos:
            return Resultado(False, [], f"Predecessora {ident} repetida")
        vistos.add(ident)
        lag = int(m[4]) * (-1 if m[3] == "-" else 1) if m[3] else 0
        valor.append(DependenciaEntrada(predecessora=ident, tipo=tipo, defasagem_dias=lag))
    return Resultado(True, valor)


def escrever_predecessoras(deps: list[DependenciaEntrada]) -> str:
    """Escreve as predecessoras no mesmo formato (TI sem defasagem fica só com o número)."""
    partes = []
    for d in deps:
        if d.tipo == "TI" and d.defasagem_dias == 0:
            partes.append(str(d.predecessora))
        else:
            lag = "" if d.defasagem_dias == 0 else f"{d.defasagem_dias:+d}"
            partes.append(f"{d.predecessora}{d.tipo}{lag}")
    return ";".join(partes)


def proximo_edt(edt: str) -> str:
    """EDT seguinte ao mesmo nível: 1.2.3 → 1.2.4."""
    partes = edt.split(".")
    partes[-1] = str(int(partes[-1]) + 1)
    return ".".join(partes)
