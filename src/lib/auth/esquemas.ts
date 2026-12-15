import { z } from "zod";

const email = z.string().trim().toLowerCase().pipe(z.email("E-mail inválido"));

export const esquemaEntrar = z.object({
  email,
  senha: z.string().min(1, "Indique a palavra-passe"),
});

export const esquemaRegistar = z.object({
  organizacao: z.string().trim().min(1, "Indique o nome da organização").max(200),
  nome: z.string().trim().min(1, "Indique o seu nome").max(200),
  email,
  senha: z.string().min(10, "Use pelo menos 10 caracteres").max(200),
});

export const esquemaConvite = z.object({
  email,
  papelOrg: z.enum(["ADMIN", "PMO", "MEMBRO"]),
});

export const esquemaAceitarConvite = z.object({
  token: z.string().min(20),
  nome: z.string().trim().min(1, "Indique o seu nome").max(200),
  senha: z.string().min(10, "Use pelo menos 10 caracteres").max(200),
});

export const esquemaPapelOrg = z.object({
  utilizadorId: z.uuid(),
  papelOrg: z.enum(["ADMIN", "PMO", "MEMBRO"]),
});

export const esquemaMembroProjeto = z.object({
  utilizadorId: z.uuid("Escolha uma pessoa"),
  papel: z.enum(["GERENTE", "PATROCINADOR", "PMO", "EQUIPA", "PRODUCT_OWNER", "COMITE"]),
  recebeAlertas: z
    .string()
    .optional()
    .transform((v) => v === "on"),
});
