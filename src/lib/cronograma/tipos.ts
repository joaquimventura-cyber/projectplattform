import { z } from "zod";

/** Uma linha do cronograma como o ecrã a edita. Campos numéricos chegam como texto. */
export const esquemaLinha = z.object({
  id: z.uuid().optional(),
  idExibicao: z.number().int().positive(),
  edt: z.string().trim().max(50),
  nome: z.string().trim().max(300),
  duracaoDias: z.string().trim().max(10),
  inicioMinimo: z.string().trim().max(10),
  terminoInformado: z.string().trim().max(10),
  predecessoras: z.string().trim().max(200),
  recursos: z.string().trim().max(300),
  custo: z.string().trim().max(30),
  marco: z.boolean(),
  pctConcluido: z.string().trim().max(10),
  extras: z.record(z.string(), z.string().max(500)),
});
export type LinhaCronograma = z.infer<typeof esquemaLinha>;

export const esquemaGuardar = z.object({ linhas: z.array(esquemaLinha).max(2000) });

export type Calculado = {
  inicio: string | null;
  termino: string | null;
  duracao: number | null;
  custo: number;
  tipo: "RESUMO" | "ATIVIDADE" | "MARCO";
  folga: number | null;
  critica: boolean;
  nivel: number;
};

export type Coluna = {
  id: string;
  nome: string;
  tipo: "TEXTO" | "NUMERO" | "DATA" | "LISTA";
  opcoes: string[];
};

export type ErroLinha = { idExibicao: number | null; mensagem: string };

export const esquemaColuna = z.object({
  nome: z.string().trim().min(1, "Indique o nome da coluna").max(60),
  tipo: z.enum(["TEXTO", "NUMERO", "DATA", "LISTA"]),
  opcoes: z
    .string()
    .optional()
    .transform((v) => (v ?? "").split(/[;\n]/).map((o) => o.trim()).filter(Boolean).slice(0, 50)),
});

/** Número em formato pt ("1.234,56") ou en ("1234.56"); "" → null. */
export function lerNumero(v: string): number | null | "invalido" {
  const t = v.trim().replace(/\s/g, "");
  if (!t) return null;
  const normal = t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t;
  const n = Number(normal);
  return Number.isFinite(n) ? n : "invalido";
}
