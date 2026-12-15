"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { db } from "@/lib/db";
import {
  comErro,
  type EstadoFormulario,
  esquemaNovoProjeto,
  esquemaTap,
  lerFormulario,
  paraData,
} from "@/lib/projetos/esquemas";
import { projetoComPermissao, SemPermissao, utilizadorAtual } from "@/lib/auth/dal";
import { esquemaMembroProjeto } from "@/lib/auth/esquemas";

export async function criarProjeto(_: EstadoFormulario, formData: FormData): Promise<EstadoFormulario> {
  const r = esquemaNovoProjeto.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  const u = await utilizadorAtual();
  const indicadores = await db.indicador.findMany();

  const projeto = await db.projeto.create({
    data: {
      organizacaoId: u.organizacaoId,
      nome: r.data.nome,
      metodologia: r.data.metodologia,
      moedaProjeto: r.data.moedaProjeto,
      moedaReporte: r.data.moedaReporte,
      calendarioId: u.calendarioPadraoId,
      membros: { create: { utilizadorId: u.id, papel: "GERENTE", recebeAlertas: true } },
      termoAbertura: { create: { inicioReferencia: paraData(r.data.inicioReferencia) } },
      metas: {
        create: indicadores.map((i) => ({
          indicadorCodigo: i.codigo,
          meta: i.metaPadrao,
          limiteCritico: i.limitePadrao,
          alertaEmail: i.alertaPadrao,
        })),
      },
    },
  });
  revalidatePath("/projetos");
  redirect(`/projetos/${projeto.id}`);
}

export async function guardarTap(
  projetoId: string,
  _: EstadoFormulario,
  formData: FormData,
): Promise<EstadoFormulario> {
  const r = esquemaTap.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  let acesso;
  try {
    acesso = await projetoComPermissao(projetoId, "editar_projeto");
  } catch (e) {
    if (e instanceof SemPermissao) return comErro(formData, { mensagem: e.message });
    throw e;
  }
  if (!acesso) return comErro(formData, { mensagem: "Projecto não encontrado." });

  const { nome, inicioReferencia, dataEntregaComprometida, ...texto } = r.data;
  const dados = {
    ...texto,
    inicioReferencia: paraData(inicioReferencia),
    dataEntregaComprometida: paraData(dataEntregaComprometida),
  };
  await db.$transaction([
    db.projeto.update({ where: { id: projetoId }, data: { nome } }),
    db.termoAbertura.upsert({
      where: { projetoId },
      update: dados,
      create: { projetoId, ...dados },
    }),
  ]);
  revalidatePath(`/projetos/${projetoId}`);
  revalidatePath("/projetos");
  return { ok: true, mensagem: "Termo de Abertura guardado." };
}

async function acessoParaEditar(projetoId: string) {
  try {
    return await projetoComPermissao(projetoId, "editar_projeto");
  } catch (e) {
    if (e instanceof SemPermissao) return null;
    throw e;
  }
}

export async function adicionarMembro(
  projetoId: string,
  _: EstadoFormulario,
  formData: FormData,
): Promise<EstadoFormulario> {
  const acesso = await acessoParaEditar(projetoId);
  if (!acesso) return comErro(formData, { mensagem: "Sem permissão para gerir os membros deste projecto." });
  const r = esquemaMembroProjeto.safeParse(lerFormulario(formData));
  if (!r.success) return comErro(formData, { erros: z.flattenError(r.error).fieldErrors });
  const pessoa = await db.utilizador.findFirst({
    where: { id: r.data.utilizadorId, organizacaoId: acesso.utilizador.organizacaoId, ativo: true },
  });
  if (!pessoa) return comErro(formData, { erros: { utilizadorId: ["Pessoa não encontrada na organização."] } });
  const existe = await db.membroProjeto.findUnique({
    where: { projetoId_utilizadorId_papel: { projetoId, utilizadorId: pessoa.id, papel: r.data.papel } },
  });
  if (existe) return comErro(formData, { mensagem: "Esta pessoa já tem este papel no projecto." });
  await db.membroProjeto.create({
    data: { projetoId, utilizadorId: pessoa.id, papel: r.data.papel, recebeAlertas: r.data.recebeAlertas },
  });
  revalidatePath(`/projetos/${projetoId}`);
  return { ok: true, mensagem: `${pessoa.nome} adicionado.` };
}

export async function removerMembro(projetoId: string, membroId: string) {
  const acesso = await acessoParaEditar(projetoId);
  if (!acesso) return;
  const membro = await db.membroProjeto.findFirst({ where: { id: membroId, projetoId } });
  if (!membro) return;
  if (membro.papel === "GERENTE") {
    const gerentes = await db.membroProjeto.count({ where: { projetoId, papel: "GERENTE" } });
    if (gerentes <= 1) return; // o projecto fica sempre com um gerente
  }
  await db.membroProjeto.delete({ where: { id: membro.id } });
  revalidatePath(`/projetos/${projetoId}`);
}
