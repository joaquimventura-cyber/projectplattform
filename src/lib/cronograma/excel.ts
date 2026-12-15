import type { LinhaCronograma } from "./tipos";

/**
 * Leitura da folha "02 Cronograma" do template Excel (DigitalAgile).
 * As colunas são reconhecidas pelo título, não pela posição, para aceitar
 * folhas com colunas movidas. Colunas de cálculo do template são ignoradas;
 * colunas que o template não conhece passam a colunas personalizadas.
 */

export type Celula = string | number | boolean | Date | null;
export type Folha = { sheet: string; data: Celula[][] };

export type LinhaImportada = Omit<LinhaCronograma, "id" | "extras"> & { extras: Record<string, string> };
export type ColunaImportada = { nome: string; tipo: "TEXTO" | "NUMERO" | "DATA" };
export type ResultadoLeitura =
  | { ok: true; folha: string; linhas: LinhaImportada[]; colunas: ColunaImportada[]; avisos: string[] }
  | { ok: false; erro: string };

const LIMITE_LINHAS = 2000;

export function normalizarTitulo(t: unknown): string {
  return String(t ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/\(opcional\)/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

type Campo =
  | "id" | "nivel" | "edt" | "nome" | "duracao" | "inicioMinimo" | "termino"
  | "predecessoras" | "recursos" | "marco" | "pct" | "custo";

const CAMPOS: [Campo, (t: string) => boolean][] = [
  ["id", (t) => t === "id"],
  ["nivel", (t) => t === "nivel"],
  ["edt", (t) => t === "edt" || t === "wbs"],
  ["nome", (t) => t === "nome da tarefa" || t === "tarefa" || t === "nome" || t === "atividade"],
  ["duracao", (t) => t === "duracao informada" || t === "duracao" || t === "duracao (dias)"],
  ["inicioMinimo", (t) => t.startsWith("inicio minimo")],
  ["termino", (t) => t.startsWith("termino informado")],
  ["predecessoras", (t) => t === "predecessoras"],
  ["recursos", (t) => t === "nomes dos recursos" || t === "recursos"],
  ["marco", (t) => t === "marco"],
  ["pct", (t) => t === "% concluida" || t === "% concluido" || t === "percentual concluido"],
  ["custo", (t) => t === "custo informado da atividade" || t === "custo informado" || t === "custo"],
];

/** Títulos das colunas calculadas do template, que não se importam. */
const CALCULADAS = new Set(
  [
    "Custo total automático", "Validação das datas", "Nível (calc)", "Duração (dias úteis)", "Tipo",
    "Fase (nível 1)", "Nº fase", "Dias corridos", "Validação", "Duração calculada (dias úteis)",
    "Início calculado", "Término calculado", "Duração normalizada", "É resumo",
    "Predecessoras normalizadas", "Nº de predecessoras", "Validação das entradas",
    "Validação das predecessoras", "Nº de descendentes", "Descendentes com datas",
    "Início mínimo herdado dos ancestrais", "EDT normalizada", "Validação dos custos",
    "Validade do custo folha",
  ].map(normalizarTitulo),
);
const eCalculada = (t: string) => CALCULADAS.has(t) || /^predecessora \d+:/.test(t) || /^custo \(/.test(t);

const vazio = (v: Celula) => v === null || (typeof v === "string" && v.trim() === "");
const texto = (v: Celula) => (vazio(v) ? "" : v instanceof Date ? isoDe(v) : String(v).trim());
const eErroExcel = (v: Celula) => typeof v === "string" && /^#(N\/A|REF!|VALUE!|DIV\/0!|NAME\?|NUM!|NULL!)/.test(v);

function isoDe(d: Date): string {
  return d.toISOString().slice(0, 10);
}

/** Data: Date, número de série do Excel, "dd/mm/aaaa" ou "aaaa-mm-dd". */
export function lerData(v: Celula): string | null | "invalido" {
  if (vazio(v)) return null;
  if (v instanceof Date) return Number.isNaN(v.getTime()) ? "invalido" : isoDe(v);
  if (typeof v === "number") {
    if (v < 1 || v > 2958465) return "invalido";
    return isoDe(new Date(Date.UTC(1899, 11, 30) + Math.floor(v) * 86_400_000));
  }
  const s = String(v).trim();
  let m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
  if (m) return `${m[1]}-${m[2]}-${m[3]}`;
  m = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(s);
  if (m) {
    const d = new Date(Date.UTC(Number(m[3]), Number(m[2]) - 1, Number(m[1])));
    if (d.getUTCDate() !== Number(m[1])) return "invalido";
    return isoDe(d);
  }
  return "invalido";
}

/** Duração: número ou texto como "5 dias", "5d". */
function lerDuracao(v: Celula): string {
  if (vazio(v)) return "";
  if (typeof v === "number") return String(v);
  const m = /^\s*(\d+(?:[.,]\d+)?)/.exec(String(v));
  return m ? m[1] : String(v).trim();
}

/** % concluída: 0,5 (célula em %) → 50; "50%" → 50; 50 → 50. */
function lerPct(v: Celula): string {
  if (vazio(v)) return "0";
  if (typeof v === "number") return String(Math.round((v > 0 && v <= 1 ? v * 100 : v) * 100) / 100);
  return String(v).replace("%", "").trim();
}

function lerNumeroTexto(v: Celula): string {
  if (vazio(v)) return "";
  return typeof v === "number" ? String(v) : String(v).trim();
}

/** Normaliza predecessoras como o template: sem espaços nem "dias", FC→FI, CC→II. */
export function normalizarPredecessoras(v: Celula): string {
  if (vazio(v)) return "";
  if (typeof v === "number") return String(v);
  return String(v)
    .normalize("NFC")
    .toUpperCase()
    .replace(/\s+/g, "")
    .replace(/DIASÚTEIS|DIAÚTIL|DIASUTEIS|DIAUTIL|DÍAS|DÍA|DIAS|DIA|DAYS|DAY/g, "")
    .replace(/FC/g, "FI")
    .replace(/CC/g, "II");
}

const SIM = new Set(["sim", "si", "yes", "x", "true", "1", "verdadeiro"]);

function localizarCabecalho(dados: Celula[][]): number {
  for (let i = 0; i < Math.min(dados.length, 20); i++) {
    const t = dados[i].map(normalizarTitulo);
    if (t.includes("edt") && t.some((x) => CAMPOS.find(([c]) => c === "nome")![1](x))) return i;
  }
  return -1;
}

/** Escolhe a folha do cronograma: "02 Cronograma", depois qualquer uma com "cronograma", depois a primeira com cabeçalho válido. */
export function escolherFolha(folhas: Folha[]): Folha | null {
  const n = (f: Folha) => normalizarTitulo(f.sheet);
  return (
    folhas.find((f) => n(f) === "02 cronograma") ??
    folhas.find((f) => n(f).includes("cronograma") && localizarCabecalho(f.data) >= 0) ??
    folhas.find((f) => localizarCabecalho(f.data) >= 0) ??
    null
  );
}

export function lerFolhaCronograma(folha: Folha): ResultadoLeitura {
  const dados = folha.data;
  const iCab = localizarCabecalho(dados);
  if (iCab < 0)
    return { ok: false, erro: `A folha "${folha.sheet}" não tem o cabeçalho do cronograma (colunas "EDT" e "Nome da tarefa").` };

  const titulos = dados[iCab].map(normalizarTitulo);
  const col = new Map<Campo, number>();
  const extras: { indice: number; nome: string }[] = [];
  titulos.forEach((t, j) => {
    if (!t) return;
    const campo = CAMPOS.find(([c, teste]) => !col.has(c) && teste(t))?.[0];
    if (campo) col.set(campo, j);
    else if (!eCalculada(t)) extras.push({ indice: j, nome: String(dados[iCab][j]).trim().slice(0, 60) });
  });
  // No template, "Custo total automático" (J) é calculado; o custo que se importa é o de BS.
  const celula = (linha: Celula[], c: Campo): Celula => {
    const j = col.get(c);
    if (j === undefined) return null;
    const v = linha[j] ?? null;
    return eErroExcel(v) ? null : v;
  };

  const avisos: string[] = [];
  const linhas: LinhaImportada[] = [];
  const usados = new Set<number>();
  const contadores: number[] = [];
  const corpo = dados.slice(iCab + 1);
  for (const [k, linha] of corpo.entries()) {
    const nLinha = iCab + 2 + k; // número da linha no Excel
    const nome = texto(celula(linha, "nome"));
    if (!nome) {
      const temDados = ["edt", "duracao", "predecessoras", "custo"].some((c) => !vazio(celula(linha, c as Campo)));
      if (temDados) avisos.push(`Linha ${nLinha} ignorada: falta o nome da tarefa.`);
      continue;
    }
    if (linhas.length >= LIMITE_LINHAS) {
      avisos.push(`Só foram lidas as primeiras ${LIMITE_LINHAS} tarefas.`);
      break;
    }

    // EDT: da coluna EDT; se faltar, gerada a partir do Nível.
    let edt = texto(celula(linha, "edt")).replace(/,/g, ".");
    const nivel = Number(celula(linha, "nivel"));
    if (!edt) {
      const n = Number.isInteger(nivel) && nivel > 0 ? Math.min(nivel, contadores.length + 1) : 1;
      contadores.length = n;
      contadores[n - 1] = (contadores[n - 1] ?? 0) + 1;
      edt = contadores.join(".");
    } else {
      const partes = edt.split(".").map(Number);
      if (partes.every(Number.isInteger)) {
        contadores.length = partes.length;
        partes.forEach((p, i) => (contadores[i] = p));
      }
    }

    const idCel = Number(celula(linha, "id"));
    const idExibicao = Number.isInteger(idCel) && idCel > 0 && !usados.has(idCel) ? idCel : 0;
    if (idExibicao) usados.add(idExibicao);

    const datas: Record<"inicioMinimo" | "termino", string> = { inicioMinimo: "", termino: "" };
    for (const c of ["inicioMinimo", "termino"] as const) {
      const d = lerData(celula(linha, c));
      if (d === "invalido") avisos.push(`Linha ${nLinha}: data inválida em "${c === "termino" ? "Término informado" : "Início mínimo"}", ignorada.`);
      else if (d) datas[c] = d;
    }

    const valoresExtra: Record<string, string> = {};
    for (const e of extras) {
      const v = linha[e.indice] ?? null;
      if (!vazio(v) && !eErroExcel(v)) valoresExtra[e.nome] = texto(v);
    }

    linhas.push({
      idExibicao,
      edt,
      nome: nome.slice(0, 300),
      duracaoDias: lerDuracao(celula(linha, "duracao")),
      inicioMinimo: datas.inicioMinimo,
      terminoInformado: datas.termino,
      predecessoras: normalizarPredecessoras(celula(linha, "predecessoras")).slice(0, 200),
      recursos: texto(celula(linha, "recursos")).slice(0, 300),
      custo: lerNumeroTexto(celula(linha, "custo")),
      marco: SIM.has(normalizarTitulo(celula(linha, "marco"))),
      pctConcluido: lerPct(celula(linha, "pct")),
      extras: valoresExtra,
    });
  }
  if (!linhas.length) return { ok: false, erro: `A folha "${folha.sheet}" não tem tarefas preenchidas.` };

  // IDs em falta ou repetidos: atribui os seguintes ao maior.
  let proximo = Math.max(0, ...usados) + 1;
  for (const l of linhas) if (!l.idExibicao) l.idExibicao = proximo++;

  // Tipo das colunas personalizadas a partir dos valores.
  const colunas: ColunaImportada[] = [];
  for (const e of extras) {
    const valores = corpo.map((l) => l[e.indice] ?? null).filter((v) => !vazio(v) && !eErroExcel(v));
    if (!valores.length) continue;
    const tipo = valores.every((v) => v instanceof Date)
      ? "DATA"
      : valores.every((v) => typeof v === "number")
        ? "NUMERO"
        : "TEXTO";
    colunas.push({ nome: e.nome, tipo });
  }
  return { ok: true, folha: folha.sheet, linhas, colunas, avisos };
}
