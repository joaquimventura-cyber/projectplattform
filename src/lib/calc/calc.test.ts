import { describe, expect, it } from "vitest";
import { Calendario, EixoUteis } from "./calendario";
import { calcularCronograma } from "./cronograma";
import { calcularEvm, ultimoValido } from "./evm";
import { distribuirPorMes } from "./fisicoFinanceiro";
import { situacao } from "./indicadores";
import { escreverPredecessoras, lerPredecessoras, proximoEdt } from "./predecessoras";

// 2027-01-04 é segunda-feira.
const SEG = "2027-01-04";

describe("Calendario", () => {
  const cal = new Calendario({ feriados: ["2027-01-06"] });

  it("conta dias úteis como NETWORKDAYS, descontando fins de semana e feriados", () => {
    expect(cal.contarUteis("2027-01-04", "2027-01-10")).toBe(4);
    expect(cal.contarUteis("2027-01-10", "2027-01-04")).toBe(0);
  });

  it("salta fins de semana e feriados ao somar dias úteis", () => {
    expect(cal.somarUteis("2027-01-05", 1)).toBe("2027-01-07");
    expect(cal.somarUteis("2027-01-08", 1)).toBe("2027-01-11");
    expect(cal.somarUteis("2027-01-11", -1)).toBe("2027-01-08");
  });

  it("converte datas em índices e de volta", () => {
    const eixo = new EixoUteis(cal, "2027-01-02"); // sábado → âncora segunda
    expect(eixo.ancora).toBe(SEG);
    expect(eixo.indice("2027-01-07")).toBe(2);
    expect(eixo.data(2)).toBe("2027-01-07");
    expect(eixo.indice("2027-01-09")).toBe(4); // sábado → segunda seguinte
  });
});

describe("calcularCronograma", () => {
  const base = [
    { id: 1, edt: "1", nome: "Fase 1" },
    { id: 2, edt: "1.1", nome: "Levantamento", duracaoDias: 5, custo: 1000, pctConcluido: 100 },
    { id: 3, edt: "1.2", nome: "Desenho", duracaoDias: 3, custo: 600, predecessoras: [{ predecessora: 2 }] },
    { id: 4, edt: "1.3", nome: "Paralela", duracaoDias: 2, custo: 400 },
    { id: 5, edt: "2", nome: "Aprovação", marco: true, predecessoras: [{ predecessora: 3 }] },
  ];

  it("calcula datas TI, resumo, marco, custo e caminho crítico", () => {
    const r = calcularCronograma(base, { inicioProjeto: SEG });
    expect(r.erros).toEqual([]);
    const a = Object.fromEntries(r.atividades.map((x) => [x.id, x]));
    expect(a[2]).toMatchObject({ inicio: "2027-01-04", termino: "2027-01-08", duracao: 5, critica: true });
    expect(a[3]).toMatchObject({ inicio: "2027-01-11", termino: "2027-01-13", folga: 0 });
    expect(a[4]).toMatchObject({ inicio: "2027-01-04", termino: "2027-01-05", folga: 6, critica: false });
    expect(a[5]).toMatchObject({ tipo: "MARCO", inicio: "2027-01-14", termino: "2027-01-14", duracao: 0 });
    expect(a[1]).toMatchObject({ tipo: "RESUMO", inicio: "2027-01-04", termino: "2027-01-13", custo: 2000, nivel: 1 });
    expect(a[1].pctConcluido).toBe(50); // 5 de 10 dias ponderados
    expect(r.custoTotal).toBe(2000);
    expect(r.prazoDiasUteis).toBe(9);
  });

  it("aplica defasagem e os tipos II, TT e IT", () => {
    const r = calcularCronograma(
      [
        { id: 1, edt: "1", nome: "A", duracaoDias: 5 },
        { id: 2, edt: "2", nome: "B TI+2", duracaoDias: 1, predecessoras: [{ predecessora: 1, defasagemDias: 2 }] },
        { id: 3, edt: "3", nome: "C II+1", duracaoDias: 2, predecessoras: [{ predecessora: 1, tipo: "II", defasagemDias: 1 }] },
        { id: 4, edt: "4", nome: "D TT", duracaoDias: 2, predecessoras: [{ predecessora: 1, tipo: "TT" }] },
        { id: 5, edt: "5", nome: "E IT", duracaoDias: 1, predecessoras: [{ predecessora: 1, tipo: "IT", defasagemDias: 3 }] },
      ],
      { inicioProjeto: SEG },
    );
    const a = Object.fromEntries(r.atividades.map((x) => [x.id, x]));
    expect(a[2].inicio).toBe("2027-01-13");
    expect(a[3].inicio).toBe("2027-01-05");
    expect(a[4]).toMatchObject({ inicio: "2027-01-07", termino: "2027-01-08" });
    expect(a[5]).toMatchObject({ inicio: "2027-01-06", termino: "2027-01-06" });
  });

  it("dá prioridade ao término informado e respeita o início mínimo herdado", () => {
    const r = calcularCronograma(
      [
        { id: 1, edt: "1", nome: "Fase", inicioMinimo: "2027-01-06" },
        { id: 2, edt: "1.1", nome: "X", duracaoDias: 10, terminoInformado: "2027-01-08" },
      ],
      { inicioProjeto: SEG },
    );
    expect(r.atividades.find((x) => x.id === 2)).toMatchObject({ inicio: "2027-01-06", termino: "2027-01-08", duracao: 3 });
  });

  it("detecta erros como no Excel e dependências circulares", () => {
    const r = calcularCronograma(
      [
        { id: 1, edt: "1", nome: "Resumo", custo: 50 },
        { id: 2, edt: "1.1", nome: "A", duracaoDias: 1, predecessoras: [{ predecessora: 3 }] },
        { id: 3, edt: "1.2", nome: "B", duracaoDias: 1, predecessoras: [{ predecessora: 2 }] },
        { id: 3, edt: "1.2", nome: "Dup", duracaoDias: 1 },
        { id: 4, edt: "3.1", nome: "Órfã", duracaoDias: 1, predecessoras: [{ predecessora: 99 }, { predecessora: 1 }] },
      ],
      { inicioProjeto: SEG },
    );
    const msgs = r.erros.map((e) => e.mensagem);
    expect(msgs).toContain("Apague o custo do resumo");
    expect(msgs).toContain("ID da tarefa duplicado");
    expect(msgs).toContain("Código EDT duplicado");
    expect(msgs).toContain("EDT 3.1 sem pai 3");
    expect(msgs).toContain("Predecessora 99 não existe");
    expect(msgs).toContain("Predecessora 1 é um resumo");
    expect(msgs.filter((m) => m === "Dependência circular")).toHaveLength(2);
  });
});

describe("distribuirPorMes", () => {
  it("reparte custo e físico pelos dias úteis de cada mês", () => {
    const cal = new Calendario();
    const { meses } = distribuirPorMes(
      [
        // 2027-01-28 (qui) a 2027-02-03 (qua): 2 dias em jan, 3 em fev
        { id: 1, inicio: "2027-01-28", termino: "2027-02-03", duracao: 5, custo: 1000 },
        { id: 2, inicio: "2027-04-01", termino: "2027-04-01", duracao: 0, custo: 200 },
      ],
      cal,
    );
    expect(meses.map((m) => m.mes)).toEqual(["2027-01-01", "2027-02-01", "2027-03-01", "2027-04-01"]);
    expect(meses[0]).toMatchObject({ financeiro: 400, fisicoPct: 40 });
    expect(meses[1]).toMatchObject({ financeiro: 600, fisicoPct: 60, financeiroAcum: 1000, fisicoAcumPct: 100 });
    expect(meses[2].financeiro).toBe(0);
    expect(meses[3].financeiroAcum).toBe(1200);
  });
});

describe("calcularEvm", () => {
  const pv = [1000, 3000, 6000, 10000];

  it("calcula CV, SV, CPI, SPI, EAC e VAC pelo avanço validado", () => {
    const [m] = calcularEvm(10000, pv, [{ periodo: 2, metodo: "AVANCO", acAcumulado: 3000, avancoValidadoPct: 25 }]);
    expect(m).toMatchObject({ pv: 3000, ev: 2500, ac: 3000, cv: -500, sv: -500, valido: true });
    expect(m.cpi).toBeCloseTo(0.8333, 4);
    expect(m.spi).toBeCloseTo(0.8333, 4);
    expect(m.eac).toBeCloseTo(12000, 6);
    expect(m.vac).toBeCloseTo(-2000, 6);
    expect(m.leitura).toBe("Acima do custo e atrasado");
  });

  it("valida acumulados e escolhe o último período válido", () => {
    const r = calcularEvm(10000, pv, [
      { periodo: 1, metodo: "EV_INFORMADO", acAcumulado: 900, evInformado: 1000 },
      { periodo: 2, metodo: "EV_INFORMADO", acAcumulado: 800, evInformado: 2000 },
      { periodo: 3, metodo: "EV_INFORMADO", acAcumulado: null, evInformado: null },
    ]);
    expect(r[0].leitura).toBe("Custo e prazo dentro do plano");
    expect(r[1]).toMatchObject({ valido: false, validacao: "Valores acumulados não podem diminuir" });
    expect(r[2].leitura).toBe("Sem registro");
    expect(ultimoValido(r)?.periodo).toBe(1);
  });

  it("devolve n.a. (null) quando AC ou PV são zero", () => {
    const [m] = calcularEvm(10000, [0], [{ periodo: 1, metodo: "AVANCO", acAcumulado: 0, avancoValidadoPct: 0 }]);
    expect(m).toMatchObject({ cpi: null, spi: null, eac: null, vac: null, valido: true });
  });
});

describe("situacao", () => {
  it("segue as regras do Painel de Controle", () => {
    expect(situacao(1.02, 1, 0.9, "MAIOR_MELHOR")).toBe("OK");
    expect(situacao(0.95, 1, 0.9, "MAIOR_MELHOR")).toBe("Atenção");
    expect(situacao(0.9, 1, 0.9, "MAIOR_MELHOR")).toBe("Crítico");
    expect(situacao(0, 0, 2, "MENOR_MELHOR")).toBe("OK");
    expect(situacao(1, 0, 2, "MENOR_MELHOR")).toBe("Atenção");
    expect(situacao(3, 0, 2, "MENOR_MELHOR")).toBe("Crítico");
    expect(situacao(null, 1, 0.9, "MAIOR_MELHOR")).toBe("Sem dados");
    expect(situacao(1, 1, 0.9, "MAIOR_MELHOR", false)).toBe("n.a.");
  });
});

describe("predecessoras", () => {
  it("lê os formatos do Excel e do MS Project", () => {
    const r = lerPredecessoras("2; 3II+1, 4tt-2;5FS+3d");
    expect(r).toEqual({
      ok: true,
      valor: [
        { predecessora: 2, tipo: "TI", defasagemDias: 0 },
        { predecessora: 3, tipo: "II", defasagemDias: 1 },
        { predecessora: 4, tipo: "TT", defasagemDias: -2 },
        { predecessora: 5, tipo: "TI", defasagemDias: 3 },
      ],
    });
    expect(lerPredecessoras("")).toEqual({ ok: true, valor: [] });
  });

  it("recusa texto inválido, tipos desconhecidos e repetições", () => {
    expect(lerPredecessoras("abc").ok).toBe(false);
    expect(lerPredecessoras("2XX").ok).toBe(false);
    expect(lerPredecessoras("2;2II").ok).toBe(false);
  });

  it("escreve de volta no mesmo formato", () => {
    const texto = "2;3II+1;4TT-2";
    const r = lerPredecessoras(texto);
    expect(r.ok && escreverPredecessoras(r.valor)).toBe(texto);
  });

  it("calcula o EDT seguinte", () => {
    expect(proximoEdt("1")).toBe("2");
    expect(proximoEdt("1.2.9")).toBe("1.2.10");
  });
});
