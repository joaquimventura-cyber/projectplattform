import "server-only";
import { redirect } from "next/navigation";
import { cache } from "react";
import { db } from "@/lib/db";
import { type Acao, pode } from "./permissoes";
import { obterSessao } from "./sessao";

export type UtilizadorAtual = {
  id: string;
  nome: string;
  email: string;
  papelOrg: "ADMIN" | "PMO" | "MEMBRO";
  organizacaoId: string;
  organizacaoNome: string;
  calendarioPadraoId: string | null;
};

/** Utilizador autenticado, ou null. Lê a sessão uma vez por pedido. */
export const utilizadorOpcional = cache(async (): Promise<UtilizadorAtual | null> => {
  const sessao = await obterSessao();
  if (!sessao.utilizadorId) return null;
  const u = await db.utilizador.findUnique({
    where: { id: sessao.utilizadorId },
    include: { organizacao: true },
  });
  if (!u || !u.ativo) return null;
  return {
    id: u.id, nome: u.nome, email: u.email, papelOrg: u.papelOrg,
    organizacaoId: u.organizacaoId, organizacaoNome: u.organizacao.nome,
    calendarioPadraoId: u.organizacao.calendarioPadraoId,
  };
});

/** Utilizador autenticado; sem sessão válida, apaga o cookie e vai para /entrar. */
export async function utilizadorAtual(): Promise<UtilizadorAtual> {
  const u = await utilizadorOpcional();
  if (!u) redirect("/sessao-expirada");
  return u;
}

export class SemPermissao extends Error {
  constructor() {
    super("Sem permissão para esta acção.");
  }
}

/**
 * Carrega um projecto da organização do utilizador e verifica a permissão.
 * Devolve null se o projecto não existir (ou não for visível), e lança
 * SemPermissao se existir mas a acção não for permitida.
 */
export async function projetoComPermissao(projetoId: string, acao: Acao) {
  const u = await utilizadorAtual();
  const projeto = await db.projeto.findFirst({
    where: { id: projetoId, organizacaoId: u.organizacaoId },
    include: { membros: { where: { utilizadorId: u.id }, select: { papel: true } } },
  });
  if (!projeto) return null;
  const papeis = projeto.membros.map((m) => m.papel);
  if (!pode("ver_projeto", u.papelOrg, papeis)) return null;
  if (!pode(acao, u.papelOrg, papeis)) throw new SemPermissao();
  return { utilizador: u, projeto, papeis };
}
