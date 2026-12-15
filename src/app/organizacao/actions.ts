"use server";

import { revalidatePath } from "next/cache";
import { z } from "zod";
import { novoToken, VALIDADE_CONVITE_DIAS } from "@/lib/auth/convites";
import { utilizadorAtual } from "@/lib/auth/dal";
import { esquemaConvite, esquemaPapelOrg } from "@/lib/auth/esquemas";
import { podeGerirOrganizacao } from "@/lib/auth/permissoes";
import { db } from "@/lib/db";
import { comErro, type EstadoFormulario, lerFormulario } from "@/lib/projetos/esquemas";

export type EstadoConviteCriado = EstadoFormulario & { token?: string; email?: string };

async function administrador() {
  const u = await utilizadorAtual();
  return podeGerirOrganizacao(u.papelOrg) ? u : null;
}

export async function convidar(_: EstadoConviteCriado, formData: FormData): Promise<EstadoConviteCriado> {
  const u = await administrador();
  if (!u) return comErro(formData, { mensagem: "Só o administrador pode convidar pessoas." });
  const r = esquemaConvite.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });

  const existente = await db.utilizador.findUnique({ where: { email: r.data.email } });
  if (existente)
    return comErro(formData, {
      erros: {
        email: [
          existente.organizacaoId === u.organizacaoId
            ? "Esta pessoa já é membro da organização."
            : "Este e-mail já tem conta noutra organização.",
        ],
      },
    });

  const { token, hash } = novoToken();
  await db.$transaction([
    // Um convite novo substitui os pendentes para o mesmo e-mail.
    db.convite.updateMany({
      where: { organizacaoId: u.organizacaoId, email: r.data.email, aceiteEm: null, revogadoEm: null },
      data: { revogadoEm: new Date() },
    }),
    db.convite.create({
      data: {
        organizacaoId: u.organizacaoId,
        email: r.data.email,
        papelOrg: r.data.papelOrg,
        tokenHash: hash,
        expiraEm: new Date(Date.now() + VALIDADE_CONVITE_DIAS * 86_400_000),
        criadoPorId: u.id,
      },
    }),
  ]);
  revalidatePath("/organizacao");
  return { ok: true, token, email: r.data.email };
}

export async function revogarConvite(conviteId: string) {
  const u = await administrador();
  if (!u) return;
  await db.convite.updateMany({
    where: { id: conviteId, organizacaoId: u.organizacaoId, aceiteEm: null, revogadoEm: null },
    data: { revogadoEm: new Date() },
  });
  revalidatePath("/organizacao");
}

export async function mudarPapelOrg(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const u = await administrador();
  if (!u) return { mensagem: "Só o administrador pode mudar papéis." };
  const r = esquemaPapelOrg.safeParse(lerFormulario(formData));
  if (!r.success) return { mensagem: "Dados inválidos." };
  const alvo = await db.utilizador.findFirst({ where: { id: r.data.utilizadorId, organizacaoId: u.organizacaoId } });
  if (!alvo) return { mensagem: "Pessoa não encontrada." };
  if (alvo.papelOrg === "ADMIN" && r.data.papelOrg !== "ADMIN" && (await contarAdmins(u.organizacaoId)) <= 1)
    return { mensagem: "A organização precisa de pelo menos um administrador activo." };
  await db.utilizador.update({ where: { id: alvo.id }, data: { papelOrg: r.data.papelOrg } });
  revalidatePath("/organizacao");
  return { ok: true, mensagem: "Papel actualizado." };
}

export async function alternarAtivo(utilizadorId: string) {
  const u = await administrador();
  if (!u || utilizadorId === u.id) return;
  const alvo = await db.utilizador.findFirst({ where: { id: utilizadorId, organizacaoId: u.organizacaoId } });
  if (!alvo) return;
  if (alvo.ativo && alvo.papelOrg === "ADMIN" && (await contarAdmins(u.organizacaoId)) <= 1) return;
  await db.utilizador.update({ where: { id: alvo.id }, data: { ativo: !alvo.ativo } });
  revalidatePath("/organizacao");
}

function contarAdmins(organizacaoId: string) {
  return db.utilizador.count({ where: { organizacaoId, papelOrg: "ADMIN", ativo: true } });
}
