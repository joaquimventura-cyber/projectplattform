/**
 * Controle EVM (aba 07). Todos os valores são acumulados até ao fim do período.
 */
export type MetodoEv = "AVANCO" | "EV_INFORMADO";

export interface MedicaoEntrada {
  periodo: number;
  metodo: MetodoEv;
  acAcumulado: number | null;
  evInformado?: number | null;
  /** 0 a 100. */
  avancoValidadoPct?: number | null;
}

export type Leitura =
  | "Sem registro"
  | "Dados inválidos"
  | "Custo e prazo dentro do plano"
  | "Acima do custo, prazo em dia"
  | "Dentro do custo, atrasado"
  | "Acima do custo e atrasado";

export interface MedicaoCalculada {
  periodo: number;
  pv: number;
  ev: number | null;
  ac: number | null;
  cv: number | null;
  sv: number | null;
  cpi: number | null;
  spi: number | null;
  eac: number | null;
  vac: number | null;
  valido: boolean;
  /** "OK", "Sem registro" ou o campo a rever. */
  validacao: string;
  leitura: Leitura;
  acaoSugerida: string;
}

const ACOES: Record<Leitura, string> = {
  "Sem registro": "Registar AC e o avanço do período.",
  "Dados inválidos": "Corrigir os dados do período antes de analisar.",
  "Custo e prazo dentro do plano": "Manter o plano e a monitorização.",
  "Acima do custo, prazo em dia": "Rever custos, produtividade e uso da reserva.",
  "Dentro do custo, atrasado": "Recuperar prazo: rever caminho crítico e recursos.",
  "Acima do custo e atrasado": "Plano de recuperação de custo e prazo; escalar ao patrocinador.",
};

const r2 = (v: number) => Math.round(v * 100) / 100;

/**
 * @param bac orçamento base (linha de base activa)
 * @param pvAcumulado PV acumulado por período (índice 0 = período 1)
 */
export function calcularEvm(
  bac: number,
  pvAcumulado: number[],
  medicoes: MedicaoEntrada[],
): MedicaoCalculada[] {
  const ordenadas = [...medicoes].sort((a, b) => a.periodo - b.periodo);
  const resultado: MedicaoCalculada[] = [];
  let anterior: { ev: number; ac: number } | null = null;

  for (const m of ordenadas) {
    const pv = r2(pvAcumulado[m.periodo - 1] ?? pvAcumulado.at(-1) ?? 0);
    const ac = m.acAcumulado;
    const ev =
      m.metodo === "EV_INFORMADO"
        ? (m.evInformado ?? null)
        : m.avancoValidadoPct == null ? null : (bac * m.avancoValidadoPct) / 100;

    let validacao = "OK";
    if (ac == null && ev == null) validacao = "Sem registro";
    else if (ac == null) validacao = "Informe o AC acumulado";
    else if (ev == null) validacao = m.metodo === "EV_INFORMADO" ? "Informe o EV" : "Informe o avanço validado";
    else if (ac < 0) validacao = "AC não pode ser negativo";
    else if (ev < 0 || ev > bac + 0.005) validacao = "EV deve estar entre 0 e o BAC";
    else if (m.metodo === "AVANCO" && (m.avancoValidadoPct! < 0 || m.avancoValidadoPct! > 100))
      validacao = "Avanço deve estar entre 0% e 100%";
    else if (anterior && (ac < anterior.ac || ev < anterior.ev))
      validacao = "Valores acumulados não podem diminuir";

    const valido = validacao === "OK";
    const cpi = valido && ac! > 0 ? ev! / ac! : null;
    const spi = valido && pv > 0 ? ev! / pv : null;
    const eac = cpi !== null && cpi > 0 ? bac / cpi : null;

    let leitura: Leitura;
    if (validacao === "Sem registro") leitura = "Sem registro";
    else if (!valido) leitura = "Dados inválidos";
    else {
      const custoMal = cpi !== null && r2(cpi) < 1;
      const prazoMal = spi !== null && r2(spi) < 1;
      leitura = custoMal && prazoMal ? "Acima do custo e atrasado"
        : custoMal ? "Acima do custo, prazo em dia"
        : prazoMal ? "Dentro do custo, atrasado"
        : "Custo e prazo dentro do plano";
    }

    resultado.push({
      periodo: m.periodo,
      pv,
      ev: ev === null ? null : r2(ev),
      ac: ac === null ? null : r2(ac),
      cv: valido ? r2(ev! - ac!) : null,
      sv: valido ? r2(ev! - pv) : null,
      cpi, spi, eac,
      vac: eac === null ? null : bac - eac,
      valido, validacao, leitura,
      acaoSugerida: ACOES[leitura],
    });
    if (valido) anterior = { ev: ev!, ac: ac! };
  }
  return resultado;
}

/** O resumo e o painel usam sempre o último período válido. */
export function ultimoValido(medicoes: MedicaoCalculada[]): MedicaoCalculada | null {
  return [...medicoes].reverse().find((m) => m.valido) ?? null;
}
