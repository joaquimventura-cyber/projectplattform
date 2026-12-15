import type { Calendario } from "./calendario";
import { type DataISO, inicioDoMes, somarDias } from "./datas";

export interface ItemDistribuicao {
  id: number;
  inicio: DataISO | null;
  termino: DataISO | null;
  /** Dias úteis; 0 = marco. */
  duracao: number | null;
  custo: number;
}

export interface LinhaMensal {
  /** Primeiro dia do mês. */
  mes: DataISO;
  fisicoPct: number;
  fisicoAcumPct: number;
  financeiro: number;
  financeiroAcum: number;
}

export interface CelulaDistribuicao {
  id: number;
  mes: DataISO;
  fisicoPct: number;
  financeiro: number;
}

/**
 * Cronograma físico-financeiro (aba 02c): reparte custo e peso físico de cada
 * atividade-folha pelos meses, na proporção dos dias úteis de cada mês.
 * O peso físico de uma atividade é a sua duração sobre a soma das durações.
 * Um marco põe o custo inteiro no mês da sua data e não tem peso físico.
 */
export function distribuirPorMes(
  folhas: ItemDistribuicao[],
  cal: Calendario,
): { celulas: CelulaDistribuicao[]; meses: LinhaMensal[] } {
  const validas = folhas.filter((f) => f.inicio && f.termino && f.duracao !== null);
  const pesoTotal = validas.reduce((s, f) => s + (f.duracao ?? 0), 0);
  const celulas: CelulaDistribuicao[] = [];

  for (const f of validas) {
    const dur = f.duracao!;
    if (dur === 0) {
      celulas.push({ id: f.id, mes: inicioDoMes(f.inicio!), fisicoPct: 0, financeiro: f.custo });
      continue;
    }
    const porMes = new Map<DataISO, number>();
    for (let d = f.inicio!; d <= f.termino!; d = somarDias(d, 1)) {
      if (cal.eUtil(d)) porMes.set(inicioDoMes(d), (porMes.get(inicioDoMes(d)) ?? 0) + 1);
    }
    const dias = [...porMes.values()].reduce((s, n) => s + n, 0) || 1;
    for (const [mes, n] of porMes) {
      celulas.push({
        id: f.id,
        mes,
        fisicoPct: pesoTotal > 0 ? (n / pesoTotal) * 100 : 0,
        financeiro: (f.custo * n) / dias,
      });
    }
  }

  const agregado = new Map<DataISO, { fis: number; fin: number }>();
  for (const c of celulas) {
    const a = agregado.get(c.mes) ?? { fis: 0, fin: 0 };
    a.fis += c.fisicoPct;
    a.fin += c.financeiro;
    agregado.set(c.mes, a);
  }
  const mesesOrdenados = [...agregado.keys()].sort();
  const meses: LinhaMensal[] = [];
  if (mesesOrdenados.length) {
    // Preenche os meses sem atividade para a curva S ser contínua.
    let fisAcum = 0;
    let finAcum = 0;
    for (let m = mesesOrdenados[0]; m <= mesesOrdenados.at(-1)!; m = proximoMes(m)) {
      const a = agregado.get(m) ?? { fis: 0, fin: 0 };
      fisAcum += a.fis;
      finAcum += a.fin;
      meses.push({ mes: m, fisicoPct: a.fis, fisicoAcumPct: fisAcum, financeiro: a.fin, financeiroAcum: finAcum });
    }
  }
  return { celulas, meses };
}

function proximoMes(m: DataISO): DataISO {
  const [a, mm] = m.split("-").map(Number);
  return mm === 12 ? `${a + 1}-01-01` : `${a}-${String(mm + 1).padStart(2, "0")}-01`;
}
