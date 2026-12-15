/**
 * Datas "só dia" no formato ISO (AAAA-MM-DD), tratadas sempre em UTC
 * para que o fuso do servidor nunca desloque um dia.
 */
export type DataISO = string;

const RE_ISO = /^\d{4}-\d{2}-\d{2}$/;

export function paraDate(d: DataISO): Date {
  if (!RE_ISO.test(d)) throw new Error(`Data inválida: ${d}`);
  return new Date(`${d}T00:00:00.000Z`);
}

export function paraISO(d: Date): DataISO {
  return d.toISOString().slice(0, 10);
}

export function somarDias(d: DataISO, n: number): DataISO {
  const x = paraDate(d);
  x.setUTCDate(x.getUTCDate() + n);
  return paraISO(x);
}

export function diaDaSemana(d: DataISO): number {
  return paraDate(d).getUTCDay();
}

/** Primeiro dia do mês da data. */
export function inicioDoMes(d: DataISO): DataISO {
  return `${d.slice(0, 7)}-01`;
}

/** Dias corridos de a até b (b − a). */
export function diasCorridos(a: DataISO, b: DataISO): number {
  return Math.round((paraDate(b).getTime() - paraDate(a).getTime()) / 86_400_000);
}
