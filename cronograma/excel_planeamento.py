"""Leitura das folhas "02d Dicionário EAP" e "03 Custos" do template Excel.

Como no cronograma, as colunas são reconhecidas pelo título e as colunas de cálculo são ignoradas.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import IO

from openpyxl import load_workbook

from .excel import _erro_excel, _texto, _vazio, normalizar_titulo


@dataclass
class LeituraTabela:
    ok: bool
    erro: str = ""
    folha: str = ""
    linhas: list[dict[str, str]] = field(default_factory=list)


Teste = Callable[[str], bool]

DICIONARIO: list[tuple[str, Teste]] = [
    ("edt", lambda t: t in ("codigo eap", "codigo eap (edt)", "edt", "codigo edt")),
    ("nome", lambda t: t in ("pacote de trabalho", "elemento da eap / entregavel", "nome")),
    ("descricao", lambda t: t.startswith("descricao") or t == "dicionario eap: descricao"),
    ("entregavel", lambda t: t == "entregavel"),
    ("criterio_aceitacao", lambda t: t.startswith("criterio de aceitacao")),
    ("responsavel", lambda t: t == "responsavel"),
    ("dependencias", lambda t: t == "dependencias"),
    ("premissas_restricoes", lambda t: t.startswith("premissas")),
    ("evidencia", lambda t: t.startswith("evidencia")),
    ("estado", lambda t: t in ("status", "estado", "situacao")),
]

CUSTOS: list[tuple[str, Teste]] = [
    ("edt", lambda t: t.startswith("id atividade") or t in ("edt", "codigo eap")),
    ("categoria", lambda t: t == "categoria"),
    ("tecnica", lambda t: t.startswith("tecnica")),
    ("custo_base", lambda t: t == "custo base"),
    ("reserva_pct", lambda t: t in ("reserva %", "reserva (%)", "% reserva")),
    ("premissa", lambda t: t == "premissa"),
    ("risco", lambda t: t.startswith("risco")),
]


def _cabecalho(dados: list[list], campos: list[tuple[str, Teste]], obrigatorios: tuple[str, ...]) -> tuple[int, dict]:
    for i, linha in enumerate(dados[:20]):
        col: dict[str, int] = {}
        for j, bruto in enumerate(linha):
            t = normalizar_titulo(bruto)
            campo = next((c for c, teste in campos if c not in col and t and teste(t)), None)
            if campo:
                col[campo] = j
        if all(c in col for c in obrigatorios):
            return i, col
    return -1, {}


def ler_tabela(dados: list[list], nome_folha: str, campos, obrigatorios, chaves: tuple[str, ...],
               preencher: Callable | None = None) -> LeituraTabela:
    """Lê as linhas abaixo do cabeçalho; uma linha conta quando tem algum dos campos em `chaves`."""
    i_cab, col = _cabecalho(dados, campos, obrigatorios)
    if i_cab < 0:
        return LeituraTabela(False, f'A folha "{nome_folha}" não tem o cabeçalho esperado.')
    linhas = []
    for linha in dados[i_cab + 1:]:
        # A linha de totais do template (TOTAL BASE, TOTAL PROJETO…) fecha a tabela; o que vem depois são notas.
        if any(normalizar_titulo(v).startswith("total") for v in linha if isinstance(v, str)):
            break
        valores = {}
        for c, j in col.items():
            v = linha[j] if j < len(linha) else None
            valores[c] = "" if _vazio(v) or _erro_excel(v) else (preencher(c, v) if preencher else _texto(v))
        if any(valores.get(c) for c in chaves):
            linhas.append(valores)
    return LeituraTabela(True, folha=nome_folha, linhas=linhas)


def _reserva(campo: str, v) -> str:
    """No template a reserva é uma fracção (0,1 = 10%); aqui guarda-se em percentagem."""
    if campo == "reserva_pct" and isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 1:
        return _texto(round(float(v) * 100, 2))
    if campo == "reserva_pct" and isinstance(v, str):
        return v.replace("%", "").strip()
    return _texto(v)


def _ler(ficheiro: IO[bytes], preferida: str, palavra: str, campos, obrigatorios, chaves, preencher=None) -> LeituraTabela:
    try:
        wb = load_workbook(ficheiro, read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - qualquer ficheiro ilegível tem a mesma resposta
        return LeituraTabela(False, "Não foi possível ler o ficheiro. Confirme que é um Excel válido (.xlsx).")
    try:
        nomes = wb.sheetnames
        ordem = sorted(nomes, key=lambda n: (
            normalizar_titulo(n) != preferida, palavra not in normalizar_titulo(n), nomes.index(n)))
        for nome in ordem:
            ws = wb[nome]
            topo = [list(r) for r in ws.iter_rows(max_row=20, values_only=True)]
            if _cabecalho(topo, campos, obrigatorios)[0] >= 0:
                r = ler_tabela([list(r) for r in ws.iter_rows(values_only=True)], nome, campos, obrigatorios, chaves,
                               preencher)
                if r.ok and not r.linhas:
                    return LeituraTabela(False, f'A folha "{nome}" não tem linhas preenchidas.')
                return r
        return LeituraTabela(False, f'Não encontrei a folha "{preferida}" com o cabeçalho do template.')
    finally:
        wb.close()


def ler_dicionario(ficheiro: IO[bytes]) -> LeituraTabela:
    return _ler(ficheiro, "02d dicionario eap", "dicionario", DICIONARIO, ("edt", "descricao"),
                tuple(c for c, _ in DICIONARIO if c not in ("edt", "nome")))


def ler_custos(ficheiro: IO[bytes]) -> LeituraTabela:
    return _ler(ficheiro, "03 custos", "custos", CUSTOS, ("edt", "custo_base"),
                ("edt", "categoria", "tecnica", "premissa"), _reserva)
