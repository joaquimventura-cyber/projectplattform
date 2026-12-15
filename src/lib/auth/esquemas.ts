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
