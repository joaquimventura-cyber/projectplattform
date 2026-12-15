export type Sentido = "MAIOR_MELHOR" | "MENOR_MELHOR";
export type Situacao = "OK" | "Atenção" | "Crítico" | "Sem dados" | "n.a.";
export type LetraMetodologia = "P" | "S" | "K" | "H";

export const LETRA_METODOLOGIA = {
  PREDITIVA: "P",
  SCRUM: "S",
  KANBAN: "K",
  HIBRIDA: "H",
} as const satisfies Record<string, LetraMetodologia>;

/**
 * Situação de um indicador (Painel de Controle, coluna H):
 * ↑ OK se valor ≥ meta, Crítico se valor ≤ limite, senão Atenção; ↓ ao contrário.
 */
export function situacao(
  valor: number | null | undefined,
  meta: number,
  limite: number,
  sentido: Sentido,
  aplicavel = true,
): Situacao {
  if (!aplicavel) return "n.a.";
  if (valor == null || Number.isNaN(valor)) return "Sem dados";
  if (sentido === "MAIOR_MELHOR") {
    if (valor >= meta) return "OK";
    return valor <= limite ? "Crítico" : "Atenção";
  }
  if (valor <= meta) return "OK";
  return valor >= limite ? "Crítico" : "Atenção";
}

export function aplicaA(metodologias: string, letra: LetraMetodologia): boolean {
  return metodologias.includes(letra);
}
