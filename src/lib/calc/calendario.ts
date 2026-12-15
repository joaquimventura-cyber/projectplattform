import { type DataISO, diaDaSemana, somarDias } from "./datas";

export interface DefinicaoCalendario {
  /** 0 = domingo … 6 = sábado. Por omissão segunda a sexta. */
  diasUteis?: number[];
  feriados?: DataISO[];
}

/**
 * Calendário de dias úteis. Substitui o NETWORKDAYS do Excel e acrescenta feriados.
 * Os dias úteis são indexados a partir de uma âncora para que o cronograma
 * possa trabalhar em números inteiros.
 */
export class Calendario {
  private readonly uteis: Set<number>;
  private readonly feriados: Set<DataISO>;

  constructor(def: DefinicaoCalendario = {}) {
    this.uteis = new Set(def.diasUteis ?? [1, 2, 3, 4, 5]);
    if (this.uteis.size === 0) throw new Error("O calendário precisa de pelo menos um dia útil");
    this.feriados = new Set(def.feriados ?? []);
  }

  eUtil(d: DataISO): boolean {
    return this.uteis.has(diaDaSemana(d)) && !this.feriados.has(d);
  }

  /** O próprio dia, se for útil; senão o próximo dia útil. */
  proximoUtil(d: DataISO): DataISO {
    let x = d;
    while (!this.eUtil(x)) x = somarDias(x, 1);
    return x;
  }

  /** Dias úteis entre a e b, incluindo os dois (como NETWORKDAYS). 0 se b < a. */
  contarUteis(a: DataISO, b: DataISO): number {
    if (b < a) return 0;
    let n = 0;
    for (let x = a; x <= b; x = somarDias(x, 1)) if (this.eUtil(x)) n++;
    return n;
  }

  /** Avança n dias úteis a partir de d (d deve ser útil; n pode ser negativo). */
  somarUteis(d: DataISO, n: number): DataISO {
    let x = d;
    const passo = n >= 0 ? 1 : -1;
    let falta = Math.abs(n);
    while (falta > 0) {
      x = somarDias(x, passo);
      if (this.eUtil(x)) falta--;
    }
    return x;
  }
}

/**
 * Converte entre datas e índices de dias úteis (0 = âncora).
 * Os índices negativos também funcionam.
 */
export class EixoUteis {
  readonly ancora: DataISO;
  private readonly cache = new Map<number, DataISO>();

  constructor(
    private readonly cal: Calendario,
    inicio: DataISO,
  ) {
    this.ancora = cal.proximoUtil(inicio);
    this.cache.set(0, this.ancora);
  }

  data(indice: number): DataISO {
    const c = this.cache.get(indice);
    if (c) return c;
    const d = this.cal.somarUteis(this.ancora, indice);
    this.cache.set(indice, d);
    return d;
  }

  /** Índice do dia útil d, ou do próximo dia útil se d não for útil. */
  indice(d: DataISO): number {
    const u = this.cal.proximoUtil(d);
    if (u >= this.ancora) return this.cal.contarUteis(this.ancora, u) - 1;
    return -(this.cal.contarUteis(u, this.ancora) - 1);
  }
}
