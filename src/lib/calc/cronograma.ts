import { Calendario, EixoUteis } from "./calendario";
import type { DataISO } from "./datas";

export type TipoDependencia = "TI" | "II" | "TT" | "IT";

export interface DependenciaEntrada {
  /** idExibicao da predecessora. */
  predecessora: number;
  tipo?: TipoDependencia;
  defasagemDias?: number;
}

export interface AtividadeEntrada {
  /** "Id" visível (coluna A do Excel). */
  id: number;
  edt: string;
  nome: string;
  duracaoDias?: number | null;
  inicioMinimo?: DataISO | null;
  terminoInformado?: DataISO | null;
  marco?: boolean;
  pctConcluido?: number | null;
  custo?: number | null;
  predecessoras?: DependenciaEntrada[];
}

export type TipoAtividade = "RESUMO" | "ATIVIDADE" | "MARCO";

export interface AtividadeCalculada {
  id: number;
  edt: string;
  nivel: number;
  edtPai: string | null;
  tipo: TipoAtividade;
  inicio: DataISO | null;
  termino: DataISO | null;
  /** Dias úteis. */
  duracao: number | null;
  custo: number;
  pctConcluido: number;
  /** Folga total em dias úteis (só atividades e marcos). */
  folga: number | null;
  critica: boolean;
}

export interface ErroCronograma {
  id: number | null;
  mensagem: string;
}

export interface ResultadoCronograma {
  atividades: AtividadeCalculada[];
  erros: ErroCronograma[];
  inicio: DataISO | null;
  termino: DataISO | null;
  /** Prazo em dias úteis, do início ao término. */
  prazoDiasUteis: number | null;
  /** Soma dos custos das atividades-folha (BAC do cronograma). */
  custoTotal: number;
}

export interface OpcoesCronograma {
  inicioProjeto: DataISO;
  calendario?: Calendario;
}

const RE_EDT = /^\d+(\.\d+)*$/;

export function normalizarEdt(edt: string): string {
  return edt.trim().replace(/,/g, ".");
}

function edtPai(edt: string): string | null {
  const i = edt.lastIndexOf(".");
  return i < 0 ? null : edt.slice(0, i);
}

/**
 * Calcula o cronograma: hierarquia pelo EDT, datas pelo método do caminho crítico
 * (passagem para a frente e para trás) em dias úteis, e agregação dos resumos.
 *
 * Convenção interna: cada atividade ocupa os dias úteis [ES, EF), em índices do eixo.
 * Uma atividade de duração d que começa no índice s termina no dia s + d − 1.
 * Um marco tem duração 0 e a sua data é a do dia s.
 */
export function calcularCronograma(
  entrada: AtividadeEntrada[],
  opcoes: OpcoesCronograma,
): ResultadoCronograma {
  const cal = opcoes.calendario ?? new Calendario();
  const eixo = new EixoUteis(cal, opcoes.inicioProjeto);
  const erros: ErroCronograma[] = [];

  // ── Validação de identificação e hierarquia ──
  const porId = new Map<number, AtividadeEntrada>();
  const porEdt = new Map<string, AtividadeEntrada>();
  for (const a of entrada) {
    const edt = normalizarEdt(a.edt);
    if (!Number.isInteger(a.id) || a.id <= 0) erros.push({ id: a.id, mensagem: "ID da tarefa inválido" });
    else if (porId.has(a.id)) erros.push({ id: a.id, mensagem: "ID da tarefa duplicado" });
    else porId.set(a.id, a);
    if (!edt) erros.push({ id: a.id, mensagem: "Falta código EDT" });
    else if (!RE_EDT.test(edt)) erros.push({ id: a.id, mensagem: `Código EDT inválido: ${a.edt}` });
    else if (porEdt.has(edt)) erros.push({ id: a.id, mensagem: "Código EDT duplicado" });
    else porEdt.set(edt, a);
  }

  const filhas = new Map<string, string[]>();
  for (const edt of porEdt.keys()) {
    const pai = edtPai(edt);
    if (pai === null) continue;
    if (!porEdt.has(pai)) {
      erros.push({ id: porEdt.get(edt)!.id, mensagem: `EDT ${edt} sem pai ${pai}` });
      continue;
    }
    const l = filhas.get(pai) ?? [];
    l.push(edt);
    filhas.set(pai, l);
  }
  const eResumo = (edt: string) => (filhas.get(edt)?.length ?? 0) > 0;

  for (const [edt, a] of porEdt) {
    if (eResumo(edt) && a.custo != null && a.custo !== 0)
      erros.push({ id: a.id, mensagem: "Apague o custo do resumo" });
    if (!eResumo(edt) && a.custo != null && a.custo < 0)
      erros.push({ id: a.id, mensagem: "Informe custo numérico >= 0" });
  }

  // ── Folhas: atividades e marcos que entram no CPM ──
  const folhas = [...porEdt.entries()].filter(([edt]) => !eResumo(edt)).map(([, a]) => a);
  const folhaPorId = new Map(folhas.map((a) => [a.id, a]));

  // Início mínimo herdado: o maior entre o da própria atividade e os dos antepassados.
  const inicioMinimoHerdado = (edt: string): number => {
    let m = 0;
    for (let e: string | null = edt; e !== null; e = edtPai(e)) {
      const im = porEdt.get(e)?.inicioMinimo;
      if (im) m = Math.max(m, eixo.indice(im));
    }
    return m;
  };

  // Dependências válidas (entre folhas).
  type Dep = { de: number; para: number; tipo: TipoDependencia; lag: number };
  const deps: Dep[] = [];
  for (const a of folhas) {
    for (const p of a.predecessoras ?? []) {
      if (p.predecessora === a.id) {
        erros.push({ id: a.id, mensagem: "A atividade não pode ser predecessora de si própria" });
      } else if (!porId.has(p.predecessora)) {
        erros.push({ id: a.id, mensagem: `Predecessora ${p.predecessora} não existe` });
      } else if (!folhaPorId.has(p.predecessora)) {
        erros.push({ id: a.id, mensagem: `Predecessora ${p.predecessora} é um resumo` });
      } else {
        deps.push({ de: p.predecessora, para: a.id, tipo: p.tipo ?? "TI", lag: p.defasagemDias ?? 0 });
      }
    }
  }

  // Ordenação topológica (Kahn) e detecção de ciclos.
  const entradaGrau = new Map<number, number>(folhas.map((a) => [a.id, 0]));
  const saidas = new Map<number, Dep[]>();
  const chegadas = new Map<number, Dep[]>();
  for (const d of deps) {
    entradaGrau.set(d.para, (entradaGrau.get(d.para) ?? 0) + 1);
    (saidas.get(d.de) ?? saidas.set(d.de, []).get(d.de)!).push(d);
    (chegadas.get(d.para) ?? chegadas.set(d.para, []).get(d.para)!).push(d);
  }
  const fila = folhas.filter((a) => entradaGrau.get(a.id) === 0).map((a) => a.id);
  const ordem: number[] = [];
  while (fila.length) {
    const id = fila.shift()!;
    ordem.push(id);
    for (const d of saidas.get(id) ?? []) {
      const g = entradaGrau.get(d.para)! - 1;
      entradaGrau.set(d.para, g);
      if (g === 0) fila.push(d.para);
    }
  }
  const emCiclo = new Set(folhas.map((a) => a.id).filter((id) => !ordem.includes(id)));
  for (const id of emCiclo) erros.push({ id, mensagem: "Dependência circular" });

  // ── Passagem para a frente ──
  const ES = new Map<number, number>();
  const EF = new Map<number, number>();
  const dur = new Map<number, number>();
  for (const id of ordem) {
    const a = folhaPorId.get(id)!;
    const edt = normalizarEdt(a.edt);
    let es = inicioMinimoHerdado(edt);
    const duracaoBase = a.marco ? 0 : Math.max(0, a.duracaoDias ?? 0);
    for (const d of chegadas.get(id) ?? []) {
      const pES = ES.get(d.de)!;
      const pEF = EF.get(d.de)!;
      let lim: number;
      switch (d.tipo) {
        case "TI": lim = pEF + d.lag; break;
        case "II": lim = pES + d.lag; break;
        case "TT": lim = pEF + d.lag - duracaoBase; break;
        case "IT": lim = pES + d.lag - duracaoBase; break;
      }
      es = Math.max(es, lim);
    }
    let duracao = duracaoBase;
    if (!a.marco && a.terminoInformado) {
      // O término informado prevalece sobre a duração.
      const fim = eixo.indice(a.terminoInformado);
      if (fim < es) {
        erros.push({ id, mensagem: "Término informado anterior ao início calculado" });
      } else {
        duracao = fim - es + 1;
      }
    }
    if (!a.marco && duracao === 0 && !a.terminoInformado)
      erros.push({ id, mensagem: "Informe a duração ou o término" });
    ES.set(id, es);
    dur.set(id, duracao);
    EF.set(id, es + duracao);
  }

  // ── Passagem para trás (folga e caminho crítico) ──
  const fimProjeto = ordem.length ? Math.max(...ordem.map((id) => EF.get(id)!)) : 0;
  const LF = new Map<number, number>();
  for (const id of [...ordem].reverse()) {
    const d0 = dur.get(id)!;
    let lf = fimProjeto;
    for (const d of saidas.get(id) ?? []) {
      const sLF = LF.get(d.para)!;
      const sLS = sLF - dur.get(d.para)!;
      let lim: number;
      switch (d.tipo) {
        case "TI": lim = sLS - d.lag; break;
        case "II": lim = sLS - d.lag + d0; break;
        case "TT": lim = sLF - d.lag; break;
        case "IT": lim = sLF - d.lag + d0; break;
      }
      lf = Math.min(lf, lim);
    }
    LF.set(id, lf);
  }

  // ── Resultado por atividade, com agregação dos resumos ──
  const calculadas = new Map<string, AtividadeCalculada>();
  const dataFim = (id: number) => {
    const d = dur.get(id)!;
    return eixo.data(d === 0 ? ES.get(id)! : EF.get(id)! - 1);
  };

  const calcular = (edt: string): AtividadeCalculada => {
    const ja = calculadas.get(edt);
    if (ja) return ja;
    const a = porEdt.get(edt)!;
    const nivel = edt.split(".").length;
    let r: AtividadeCalculada;
    if (eResumo(edt)) {
      const fs = filhas.get(edt)!.map(calcular);
      const inicios = fs.map((f) => f.inicio).filter((x): x is DataISO => !!x);
      const terminos = fs.map((f) => f.termino).filter((x): x is DataISO => !!x);
      const inicio = inicios.length ? inicios.reduce((m, x) => (x < m ? x : m)) : null;
      const termino = terminos.length ? terminos.reduce((m, x) => (x > m ? x : m)) : null;
      const custo = fs.reduce((s, f) => s + f.custo, 0);
      const pesoTotal = fs.reduce((s, f) => s + (f.duracao ?? 0), 0);
      const pct = pesoTotal > 0
        ? fs.reduce((s, f) => s + f.pctConcluido * (f.duracao ?? 0), 0) / pesoTotal
        : fs.length ? fs.reduce((s, f) => s + f.pctConcluido, 0) / fs.length : 0;
      r = {
        id: a.id, edt, nivel, edtPai: edtPai(edt), tipo: "RESUMO", inicio, termino,
        duracao: inicio && termino ? cal.contarUteis(inicio, termino) : null,
        custo, pctConcluido: arred(pct, 2), folga: null, critica: fs.some((f) => f.critica),
      };
    } else {
      const ok = ES.has(a.id);
      const folga = ok ? LF.get(a.id)! - EF.get(a.id)! : null;
      r = {
        id: a.id, edt, nivel, edtPai: edtPai(edt), tipo: a.marco ? "MARCO" : "ATIVIDADE",
        inicio: ok ? eixo.data(ES.get(a.id)!) : null,
        termino: ok ? dataFim(a.id) : null,
        duracao: ok ? dur.get(a.id)! : null,
        custo: a.custo ?? 0,
        pctConcluido: Math.min(100, Math.max(0, a.pctConcluido ?? 0)),
        folga, critica: folga === 0,
      };
    }
    calculadas.set(edt, r);
    return r;
  };
  for (const edt of porEdt.keys()) calcular(edt);

  const atividades = [...calculadas.values()].sort((x, y) => compararEdt(x.edt, y.edt));
  const datas = atividades.filter((a) => a.tipo !== "RESUMO");
  const inicio = datas.map((a) => a.inicio).filter(Boolean).sort()[0] ?? null;
  const termino = datas.map((a) => a.termino).filter(Boolean).sort().at(-1) ?? null;
  return {
    atividades,
    erros,
    inicio,
    termino,
    prazoDiasUteis: inicio && termino ? cal.contarUteis(inicio, termino) : null,
    custoTotal: datas.reduce((s, a) => s + a.custo, 0),
  };
}

export function compararEdt(a: string, b: string): number {
  const x = a.split(".").map(Number);
  const y = b.split(".").map(Number);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const d = (x[i] ?? -1) - (y[i] ?? -1);
    if (d !== 0) return d;
  }
  return 0;
}

function arred(v: number, casas: number): number {
  const f = 10 ** casas;
  return Math.round(v * f) / f;
}
