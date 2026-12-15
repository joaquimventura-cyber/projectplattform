import { escreverPredecessoras, lerPredecessoras } from "../calc/predecessoras";
import type { LinhaCronograma } from "./tipos";

/**
 * Operações de edição da tabela do cronograma (sem acesso à base de dados).
 * As linhas estão pela ordem do EDT; o ID de exibição nunca muda, por isso
 * as predecessoras continuam válidas quando o EDT é renumerado.
 */

type Linha = Omit<LinhaCronograma, "id"> & { id?: string };

export function linhaVazia(idExibicao: number, edt: string): Linha {
  return {
    idExibicao,
    edt,
    nome: "",
    duracaoDias: "",
    inicioMinimo: "",
    terminoInformado: "",
    predecessoras: "",
    recursos: "",
    custo: "",
    marco: false,
    pctConcluido: "0",
    extras: {},
  };
}

export function novoId(linhas: { idExibicao: number }[]): number {
  return linhas.reduce((m, l) => Math.max(m, l.idExibicao), 0) + 1;
}

const segmentos = (edt: string) => edt.trim().split(".");

/** É a própria linha ou uma descendente. */
function naSubarvore(edt: string, raiz: string): boolean {
  return edt === raiz || edt.startsWith(`${raiz}.`);
}

/** Índice a seguir à última descendente da linha i. */
function fimSubarvore<T extends { edt: string }>(linhas: T[], i: number): number {
  const raiz = linhas[i].edt.trim();
  let j = i + 1;
  while (j < linhas.length && naSubarvore(linhas[j].edt.trim(), raiz)) j++;
  return j;
}

/**
 * Soma delta ao segmento do nível `nivel` (base 0) das linhas que são irmãs (ou descendentes
 * de irmãs) sob o prefixo `pai` e cujo segmento é >= `desde`.
 */
function deslocar<T extends { edt: string }>(linhas: T[], pai: string[], nivel: number, desde: number, delta: number): T[] {
  return linhas.map((l) => {
    const s = segmentos(l.edt);
    if (s.length <= nivel) return l;
    for (let k = 0; k < nivel; k++) if (s[k] !== pai[k]) return l;
    const n = Number(s[nivel]);
    if (!Number.isInteger(n) || n < desde) return l;
    s[nivel] = String(n + delta);
    return { ...l, edt: s.join(".") };
  });
}

/** Acrescenta uma tarefa ao nível de topo, no fim. */
export function adicionarNoFim<T extends Linha>(linhas: T[]): Linha[] {
  const topo = linhas.map((l) => Number(segmentos(l.edt)[0])).filter(Number.isInteger);
  const edt = String((topo.length ? Math.max(...topo) : 0) + 1);
  return [...linhas, linhaVazia(novoId(linhas), edt)];
}

/** Insere uma tarefa irmã logo a seguir à linha i (e às suas subtarefas), renumerando as seguintes. */
export function inserirAbaixo<T extends Linha>(linhas: T[], i: number): Linha[] {
  const s = segmentos(linhas[i].edt);
  const nivel = s.length - 1;
  const n = Number(s[nivel]);
  if (!Number.isInteger(n)) return [...linhas, linhaVazia(novoId(linhas), String(linhas.length + 1))];
  const pai = s.slice(0, nivel);
  const fim = fimSubarvore(linhas, i);
  const antes = linhas.slice(0, fim);
  const depois = deslocar(linhas.slice(fim), pai, nivel, n + 1, 1);
  const edt = [...pai, String(n + 1)].join(".");
  return [...antes, linhaVazia(novoId(linhas), edt), ...depois];
}

/** Acrescenta uma subtarefa como último filho da linha i. */
export function adicionarSubtarefa<T extends Linha>(linhas: T[], i: number): Linha[] {
  const raiz = linhas[i].edt.trim();
  const nivel = segmentos(raiz).length;
  const fim = fimSubarvore(linhas, i);
  const filhos = linhas
    .slice(i + 1, fim)
    .map((l) => segmentos(l.edt))
    .filter((s) => s.length === nivel + 1)
    .map((s) => Number(s[nivel]));
  const edt = `${raiz}.${(filhos.length ? Math.max(...filhos) : 0) + 1}`;
  return [...linhas.slice(0, fim), linhaVazia(novoId(linhas), edt), ...linhas.slice(fim)];
}

/**
 * Apaga a linha i e as suas subtarefas, renumera as irmãs seguintes
 * e retira as tarefas apagadas das predecessoras das restantes.
 */
export function apagarLinha<T extends Linha>(linhas: T[], i: number): T[] {
  const s = segmentos(linhas[i].edt);
  const nivel = s.length - 1;
  const n = Number(s[nivel]);
  const fim = fimSubarvore(linhas, i);
  const apagados = new Set(linhas.slice(i, fim).map((l) => l.idExibicao));
  let resto = [...linhas.slice(0, i), ...linhas.slice(fim)];
  if (Number.isInteger(n)) {
    const depois = deslocar(resto.slice(i), s.slice(0, nivel), nivel, n + 1, -1);
    resto = [...resto.slice(0, i), ...depois];
  }
  return resto.map((l) => {
    const p = lerPredecessoras(l.predecessoras);
    if (!p.ok || !p.valor.some((d) => apagados.has(d.predecessora))) return l;
    return { ...l, predecessoras: escreverPredecessoras(p.valor.filter((d) => !apagados.has(d.predecessora))) };
  });
}

/** Desce a linha i (e subtarefas) um nível: passa a ser filha da irmã anterior. */
export function avancarNivel<T extends Linha>(linhas: T[], i: number): T[] {
  const s = segmentos(linhas[i].edt);
  const nivel = s.length - 1;
  const n = Number(s[nivel]);
  if (!Number.isInteger(n) || n <= 1) return linhas;
  const pai = s.slice(0, nivel);
  const irma = [...pai, String(n - 1)].join(".");
  const iIrma = linhas.findIndex((l) => l.edt.trim() === irma);
  if (iIrma < 0) return linhas;
  const filhosIrma = linhas
    .filter((l) => segmentos(l.edt).length === nivel + 2 && naSubarvore(l.edt.trim(), irma))
    .map((l) => Number(segmentos(l.edt)[nivel + 1]));
  const novaRaiz = `${irma}.${(filhosIrma.length ? Math.max(...filhosIrma) : 0) + 1}`;
  const raiz = linhas[i].edt.trim();
  const fim = fimSubarvore(linhas, i);
  const movidas = linhas.slice(i, fim).map((l) => ({ ...l, edt: novaRaiz + l.edt.trim().slice(raiz.length) }));
  const depois = deslocar(linhas.slice(fim), pai, nivel, n + 1, -1);
  return [...linhas.slice(0, i), ...movidas, ...depois];
}

/** Sobe a linha i (e subtarefas) um nível: passa a ser irmã seguinte do pai. */
export function recuarNivel<T extends Linha>(linhas: T[], i: number): T[] {
  const s = segmentos(linhas[i].edt);
  if (s.length < 2) return linhas;
  const nivel = s.length - 1;
  const n = Number(s[nivel]);
  const paiEdt = s.slice(0, nivel).join(".");
  const iPai = linhas.findIndex((l) => l.edt.trim() === paiEdt);
  if (iPai < 0 || !Number.isInteger(n)) return linhas;
  const raiz = linhas[i].edt.trim();
  const fim = fimSubarvore(linhas, i);
  const movidas = linhas.slice(i, fim);
  // Irmãs seguintes dentro do mesmo pai ficam como estavam, menos um.
  let resto = [...linhas.slice(0, i), ...linhas.slice(fim)];
  resto = [...resto.slice(0, i), ...deslocar(resto.slice(i), s.slice(0, nivel), nivel, n + 1, -1)];
  // Abre espaço a seguir ao pai, ao nível do pai.
  const sp = segmentos(paiEdt);
  const nivelPai = sp.length - 1;
  const np = Number(sp[nivelPai]);
  const iPai2 = resto.findIndex((l) => l.edt.trim() === paiEdt);
  const fimPai = fimSubarvore(resto, iPai2);
  const novaRaiz = [...sp.slice(0, nivelPai), String(np + 1)].join(".");
  const depois = deslocar(resto.slice(fimPai), sp.slice(0, nivelPai), nivelPai, np + 1, 1);
  const novas = movidas.map((l) => ({ ...l, edt: novaRaiz + l.edt.trim().slice(raiz.length) }));
  return [...resto.slice(0, fimPai), ...novas, ...depois];
}
