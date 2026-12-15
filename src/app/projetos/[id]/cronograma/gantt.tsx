import type { Calculado, LinhaCronograma } from "@/lib/cronograma/tipos";

type Linha = LinhaCronograma & { calc: Calculado };

const DIA = 86_400_000;
const ALTURA = 26;
const ROTULOS = 260;
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

const t = (iso: string) => Date.parse(`${iso}T00:00:00Z`);

/** Gantt desenhado no servidor a partir das datas calculadas e gravadas. */
export function Gantt({ linhas }: { linhas: Linha[] }) {
  const comDatas = linhas.filter((l) => l.calc.inicio && l.calc.termino);
  if (!comDatas.length)
    return <p className="text-sm text-zinc-500">Guarde tarefas com duração para ver o gráfico.</p>;

  const inicio = Math.min(...comDatas.map((l) => t(l.calc.inicio!)));
  const fim = Math.max(...comDatas.map((l) => t(l.calc.termino!))) + DIA;
  const dias = Math.round((fim - inicio) / DIA);
  const px = Math.max(3, Math.min(28, 900 / dias));
  const largura = ROTULOS + dias * px + 20;
  const topo = 30;
  const altura = topo + linhas.length * ALTURA + 10;
  const x = (ms: number) => ROTULOS + ((ms - inicio) / DIA) * px;

  const meses: { ms: number; rotulo: string }[] = [];
  const d0 = new Date(inicio);
  for (let d = Date.UTC(d0.getUTCFullYear(), d0.getUTCMonth(), 1); d < fim; ) {
    const dt = new Date(d);
    meses.push({ ms: Math.max(d, inicio), rotulo: `${MESES[dt.getUTCMonth()]} ${String(dt.getUTCFullYear()).slice(2)}` });
    d = Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth() + 1, 1);
  }

  return (
    <div className="overflow-x-auto">
      <svg width={largura} height={altura} role="img" aria-label="Gráfico de Gantt" className="text-xs">
        {meses.map((m) => (
          <g key={m.ms}>
            <line x1={x(m.ms)} x2={x(m.ms)} y1={topo - 8} y2={altura} className="stroke-zinc-200 dark:stroke-zinc-700" />
            <text x={x(m.ms) + 4} y={topo - 12} className="fill-zinc-500">{m.rotulo}</text>
          </g>
        ))}
        {linhas.map((l, i) => {
          const y = topo + i * ALTURA;
          const c = l.calc;
          const nome = `${l.edt} ${l.nome}`;
          return (
            <g key={l.idExibicao}>
              <text x={4 + (c.nivel - 1) * 12} y={y + 17} className={c.tipo === "RESUMO" ? "fill-current font-semibold" : "fill-current"}>
                {nome.length > 34 ? `${nome.slice(0, 33)}…` : nome}
              </text>
              {c.inicio && c.termino && (() => {
                const x1 = x(t(c.inicio));
                const x2 = x(t(c.termino) + DIA);
                const titulo = `${l.nome}: ${c.inicio} a ${c.termino}${c.folga != null ? ` · folga ${c.folga} d` : ""}`;
                if (c.tipo === "MARCO")
                  return (
                    <path d={`M${x1} ${y + 5} l7 8 l-7 8 l-7 -8 z`} className="fill-amber-500">
                      <title>{titulo}</title>
                    </path>
                  );
                if (c.tipo === "RESUMO")
                  return (
                    <rect x={x1} y={y + 9} width={Math.max(2, x2 - x1)} height={6} className="fill-zinc-700 dark:fill-zinc-300">
                      <title>{titulo}</title>
                    </rect>
                  );
                const pct = Math.min(100, Math.max(0, Number(l.pctConcluido) || 0));
                return (
                  <g>
                    <rect x={x1} y={y + 5} width={Math.max(2, x2 - x1)} height={15} rx={2}
                      className={c.critica ? "fill-red-300" : "fill-blue-300"}>
                      <title>{titulo}</title>
                    </rect>
                    <rect x={x1} y={y + 5} width={(Math.max(2, x2 - x1) * pct) / 100} height={15} rx={2}
                      className={c.critica ? "fill-red-600" : "fill-blue-600"} pointerEvents="none" />
                  </g>
                );
              })()}
            </g>
          );
        })}
      </svg>
      <p className="mt-2 flex gap-4 text-xs text-zinc-500">
        <span><span className="inline-block h-2 w-4 bg-blue-500" /> Tarefa</span>
        <span><span className="inline-block h-2 w-4 bg-red-500" /> Caminho crítico</span>
        <span><span className="inline-block h-1 w-4 bg-zinc-700" /> Resumo</span>
        <span className="text-amber-500">◆</span><span className="-ml-3">Marco</span>
        <span>Parte escura = % concluída</span>
      </p>
    </div>
  );
}
