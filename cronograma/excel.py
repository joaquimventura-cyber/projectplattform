"""Leitura da folha "02 Cronograma" do template Excel (DigitalAgile).

As colunas são reconhecidas pelo título, não pela posição, para aceitar folhas com colunas movidas.
As colunas de cálculo do template são ignoradas; colunas que o template não conhece passam a
colunas personalizadas.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import IO, Any

from openpyxl import load_workbook

from .linhas import MAX_LINHAS, Linha

Celula = Any


@dataclass
class ColunaImportada:
    nome: str
    tipo: str  # TEXTO, NUMERO ou DATA


@dataclass
class Leitura:
    ok: bool
    erro: str = ""
    folha: str = ""
    linhas: list[Linha] = field(default_factory=list)  # extras indexados pelo nome da coluna
    colunas: list[ColunaImportada] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def normalizar_titulo(t: Celula) -> str:
    s = unicodedata.normalize("NFD", "" if t is None else str(t))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("(opcional)", "")
    return re.sub(r"\s+", " ", s).strip()


CAMPOS: list[tuple[str, Any]] = [
    ("id", lambda t: t == "id"),
    ("nivel", lambda t: t == "nivel"),
    ("edt", lambda t: t in ("edt", "wbs")),
    ("nome", lambda t: t in ("nome da tarefa", "tarefa", "nome", "atividade")),
    ("duracao", lambda t: t in ("duracao informada", "duracao", "duracao (dias)")),
    ("inicio_minimo", lambda t: t.startswith("inicio minimo")),
    ("termino", lambda t: t.startswith("termino informado")),
    ("predecessoras", lambda t: t == "predecessoras"),
    ("recursos", lambda t: t in ("nomes dos recursos", "recursos")),
    ("marco", lambda t: t == "marco"),
    ("pct", lambda t: t in ("% concluida", "% concluido", "percentual concluido")),
    ("custo", lambda t: t in ("custo informado da atividade", "custo informado", "custo")),
]
_TESTE_NOME = dict(CAMPOS)["nome"]

CALCULADAS = {normalizar_titulo(t) for t in [
    "Custo total automático", "Validação das datas", "Nível (calc)", "Duração (dias úteis)", "Tipo",
    "Fase (nível 1)", "Nº fase", "Dias corridos", "Validação", "Duração calculada (dias úteis)",
    "Início calculado", "Término calculado", "Duração normalizada", "É resumo", "Predecessoras normalizadas",
    "Nº de predecessoras", "Validação das entradas", "Validação das predecessoras", "Nº de descendentes",
    "Descendentes com datas", "Início mínimo herdado dos ancestrais", "EDT normalizada", "Validação dos custos",
    "Validade do custo folha",
]}

RE_ERRO_EXCEL = re.compile(r"^#(N/A|REF!|VALUE!|DIV/0!|NAME\?|NUM!|NULL!)")
SIM = {"sim", "si", "yes", "x", "true", "1", "verdadeiro"}
EPOCA_EXCEL = date(1899, 12, 30)


def _calculada(t: str) -> bool:
    return t in CALCULADAS or bool(re.match(r"^predecessora \d+:", t)) or t.startswith("custo (")


def _vazio(v: Celula) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _erro_excel(v: Celula) -> bool:
    return isinstance(v, str) and bool(RE_ERRO_EXCEL.match(v))


def _data_de(v: datetime | date) -> date:
    return v.date() if isinstance(v, datetime) else v


def _texto(v: Celula) -> str:
    if _vazio(v):
        return ""
    if isinstance(v, (datetime, date)):
        return _data_de(v).isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def ler_data(v: Celula) -> date | None | str:
    """Data: datetime, número de série do Excel, "dd/mm/aaaa" ou "aaaa-mm-dd". Inválida → "invalido"."""
    if _vazio(v):
        return None
    if isinstance(v, (datetime, date)):
        return _data_de(v)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if not 1 <= v <= 2958465:
            return "invalido"
        return EPOCA_EXCEL + timedelta(days=int(v))
    s = str(v).strip()
    try:
        if m := re.match(r"^(\d{4})-(\d{2})-(\d{2})", s):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$", s):
            return date(int(m[3]), int(m[2]), int(m[1]))
    except ValueError:
        pass
    return "invalido"


def _duracao(v: Celula) -> str:
    if _vazio(v):
        return ""
    if isinstance(v, (int, float)):
        return _texto(v)
    m = re.match(r"^\s*(\d+(?:[.,]\d+)?)", str(v))
    return m[1] if m else str(v).strip()


def _pct(v: Celula) -> str:
    """0,5 (célula em %) → 50; "50%" → 50; 50 → 50."""
    if _vazio(v):
        return "0"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        n = v * 100 if 0 < v <= 1 else v
        return _texto(round(float(n), 2))
    return str(v).replace("%", "").strip()


def normalizar_predecessoras(v: Celula) -> str:
    """Como o template: sem espaços nem "dias", FC → FI e CC → II."""
    if _vazio(v):
        return ""
    if isinstance(v, (int, float)):
        return _texto(v)
    s = re.sub(r"\s+", "", unicodedata.normalize("NFC", str(v)).upper())
    s = re.sub(r"DIASÚTEIS|DIAÚTIL|DIASUTEIS|DIAUTIL|DÍAS|DÍA|DIAS|DIA|DAYS|DAY", "", s)
    return s.replace("FC", "FI").replace("CC", "II").replace("TI", "FI")


def localizar_cabecalho(dados: list[list[Celula]]) -> int:
    for i, linha in enumerate(dados[:20]):
        t = [normalizar_titulo(x) for x in linha]
        if "edt" in t and any(_TESTE_NOME(x) for x in t):
            return i
    return -1


def ler_folha(nome_folha: str, dados: list[list[Celula]]) -> Leitura:
    i_cab = localizar_cabecalho(dados)
    if i_cab < 0:
        return Leitura(False, f'A folha "{nome_folha}" não tem o cabeçalho do cronograma (colunas "EDT" e "Nome da tarefa").')

    col: dict[str, int] = {}
    extras: list[tuple[int, str]] = []
    for j, bruto in enumerate(dados[i_cab]):
        t = normalizar_titulo(bruto)
        if not t:
            continue
        campo = next((c for c, teste in CAMPOS if c not in col and teste(t)), None)
        if campo:
            col[campo] = j
        elif not _calculada(t):
            extras.append((j, str(bruto).strip()[:60]))

    def cel(linha: list[Celula], campo: str) -> Celula:
        j = col.get(campo)
        v = linha[j] if j is not None and j < len(linha) else None
        return None if _erro_excel(v) else v

    avisos: list[str] = []
    linhas: list[Linha] = []
    usados: set[int] = set()
    contadores: list[int] = []
    corpo = dados[i_cab + 1:]
    for k, linha in enumerate(corpo):
        n_linha = i_cab + 2 + k  # número da linha no Excel
        nome = _texto(cel(linha, "nome"))
        if not nome:
            if any(not _vazio(cel(linha, c)) for c in ("edt", "duracao", "predecessoras", "custo")):
                avisos.append(f"Linha {n_linha} ignorada: falta o nome da tarefa.")
            continue
        if len(linhas) >= MAX_LINHAS:
            avisos.append(f"Só foram lidas as primeiras {MAX_LINHAS} tarefas.")
            break

        # EDT: da coluna EDT; se faltar, gerada a partir do Nível.
        edt = _texto(cel(linha, "edt")).replace(",", ".")
        try:
            nivel = int(cel(linha, "nivel"))
        except (TypeError, ValueError):
            nivel = 0
        if not edt:
            n = min(nivel, len(contadores) + 1) if nivel > 0 else 1
            del contadores[n:]
            if len(contadores) < n:
                contadores.append(0)
            contadores[n - 1] += 1
            edt = ".".join(map(str, contadores))
        elif all(p.isdigit() for p in edt.split(".")):
            contadores[:] = [int(p) for p in edt.split(".")]

        try:
            ident = int(cel(linha, "id"))
        except (TypeError, ValueError):
            ident = 0
        if ident <= 0 or ident in usados:
            ident = 0
        else:
            usados.add(ident)

        datas = {"inicio_minimo": "", "termino": ""}
        for c, rotulo in (("inicio_minimo", "Início mínimo"), ("termino", "Término informado")):
            d = ler_data(cel(linha, c))
            if d == "invalido":
                avisos.append(f'Linha {n_linha}: data inválida em "{rotulo}", ignorada.')
            elif d:
                datas[c] = d.isoformat()

        valores_extra = {}
        for j, nome_col in extras:
            v = linha[j] if j < len(linha) else None
            if not _vazio(v) and not _erro_excel(v):
                valores_extra[nome_col] = _texto(v)[:500]

        linhas.append(Linha(
            id_exibicao=ident, edt=edt, nome=nome[:300], duracao_dias=_duracao(cel(linha, "duracao")),
            inicio_minimo=datas["inicio_minimo"], termino_informado=datas["termino"],
            predecessoras=normalizar_predecessoras(cel(linha, "predecessoras"))[:200],
            recursos=_texto(cel(linha, "recursos"))[:300], custo=_texto(cel(linha, "custo")),
            marco=normalizar_titulo(cel(linha, "marco")) in SIM, pct_concluido=_pct(cel(linha, "pct")),
            extras=valores_extra,
        ))
    if not linhas:
        return Leitura(False, f'A folha "{nome_folha}" não tem tarefas preenchidas.')

    # IDs em falta ou repetidos: atribui os seguintes ao maior.
    proximo = max(usados, default=0) + 1
    for l in linhas:
        if not l.id_exibicao:
            l.id_exibicao = proximo
            proximo += 1

    # Tipo das colunas personalizadas a partir dos valores.
    colunas = []
    for j, nome_col in extras:
        valores = [l[j] for l in corpo if j < len(l) and not _vazio(l[j]) and not _erro_excel(l[j])]
        if not valores:
            continue
        if all(isinstance(v, (datetime, date)) for v in valores):
            tipo = "DATA"
        elif all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in valores):
            tipo = "NUMERO"
        else:
            tipo = "TEXTO"
        colunas.append(ColunaImportada(nome_col, tipo))
    return Leitura(True, folha=nome_folha, linhas=linhas, colunas=colunas, avisos=avisos)


def ler_ficheiro(ficheiro: IO[bytes]) -> Leitura:
    """Abre o .xlsx e lê a folha do cronograma: "02 Cronograma", depois outra com "cronograma" no nome,
    depois a primeira com o cabeçalho certo."""
    try:
        wb = load_workbook(ficheiro, read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - qualquer ficheiro ilegível tem a mesma resposta
        return Leitura(False, "Não foi possível ler o ficheiro. Confirme que é um Excel válido (.xlsx).")
    try:
        nomes = wb.sheetnames
        ordem = sorted(nomes, key=lambda n: (
            normalizar_titulo(n) != "02 cronograma", "cronograma" not in normalizar_titulo(n), nomes.index(n)))
        for nome in ordem:
            ws = wb[nome]
            topo = [list(r) for r in ws.iter_rows(max_row=20, values_only=True)]
            if localizar_cabecalho(topo) >= 0:
                return ler_folha(nome, [list(r) for r in ws.iter_rows(values_only=True)])
        return Leitura(False, 'Não encontrei a folha do cronograma (com as colunas "EDT" e "Nome da tarefa").')
    finally:
        wb.close()
