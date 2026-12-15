"use server";

import { redirect } from "next/navigation";
import { z } from "zod";
import { estadoConvite, hashToken } from "@/lib/auth/convites";
import { esquemaAceitarConvite, esquemaEntrar, esquemaRegistar } from "@/lib/auth/esquemas";
import { gerarHash, verificarSenha } from "@/lib/auth/senha";
import { obterSessao } from "@/lib/auth/sessao";
import { db } from "@/lib/db";
import { comErro, type EstadoFormulario, lerFormulario } from "@/lib/projetos/esquemas";

// Hash fixo para gastar o mesmo tempo quando o e-mail não existe.
const HASH_FALSO = "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$" + "A".repeat(86) + "==";

export async function entrar(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const r = esquemaEntrar.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  const u = await db.utilizador.findUnique({ where: { email: r.data.email } });
  const ok = await verificarSenha(r.data.senha, u?.senhaHash ?? HASH_FALSO);
  if (!u || !ok || !u.ativo) return comErro(formData, { mensagem: "E-mail ou palavra-passe incorrectos." });
  const sessao = await obterSessao();
  sessao.utilizadorId = u.id;
  await sessao.save();
  redirect("/projetos");
}

export async function registar(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const r = esquemaRegistar.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  if (await db.utilizador.findUnique({ where: { email: r.data.email } }))
    return comErro(formData, { erros: { email: ["Já existe uma conta com este e-mail."] } });

  const senhaHash = await gerarHash(r.data.senha);
  const utilizador = await db.$transaction(async (tx) => {
    const org = await tx.organizacao.create({ data: { nome: r.data.organizacao } });
    const cal = await tx.calendario.create({ data: { organizacaoId: org.id, nome: "Segunda a sexta" } });
    await tx.organizacao.update({ where: { id: org.id }, data: { calendarioPadraoId: cal.id } });
    return tx.utilizador.create({
      data: { organizacaoId: org.id, nome: r.data.nome, email: r.data.email, senhaHash, papelOrg: "ADMIN" },
    });
  });
  const sessao = await obterSessao();
  sessao.utilizadorId = utilizador.id;
  await sessao.save();
  redirect("/projetos");
}

export async function sair() {
  const sessao = await obterSessao();
  sessao.destroy();
  redirect("/entrar");
}

export async function aceitarConvite(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const r = esquemaAceitarConvite.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  const convite = await db.convite.findUnique({ where: { tokenHash: hashToken(r.data.token) } });
  if (!convite || estadoConvite(convite, new Date()) !== "pendente")
    return comErro(formData, { mensagem: "Este convite já não é válido. Peça um novo ao administrador." });
  if (await db.utilizador.findUnique({ where: { email: convite.email } }))
    return comErro(formData, { mensagem: "Já existe uma conta com este e-mail. Entre com ela." });

  const senhaHash = await gerarHash(r.data.senha);
  const utilizador = await db.$transaction(async (tx) => {
    // Marca o convite como aceite só se ainda estiver pendente (evita uso duplo em paralelo).
    const marcado = await tx.convite.updateMany({
      where: { id: convite.id, aceiteEm: null, revogadoEm: null },
      data: { aceiteEm: new Date() },
    });
    if (marcado.count !== 1) return null;
    return tx.utilizador.create({
      data: {
        organizacaoId: convite.organizacaoId,
        nome: r.data.nome,
        email: convite.email,
        senhaHash,
        papelOrg: convite.papelOrg,
      },
    });
  });
  if (!utilizador) return comErro(formData, { mensagem: "Este convite já foi usado." });
  const sessao = await obterSessao();
  sessao.utilizadorId = utilizador.id;
  await sessao.save();
  redirect("/projetos");
}
