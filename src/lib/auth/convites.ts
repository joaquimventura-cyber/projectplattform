import { createHash, randomBytes } from "node:crypto";

export const VALIDADE_CONVITE_DIAS = 7;

/** Token enviado ao convidado (só aparece uma vez) e o hash que fica na base de dados. */
export function novoToken(): { token: string; hash: string } {
  const token = randomBytes(32).toString("base64url");
  return { token, hash: hashToken(token) };
}

export function hashToken(token: string): string {
  return createHash("sha256").update(token).digest("hex");
}

export type EstadoConvite = "pendente" | "aceite" | "revogado" | "expirado";

export function estadoConvite(
  c: { aceiteEm: Date | null; revogadoEm: Date | null; expiraEm: Date },
  agora: Date,
): EstadoConvite {
  if (c.aceiteEm) return "aceite";
  if (c.revogadoEm) return "revogado";
  if (c.expiraEm <= agora) return "expirado";
  return "pendente";
}
