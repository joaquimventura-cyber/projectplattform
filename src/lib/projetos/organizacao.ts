import "server-only";
import { db } from "@/lib/db";

/**
 * Organização da sessão. Enquanto não houver login (próxima entrega),
 * usa a organização criada pelo seed.
 */
export async function organizacaoAtual() {
  const org = await db.organizacao.findFirst({ orderBy: { criadoEm: "asc" } });
  if (!org) throw new Error("Nenhuma organização encontrada. Execute `npm run db:seed`.");
  return org;
}
