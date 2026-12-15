"use client";

import { useRef, useState, useTransition } from "react";
import {
  adicionarNoFim,
  adicionarSubtarefa,
  apagarLinha,
  avancarNivel,
  inserirAbaixo,
  recuarNivel,
} from "@/lib/cronograma/edicao";
import type { Calculado, Coluna, ErroLinha, LinhaCronograma } from "@/lib/cronograma/tipos";
import { guardar, importarExcel } from "./actions";
import { GerirColunas } from "./colunas";

type Linha = Omit<LinhaCronograma, "id"> & { id?: string };
type LinhaComCalc = LinhaCronograma & { calc: Calculado };
type CampoTexto = "edt" | "nome" | "duracaoDias" | "inicioMinimo" | "terminoInformado" | "predecessoras" | "recursos" | "custo" | "pctConcluido";

const FIXAS: { campo: CampoTexto; titulo: string; largura: string; tipo?: string }[] = [
  { campo: "edt", titulo: "EDT", largura: "min-w-16" },
  { campo: "nome", titulo: "Tarefa", largura: "min-w-64" },
  { campo: "duracaoDias", titulo: "Dur. (d)", largura: "min-w-16" },
  { campo: "inicioMinimo", titulo: "Início mín.", largura: "min-w-36", tipo: "date" },
  { campo: "terminoInformado", titulo: "Término inf.", largura: "min-w-36", tipo: "date" },
  { campo: "predecessoras", titulo: "Predecessoras", largura: "min-w-28" },
  { campo: "recursos", titulo: "Recursos", largura: "min-w-32" },
  { campo: "custo", titulo: "Custo", largura: "min-w-24" },
  { campo: "pctConcluido", titulo: "% concl.", largura: "min-w-16" },
];

function semCalc(l: LinhaComCalc): Linha {
  const { calc, ...resto } = l;
  void calc;
  return resto;
}
const dataPt = (iso: string | null) => (iso ? iso.split("-").reverse().join("/") : "");
const celula = "border-b border-zinc-200 px-1 py-0.5 align-top dark:border-zinc-800";
const entrada =
  "w-full rounded border border-transparent bg-transparent px-1 py-1 text-sm hover:border-zinc-300 focus:border-blue-600 focus:outline-none dark:hover:border-zinc-700";
const botaoLinha = "rounded px-1.5 py-0.5 text-xs text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800";

export function Grelha({
  projetoId,
  linhas: linhasServidor,
  colunas,
  versao,
  podeEditar,
}: {
  projetoId: string;
  linhas: LinhaComCalc[];
  colunas: Coluna[];
  versao: string;
  podeEditar: boolean;
}) {
  const [linhas, setLinhas] = useState<Linha[]>(() => linhasServidor.map(semCalc));
  const [versaoVista, setVersaoVista] = useState(versao);
  const [sujo, setSujo] = useState(false);
  const [erros, setErros] = useState<ErroLinha[]>([]);
  const [avisos, setAvisos] = useState<ErroLinha[]>([]);
  const [mensagem, setMensagem] = useState<{ ok: boolean; texto: string } | null>(null);
  const [aGuardar, iniciar] = useTransition();
  const [aImportar, iniciarImportacao] = useTransition();
  const [importado, setImportado] = useState(false);
  const ficheiro = useRef<HTMLInputElement>(null);

  // Quando o servidor devolve dados novos (depois de guardar), substitui o estado local.
  if (versao !== versaoVista) {
    setVersaoVista(versao);
    setLinhas(linhasServidor.map(semCalc));
    setSujo(false);
    setImportado(false);
  }

  const calcPorId = new Map(linhasServidor.map((l) => [l.idExibicao, l.calc]));
  const errosPorId = new Map<number, string[]>();
  for (const e of [...erros, ...avisos])
    if (e.idExibicao != null) errosPorId.set(e.idExibicao, [...(errosPorId.get(e.idExibicao) ?? []), e.mensagem]);
  const idsComErro = new Set(erros.map((e) => e.idExibicao));

  function alterar(novas: Linha[]) {
    setLinhas(novas);
    setSujo(true);
    setMensagem(null);
  }
  const mudar = (i: number, campo: CampoTexto | "marco", valor: string | boolean) =>
    alterar(linhas.map((l, j) => (j === i ? { ...l, [campo]: valor } : l)));
  const mudarExtra = (i: number, colunaId: string, valor: string) =>
    alterar(linhas.map((l, j) => (j === i ? { ...l, extras: { ...l.extras, [colunaId]: valor } } : l)));

  function importar(f: File) {
    const dados = new FormData();
    dados.set("ficheiro", f);
    iniciarImportacao(async () => {
      const r = await importarExcel(projetoId, dados);
      if (ficheiro.current) ficheiro.current.value = "";
      setErros([]);
      if (!r.ok) {
        setAvisos([]);
        setMensagem({ ok: false, texto: r.mensagem });
        return;
      }
      setLinhas(r.linhas);
      setSujo(true);
      setImportado(true);
      setAvisos(r.avisos.map((mensagem) => ({ idExibicao: null, mensagem })));
      setMensagem({ ok: true, texto: r.mensagem });
    });
  }

  function cancelarImportacao() {
    setLinhas(linhasServidor.map(semCalc));
    setSujo(false);
    setImportado(false);
    setAvisos([]);
    setMensagem(null);
  }

  function gravar() {
    iniciar(async () => {
      const r = await guardar(projetoId, { linhas });
      setErros(r.erros);
      setAvisos(r.avisos);
      setMensagem(r.mensagem ? { ok: r.ok, texto: r.mensagem } : null);
      if (r.ok) {
        setSujo(false);
        setImportado(false);
      }
    });
  }

  const tituloCol = "border-b-2 border-zinc-300 px-1 py-2 text-left text-xs font-semibold uppercase tracking-wide text-zinc-500 dark:border-zinc-700";

  return (
    <div className="space-y-3">
      {podeEditar && (
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={() => alterar(adicionarNoFim(linhas))}
            className="rounded-md border border-zinc-300 px-3 py-1.5 text-sm font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800">
            + Linha
          </button>
          <label className={`cursor-pointer rounded-md border border-zinc-300 px-3 py-1.5 text-sm font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800 ${aImportar ? "opacity-50" : ""}`}>
            {aImportar ? "A ler o Excel…" : "Importar Excel"}
            <input ref={ficheiro} type="file" accept=".xlsx,.xlsm" className="sr-only" disabled={aImportar}
              aria-label="Importar cronograma do Excel"
              onChange={(e) => e.target.files?.[0] && importar(e.target.files[0])} />
          </label>
          <GerirColunas projetoId={projetoId} colunas={colunas} sujo={sujo} />
          <span className="flex-1" />
          {importado && (
            <button type="button" onClick={cancelarImportacao} className="text-sm text-zinc-600 underline hover:text-zinc-900 dark:text-zinc-400">
              Cancelar importação
            </button>
          )}
          {sujo && <span className="text-sm text-amber-700">{importado ? "Importação por guardar" : "Alterações por guardar"}</span>}
          <button type="button" onClick={gravar} disabled={aGuardar || !sujo}
            className="rounded-md bg-blue-700 px-4 py-1.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50">
            {aGuardar ? "A calcular…" : "Guardar e calcular"}
          </button>
        </div>
      )}

      {mensagem && (
        <p role="status" className={`text-sm ${mensagem.ok ? "text-green-700" : "text-red-700"}`}>{mensagem.texto}</p>
      )}
      {(erros.length > 0 || avisos.length > 0) && (
        <ul className="space-y-0.5 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm dark:border-amber-800 dark:bg-amber-950">
          {erros.map((e, k) => (
            <li key={`e${k}`} className="text-red-700">✖ {e.idExibicao != null ? `ID ${e.idExibicao}: ` : ""}{e.mensagem}</li>
          ))}
          {avisos.map((e, k) => (
            <li key={`a${k}`} className="text-amber-800 dark:text-amber-300">⚠ {e.idExibicao != null ? `ID ${e.idExibicao}: ` : ""}{e.mensagem}</li>
          ))}
        </ul>
      )}

      <div className="overflow-x-auto">
        <table className="min-w-full border-collapse text-sm" aria-label="Cronograma">
          <thead>
            <tr>
              <th className={`${tituloCol} w-10`}>ID</th>
              {FIXAS.map((c) => (
                <th key={c.campo} className={`${tituloCol} ${c.largura}`}>{c.titulo}</th>
              ))}
              <th className={`${tituloCol} w-12`}>Marco</th>
              {colunas.map((c) => (
                <th key={c.id} className={`${tituloCol} w-32 text-blue-800 dark:text-blue-300`} title={`Coluna personalizada (${c.tipo.toLowerCase()})`}>
                  {c.nome}
                </th>
              ))}
              <th className={`${tituloCol} w-24 bg-zinc-50 dark:bg-zinc-950`}>Início</th>
              <th className={`${tituloCol} w-24 bg-zinc-50 dark:bg-zinc-950`}>Término</th>
              <th className={`${tituloCol} w-14 bg-zinc-50 dark:bg-zinc-950`}>Dur.</th>
              <th className={`${tituloCol} w-14 bg-zinc-50 dark:bg-zinc-950`}>Folga</th>
              {podeEditar && <th className={`${tituloCol} w-44`}><span className="sr-only">Acções</span></th>}
            </tr>
          </thead>
          <tbody>
            {linhas.length === 0 && (
              <tr>
                <td colSpan={20} className="px-2 py-6 text-center text-zinc-500">
                  Sem tarefas. {podeEditar ? "Use “+ Linha” para começar." : ""}
                </td>
              </tr>
            )}
            {linhas.map((l, i) => {
              const c = calcPorId.get(l.idExibicao);
              const nivel = l.edt.split(".").length;
              const resumo = c?.tipo === "RESUMO";
              const fundo = idsComErro.has(l.idExibicao)
                ? "bg-red-50 dark:bg-red-950"
                : c?.critica && !sujo
                  ? "bg-red-50/40 dark:bg-red-950/30"
                  : "";
              const msgs = errosPorId.get(l.idExibicao);
              return (
                <tr key={l.idExibicao} className={fundo} data-id={l.idExibicao} title={msgs?.join("\n")}>
                  <td className={`${celula} px-2 py-1.5 text-zinc-500`}>{l.idExibicao}</td>
                  {FIXAS.map((f) => (
                    <td key={f.campo} className={celula} style={f.campo === "nome" ? { paddingLeft: `${(nivel - 1) * 16}px` } : undefined}>
                      {podeEditar ? (
                        <input
                          aria-label={`${f.titulo} da tarefa ${l.idExibicao}`}
                          type={f.tipo ?? "text"}
                          value={l[f.campo]}
                          onChange={(e) => mudar(i, f.campo, e.target.value)}
                          className={`${entrada} ${f.largura} ${f.campo === "nome" && resumo ? "font-semibold" : ""}`}
                        />
                      ) : (
                        <span className={`block px-1 py-1 ${f.campo === "nome" && resumo ? "font-semibold" : ""}`}>
                          {f.tipo === "date" ? dataPt(l[f.campo]) : l[f.campo]}
                        </span>
                      )}
                    </td>
                  ))}
                  <td className={`${celula} text-center`}>
                    <input type="checkbox" aria-label={`Marco da tarefa ${l.idExibicao}`} checked={l.marco}
                      disabled={!podeEditar} onChange={(e) => mudar(i, "marco", e.target.checked)} className="mt-2" />
                  </td>
                  {colunas.map((col) => (
                    <td key={col.id} className={celula}>
                      <CelulaExtra coluna={col} valor={l.extras[col.id] ?? ""} podeEditar={podeEditar}
                        rotulo={`${col.nome} da tarefa ${l.idExibicao}`} onChange={(v) => mudarExtra(i, col.id, v)} />
                    </td>
                  ))}
                  <td className={`${celula} bg-zinc-50 px-2 py-1.5 tabular-nums dark:bg-zinc-950 ${sujo ? "opacity-40" : ""}`}>{dataPt(c?.inicio ?? null)}</td>
                  <td className={`${celula} bg-zinc-50 px-2 py-1.5 tabular-nums dark:bg-zinc-950 ${sujo ? "opacity-40" : ""}`}>{dataPt(c?.termino ?? null)}</td>
                  <td className={`${celula} bg-zinc-50 px-2 py-1.5 tabular-nums dark:bg-zinc-950 ${sujo ? "opacity-40" : ""}`}>{c?.duracao ?? ""}</td>
                  <td className={`${celula} bg-zinc-50 px-2 py-1.5 tabular-nums dark:bg-zinc-950 ${sujo ? "opacity-40" : ""} ${c?.critica ? "font-semibold text-red-700" : ""}`}>
                    {c?.folga ?? ""}
                  </td>
                  {podeEditar && (
                    <td className={`${celula} whitespace-nowrap`}>
                      <button type="button" className={botaoLinha} title="Inserir tarefa abaixo" aria-label={`Inserir abaixo da tarefa ${l.idExibicao}`}
                        onClick={() => alterar(inserirAbaixo(linhas, i))}>+ abaixo</button>
                      <button type="button" className={botaoLinha} title="Acrescentar subtarefa" aria-label={`Subtarefa da tarefa ${l.idExibicao}`}
                        onClick={() => alterar(adicionarSubtarefa(linhas, i))}>+ sub</button>
                      <button type="button" className={botaoLinha} title="Subir de nível" aria-label={`Subir nível da tarefa ${l.idExibicao}`}
                        onClick={() => alterar(recuarNivel(linhas, i))}>←</button>
                      <button type="button" className={botaoLinha} title="Descer de nível" aria-label={`Descer nível da tarefa ${l.idExibicao}`}
                        onClick={() => alterar(avancarNivel(linhas, i))}>→</button>
                      <button type="button" className={`${botaoLinha} text-red-700 dark:text-red-400`} title="Apagar tarefa e subtarefas"
                        aria-label={`Apagar tarefa ${l.idExibicao}`} onClick={() => alterar(apagarLinha(linhas, i))}>✕</button>
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-zinc-500">
        As colunas a cinzento são calculadas ao guardar. Linhas com folga 0 estão no caminho crítico. Uma tarefa com subtarefas é um resumo.
        “Importar Excel” lê a folha “02 Cronograma” do template (Id, EDT, Nome da tarefa, Duração, datas, Predecessoras, Recursos, Marco, % concluída e o custo informado da coluna BS); outras colunas que acrescentar na folha passam a colunas personalizadas.
      </p>
    </div>
  );
}

function CelulaExtra({
  coluna,
  valor,
  podeEditar,
  rotulo,
  onChange,
}: {
  coluna: Coluna;
  valor: string;
  podeEditar: boolean;
  rotulo: string;
  onChange: (v: string) => void;
}) {
  if (!podeEditar)
    return <span className="block px-1 py-1">{coluna.tipo === "DATA" ? dataPt(valor || null) : valor}</span>;
  if (coluna.tipo === "LISTA")
    return (
      <select aria-label={rotulo} value={valor} onChange={(e) => onChange(e.target.value)} className={`${entrada} min-w-32`}>
        <option value="">—</option>
        {coluna.opcoes.map((o) => (
          <option key={o} value={o}>{o}</option>
        ))}
        {valor && !coluna.opcoes.includes(valor) && <option value={valor}>{valor} (removida)</option>}
      </select>
    );
  return (
    <input
      aria-label={rotulo}
      type={coluna.tipo === "DATA" ? "date" : "text"}
      inputMode={coluna.tipo === "NUMERO" ? "decimal" : undefined}
      value={valor}
      onChange={(e) => onChange(e.target.value)}
      className={`${entrada} min-w-32`}
    />
  );
}
