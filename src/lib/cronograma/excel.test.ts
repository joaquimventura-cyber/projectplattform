import { describe, expect, it } from "vitest";
import { lerPredecessoras } from "../calc/predecessoras";
import { type Celula, escolherFolha, lerData, lerFolhaCronograma, normalizarPredecessoras } from "./excel";

const CAB: Celula[] = [
  "Id", "Nível", "EDT", "Nome da tarefa", "Duração informada", "Início mínimo (opcional)",
  "Término informado (opcional)", "Predecessoras", "Nomes dos recursos", "Custo total automático",
  "Marco", "% concluída", "Validação das datas", "Predecessora 1: token", "Responsável", "Custo informado da atividade",
];
const linha = (...v: Celula[]): Celula[] => [...v, ...Array(CAB.length - v.length).fill(null)];
const folha = {
  sheet: "02 Cronograma",
  data: [
    linha("02 • Cronograma do projeto"),
    linha("Instruções"),
    linha(null),
    CAB,
    linha(1, null, "1", "Planeamento", null, null, null, null, null, 999, null, null, "OK", "x", null, null),
    linha(2, null, "1.1", "Levantamento", "5 dias", null, null, null, "Ana", 1200.5, "Não", 0.5, "OK", null, "Rita", 1200.5),
    linha(3, null, "1,2", "Projecto", 8, new Date("2027-01-11T00:00:00Z"), null, "2FC+2 dias", null, null, null, 0, null, null, null, 3000),
    linha(null, 1, null, "Execução"),
    linha(null, 2, null, "Obra", null, null, 46444, "3", null, null, null, null, null, null, "Carlos", 50000),
    linha(null, 2, null, "Entrega", 0, null, null, "5; 3 CC", null, null, "Sim", null, null, null, null, 0),
    linha(null, null, null, "", 5),
    linha(null, null, null, null, null, null, null, null, null, "#N/A"),
  ] as Celula[][],
};

describe("importação do Excel", () => {
  it("lê a folha do template pelas colunas de entrada", () => {
    const r = lerFolhaCronograma(folha);
    if (!r.ok) throw new Error(r.erro);
    expect(r.linhas.map((l) => [l.idExibicao, l.edt, l.nome])).toEqual([
      [1, "1", "Planeamento"],
      [2, "1.1", "Levantamento"],
      [3, "1.2", "Projecto"],
      [4, "2", "Execução"],
      [5, "2.1", "Obra"],
      [6, "2.2", "Entrega"],
    ]);
    expect(r.linhas[1]).toMatchObject({ duracaoDias: "5", pctConcluido: "50", custo: "1200.5", recursos: "Ana", marco: false });
    expect(r.linhas[2]).toMatchObject({ inicioMinimo: "2027-01-11", predecessoras: "2FI+2", custo: "3000" });
    expect(r.linhas[4]).toMatchObject({ terminoInformado: "2027-02-26", custo: "50000" });
    expect(r.linhas[5]).toMatchObject({ marco: true, predecessoras: "5;3II", custo: "0" });
    expect(r.linhas[0].custo).toBe("");
    expect(r.colunas).toEqual([{ nome: "Responsável", tipo: "TEXTO" }]);
    expect(r.linhas[1].extras).toEqual({ Responsável: "Rita" });
    expect(r.avisos).toEqual(["Linha 11 ignorada: falta o nome da tarefa."]);
  });

  it("predecessoras normalizadas são aceites pelo motor", () => {
    for (const p of ["2FC+2 dias", "5; 3 CC", "4TI-1 dia", "7 FF"]) expect(lerPredecessoras(normalizarPredecessoras(p)).ok).toBe(true);
  });

  it("lê datas em vários formatos", () => {
    expect(lerData("15/03/2027")).toBe("2027-03-15");
    expect(lerData(46444)).toBe("2027-02-26");
    expect(lerData("31/02/2027")).toBe("invalido");
  });

  it("escolhe a folha e recusa ficheiros sem cronograma", () => {
    expect(escolherFolha([{ sheet: "Capa", data: [["x"]] }, folha])?.sheet).toBe("02 Cronograma");
    expect(escolherFolha([{ sheet: "Capa", data: [["x"]] }])).toBeNull();
    expect(lerFolhaCronograma({ sheet: "02 Cronograma", data: [CAB] }).ok).toBe(false);
  });
});
