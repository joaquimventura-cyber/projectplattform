import { z } from "zod";

const textoOpcional = z
  .string()
  .trim()
  .transform((v) => (v === "" ? null : v))
  .nullable()
  .optional();

const dataOpcional = z
  .string()
  .trim()
  .transform((v) => (v === "" ? null : v))
  .pipe(z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Data inválida").nullable())
  .nullable()
  .optional();

const moeda = z.string().trim().toUpperCase().regex(/^[A-Z]{3}$/, "Use o código ISO de 3 letras");

export const METODOLOGIAS = {
  PREDITIVA: "Preditiva (cascata)",
  SCRUM: "Scrum",
  KANBAN: "Kanban",
  HIBRIDA: "Híbrida",
} as const;

export const esquemaNovoProjeto = z.object({
  nome: z.string().trim().min(1, "Indique o nome do projecto").max(200),
  metodologia: z.enum(["PREDITIVA", "SCRUM", "KANBAN", "HIBRIDA"]),
  moedaProjeto: moeda,
  moedaReporte: moeda,
  inicioReferencia: dataOpcional,
});

export const esquemaTap = z.object({
  nome: z.string().trim().min(1, "Indique o nome do projecto").max(200),
  elaboradoPor: textoOpcional,
  organizacaoContexto: textoOpcional,
  problema: textoOpcional,
  objetivo: textoOpcional,
  beneficio: textoOpcional,
  escopoIncluido: textoOpcional,
  exclusoes: textoOpcional,
  stakeholders: textoOpcional,
  patrocinador: textoOpcional,
  gerente: textoOpcional,
  premissas: textoOpcional,
  restricoes: textoOpcional,
  criteriosSucesso: textoOpcional,
  horizonteMeses: z
    .string()
    .trim()
    .transform((v) => (v === "" ? null : Number(v)))
    .pipe(z.number().int("Use um número inteiro").min(1).max(240).nullable())
    .optional(),
  inicioReferencia: dataOpcional,
  dataEntregaComprometida: dataOpcional,
});

export type EstadoFormulario = {
  erros?: Record<string, string[] | undefined>;
  mensagem?: string;
  ok?: boolean;
  /** Valores enviados, para o formulário não perder o que foi escrito após um erro. */
  valores?: Record<string, string>;
};

/** Estado de erro com os valores enviados (sem palavras-passe). */
export function comErro(formData: FormData, estado: Omit<EstadoFormulario, "valores">): EstadoFormulario {
  const valores = lerFormulario(formData);
  delete valores.senha;
  for (const k of Object.keys(valores)) if (k.startsWith("$ACTION")) delete valores[k];
  return { ...estado, valores };
}

export function lerFormulario(formData: FormData): Record<string, string> {
  const o: Record<string, string> = {};
  for (const [k, v] of formData.entries()) if (typeof v === "string") o[k] = v;
  return o;
}

export function paraData(v: string | null | undefined): Date | null {
  return v ? new Date(`${v}T00:00:00.000Z`) : null;
}

export function deData(d: Date | null | undefined): string {
  return d ? d.toISOString().slice(0, 10) : "";
}
