/**
 * Matriz de permissões por projecto (documento de requisitos, secção
 * "Requisitos não funcionais e permissões").
 */
export type PapelOrg = "ADMIN" | "PMO" | "MEMBRO";
export type PapelProjeto = "GERENTE" | "PATROCINADOR" | "PMO" | "EQUIPA" | "PRODUCT_OWNER" | "COMITE";

export type Acao =
  | "criar_projeto"
  | "editar_projeto"
  | "aprovar"
  | "registar_evm"
  | "atualizar_progresso"
  | "configurar_alertas"
  | "ver_projeto"
  | "ver_portfolio";

type Papel = "ADMIN_ORG" | "PMO" | "GERENTE" | "PATROCINADOR" | "EQUIPA";

const MATRIZ: Record<Acao, Papel[]> = {
  criar_projeto: ["ADMIN_ORG", "PMO", "GERENTE"],
  editar_projeto: ["ADMIN_ORG", "PMO", "GERENTE"],
  aprovar: ["PMO", "PATROCINADOR"],
  registar_evm: ["PMO", "GERENTE"],
  atualizar_progresso: ["PMO", "GERENTE", "EQUIPA"],
  configurar_alertas: ["ADMIN_ORG", "PMO", "GERENTE"],
  ver_projeto: ["ADMIN_ORG", "PMO", "GERENTE", "PATROCINADOR", "EQUIPA"],
  ver_portfolio: ["ADMIN_ORG", "PMO"],
};

/** Converte os papéis guardados nos papéis da matriz. */
function papeisEfetivos(papelOrg: PapelOrg, papeisProjeto: PapelProjeto[]): Set<Papel> {
  const s = new Set<Papel>();
  if (papelOrg === "ADMIN") s.add("ADMIN_ORG");
  if (papelOrg === "PMO") s.add("PMO");
  for (const p of papeisProjeto) {
    if (p === "GERENTE") s.add("GERENTE");
    else if (p === "PMO") s.add("PMO");
    else if (p === "PATROCINADOR" || p === "COMITE") s.add("PATROCINADOR");
    else s.add("EQUIPA"); // EQUIPA e PRODUCT_OWNER
  }
  return s;
}

/**
 * Pode o utilizador fazer a acção? Para "criar_projeto" e "ver_portfolio"
 * os papéis de projecto não contam; qualquer membro da organização pode criar
 * um projecto e passa a ser o seu gerente.
 */
export function pode(acao: Acao, papelOrg: PapelOrg, papeisProjeto: PapelProjeto[] = []): boolean {
  if (acao === "criar_projeto") return true;
  const papeis = papeisEfetivos(papelOrg, acao === "ver_portfolio" ? [] : papeisProjeto);
  return MATRIZ[acao].some((p) => papeis.has(p));
}

/** Vê todos os projectos da organização (e não só aqueles em que é membro). */
export function veTodosOsProjetos(papelOrg: PapelOrg): boolean {
  return papelOrg === "ADMIN" || papelOrg === "PMO";
}

/** Convidar pessoas, mudar papéis na organização e desactivar contas. */
export function podeGerirOrganizacao(papelOrg: PapelOrg): boolean {
  return papelOrg === "ADMIN";
}

export const ROTULO_PAPEL_ORG: Record<PapelOrg, string> = {
  ADMIN: "Administrador",
  PMO: "PMO",
  MEMBRO: "Membro",
};

export const ROTULO_PAPEL_PROJETO: Record<PapelProjeto, string> = {
  GERENTE: "Gerente",
  PATROCINADOR: "Patrocinador",
  PMO: "PMO",
  EQUIPA: "Equipa",
  PRODUCT_OWNER: "Product owner",
  COMITE: "Comité diretivo",
};
