import type { DependenciaEntrada, TipoDependencia } from "./cronograma";

const SINONIMOS: Record<string, TipoDependencia> = {
  TI: "TI", FS: "TI", FI: "TI", FC: "TI",
  II: "II", SS: "II", CC: "II",
  TT: "TT", FF: "TT",
  IT: "IT", SF: "IT",
};

const RE_ITEM = /^(\d+)\s*([A-Za-z]{2})?\s*(?:([+-])\s*(\d+)\s*(?:d|dias?|du)?)?$/i;

export type ResultadoPredecessoras =
  | { ok: true; valor: DependenciaEntrada[] }
  | { ok: false; erro: string };

/**
 * Lê predecessoras no formato do Excel e do MS Project:
 * "2", "2;3", "3II+1", "4TT-2", "5FS+3d". Separadores ";" ou ",".
 */
export function lerPredecessoras(texto: string | null | undefined): ResultadoPredecessoras {
  const t = (texto ?? "").trim();
  if (!t) return { ok: true, valor: [] };
  const valor: DependenciaEntrada[] = [];
  const vistos = new Set<number>();
  for (const parte of t.split(/[;,]/).map((p) => p.trim()).filter(Boolean)) {
    const m = RE_ITEM.exec(parte);
    if (!m) return { ok: false, erro: `Predecessora inválida: "${parte}"` };
    const tipo = m[2] ? SINONIMOS[m[2].toUpperCase()] : "TI";
    if (!tipo) return { ok: false, erro: `Tipo de ligação desconhecido: "${m[2]}" (use TI, II, TT ou IT)` };
    const id = Number(m[1]);
    if (vistos.has(id)) return { ok: false, erro: `Predecessora ${id} repetida` };
    vistos.add(id);
    const lag = m[3] ? Number(m[4]) * (m[3] === "-" ? -1 : 1) : 0;
    valor.push({ predecessora: id, tipo, defasagemDias: lag });
  }
  return { ok: true, valor };
}

/** Escreve as predecessoras no mesmo formato (TI sem defasagem fica só com o número). */
export function escreverPredecessoras(deps: DependenciaEntrada[]): string {
  return deps
    .map((d) => {
      const tipo = d.tipo ?? "TI";
      const lag = d.defasagemDias ?? 0;
      if (tipo === "TI" && lag === 0) return String(d.predecessora);
      return `${d.predecessora}${tipo}${lag === 0 ? "" : lag > 0 ? `+${lag}` : lag}`;
    })
    .join(";");
}

/** EDT seguinte ao mesmo nível: 1.2.3 → 1.2.4. */
export function proximoEdt(edt: string): string {
  const partes = edt.split(".");
  partes[partes.length - 1] = String(Number(partes.at(-1)) + 1);
  return partes.join(".");
}
