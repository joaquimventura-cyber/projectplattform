import { describe, expect, it } from "vitest";
import { pode, veTodosOsProjetos } from "./permissoes";
import { gerarHash, verificarSenha } from "./senha";

describe("senha", () => {
  it("verifica a palavra-passe correcta e rejeita as outras", async () => {
    const h = await gerarHash("uma-senha-longa");
    expect(h.startsWith("scrypt$")).toBe(true);
    expect(await verificarSenha("uma-senha-longa", h)).toBe(true);
    expect(await verificarSenha("outra-senha", h)).toBe(false);
    expect(await verificarSenha("x", null)).toBe(false);
    expect(await verificarSenha("x", "lixo")).toBe(false);
  });

  it("usa um sal diferente em cada hash", async () => {
    expect(await gerarHash("igual")).not.toBe(await gerarHash("igual"));
  });
});

describe("pode", () => {
  it("segue a matriz de permissões do documento de requisitos", () => {
    // Gerente do projecto
    expect(pode("editar_projeto", "MEMBRO", ["GERENTE"])).toBe(true);
    expect(pode("registar_evm", "MEMBRO", ["GERENTE"])).toBe(true);
    expect(pode("aprovar", "MEMBRO", ["GERENTE"])).toBe(false);
    // Patrocinador
    expect(pode("aprovar", "MEMBRO", ["PATROCINADOR"])).toBe(true);
    expect(pode("editar_projeto", "MEMBRO", ["PATROCINADOR"])).toBe(false);
    expect(pode("ver_projeto", "MEMBRO", ["PATROCINADOR"])).toBe(true);
    // Equipa
    expect(pode("atualizar_progresso", "MEMBRO", ["EQUIPA"])).toBe(true);
    expect(pode("registar_evm", "MEMBRO", ["EQUIPA"])).toBe(false);
    // Admin da organização: edita, mas não aprova nem regista EVM
    expect(pode("editar_projeto", "ADMIN")).toBe(true);
    expect(pode("aprovar", "ADMIN")).toBe(false);
    expect(pode("registar_evm", "ADMIN")).toBe(false);
    // PMO da organização: tudo
    expect(pode("aprovar", "PMO")).toBe(true);
    expect(pode("registar_evm", "PMO")).toBe(true);
    // Sem papel no projecto: não vê
    expect(pode("ver_projeto", "MEMBRO", [])).toBe(false);
  });

  it("só admin e PMO vêem o portfólio e todos os projectos", () => {
    expect(pode("ver_portfolio", "PMO")).toBe(true);
    expect(pode("ver_portfolio", "MEMBRO", ["GERENTE"])).toBe(false);
    expect(veTodosOsProjetos("ADMIN")).toBe(true);
    expect(veTodosOsProjetos("MEMBRO")).toBe(false);
  });
});

describe("convites", () => {
  it("gera tokens únicos e guarda só o hash", async () => {
    const { novoToken, hashToken } = await import("./convites");
    const a = novoToken();
    const b = novoToken();
    expect(a.token).not.toBe(b.token);
    expect(a.hash).toBe(hashToken(a.token));
    expect(a.hash).not.toContain(a.token);
    expect(a.token.length).toBeGreaterThanOrEqual(40);
  });

  it("calcula o estado do convite", async () => {
    const { estadoConvite } = await import("./convites");
    const agora = new Date("2027-01-10T12:00:00Z");
    const base = { aceiteEm: null, revogadoEm: null, expiraEm: new Date("2027-01-11T00:00:00Z") };
    expect(estadoConvite(base, agora)).toBe("pendente");
    expect(estadoConvite({ ...base, expiraEm: new Date("2027-01-10T00:00:00Z") }, agora)).toBe("expirado");
    expect(estadoConvite({ ...base, revogadoEm: agora }, agora)).toBe("revogado");
    expect(estadoConvite({ ...base, aceiteEm: agora }, agora)).toBe("aceite");
  });

  it("só o administrador gere a organização", async () => {
    const { podeGerirOrganizacao } = await import("./permissoes");
    expect(podeGerirOrganizacao("ADMIN")).toBe(true);
    expect(podeGerirOrganizacao("PMO")).toBe(false);
    expect(podeGerirOrganizacao("MEMBRO")).toBe(false);
  });
});
