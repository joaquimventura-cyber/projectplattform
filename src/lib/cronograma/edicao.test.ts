import { describe, expect, it } from "vitest";
import { adicionarNoFim, adicionarSubtarefa, apagarLinha, avancarNivel, inserirAbaixo, linhaVazia, recuarNivel } from "./edicao";

const montar = (...edts: string[]) => edts.map((e, i) => linhaVazia(i + 1, e));
const edts = (l: { edt: string }[]) => l.map((x) => x.edt);

describe("edição do cronograma", () => {
  it("acrescenta no fim com ID e EDT seguintes", () => {
    const r = adicionarNoFim(montar("1", "1.1", "2"));
    expect(r.at(-1)).toMatchObject({ idExibicao: 4, edt: "3" });
    expect(adicionarNoFim([])[0]).toMatchObject({ idExibicao: 1, edt: "1" });
  });

  it("insere abaixo, depois das subtarefas, e renumera as irmãs", () => {
    const r = inserirAbaixo(montar("1", "1.1", "1.2", "1.2.1", "1.3", "2"), 2);
    expect(edts(r)).toEqual(["1", "1.1", "1.2", "1.2.1", "1.3", "1.4", "2"]);
    expect(r[4].idExibicao).toBe(7);
  });

  it("acrescenta subtarefa como último filho", () => {
    const r = adicionarSubtarefa(montar("1", "1.1", "1.2", "2"), 0);
    expect(edts(r)).toEqual(["1", "1.1", "1.2", "1.3", "2"]);
    expect(edts(adicionarSubtarefa(montar("1", "2"), 1))).toEqual(["1", "2", "2.1"]);
  });

  it("apaga com subtarefas, renumera e limpa predecessoras", () => {
    const base = montar("1", "1.1", "1.2", "1.2.1", "1.3", "2");
    base[4].predecessoras = "3;4II+1;2";
    const r = apagarLinha(base, 2);
    expect(edts(r)).toEqual(["1", "1.1", "1.2", "2"]);
    expect(r[2].predecessoras).toBe("2");
  });

  it("avança e recua de nível", () => {
    const a = avancarNivel(montar("1", "2", "2.1", "3"), 1);
    expect(edts(a)).toEqual(["1", "1.1", "1.1.1", "2"]);
    const b = recuarNivel(montar("1", "1.1", "1.2", "1.3", "2"), 2);
    expect(edts(b)).toEqual(["1", "1.1", "1.2", "2", "3"]);
    expect(b[3].idExibicao).toBe(3);
    expect(avancarNivel(montar("1"), 0)).toHaveLength(1);
  });
});
