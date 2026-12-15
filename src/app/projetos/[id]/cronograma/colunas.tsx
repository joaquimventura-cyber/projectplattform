"use client";

import { useState, useTransition } from "react";
import type { Coluna } from "@/lib/cronograma/tipos";
import { apagarColuna, criarColuna, editarColuna, moverColuna } from "./actions";

const TIPOS: { valor: Coluna["tipo"]; rotulo: string }[] = [
  { valor: "TEXTO", rotulo: "Texto" },
  { valor: "NUMERO", rotulo: "Número" },
  { valor: "DATA", rotulo: "Data" },
  { valor: "LISTA", rotulo: "Lista de opções" },
];

const campo = "rounded-md border border-zinc-300 bg-white px-2 py-1 text-sm dark:border-zinc-700 dark:bg-zinc-900";
const botao = "rounded-md border border-zinc-300 px-3 py-1.5 text-sm font-medium hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:hover:bg-zinc-800";

/** Painel para acrescentar, renomear, reordenar e apagar colunas personalizadas do cronograma. */
export function GerirColunas({ projetoId, colunas, sujo }: { projetoId: string; colunas: Coluna[]; sujo: boolean }) {
  const [aberto, setAberto] = useState(false);
  return (
    <>
      <button type="button" className={botao} aria-expanded={aberto} onClick={() => setAberto(!aberto)}>
        {aberto ? "Fechar colunas" : "+ Coluna / gerir colunas"}
      </button>
      {aberto && (
        <div className="order-last w-full space-y-3 rounded-md border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-800 dark:bg-zinc-950">
          <h3 className="text-sm font-semibold">Colunas personalizadas</h3>
          {colunas.length === 0 && <p className="text-sm text-zinc-500">Ainda não há colunas personalizadas.</p>}
          <ul className="space-y-2">
            {colunas.map((c, i) => (
              <li key={`${c.id}-${c.nome}-${c.tipo}-${c.opcoes.join(";")}`}>
                <FormColuna projetoId={projetoId} coluna={c} primeira={i === 0} ultima={i === colunas.length - 1} sujo={sujo} />
              </li>
            ))}
          </ul>
          <div className="border-t border-zinc-200 pt-3 dark:border-zinc-800">
            <h4 className="mb-2 text-sm font-medium">Nova coluna</h4>
            <FormColuna key={colunas.length} projetoId={projetoId} sujo={sujo} />
          </div>
        </div>
      )}
    </>
  );
}

function FormColuna({
  projetoId,
  coluna,
  primeira,
  ultima,
  sujo,
}: {
  projetoId: string;
  coluna?: Coluna;
  primeira?: boolean;
  ultima?: boolean;
  sujo: boolean;
}) {
  const [nome, setNome] = useState(coluna?.nome ?? "");
  const [tipo, setTipo] = useState<Coluna["tipo"]>(coluna?.tipo ?? "TEXTO");
  const [opcoes, setOpcoes] = useState(coluna?.opcoes.join("; ") ?? "");
  const [erro, setErro] = useState<string | null>(null);
  const [confirmar, setConfirmar] = useState(false);
  const [pendente, iniciar] = useTransition();
  const alterado = !coluna || nome !== coluna.nome || tipo !== coluna.tipo || opcoes !== coluna.opcoes.join("; ");
  const prefixo = coluna ? `coluna ${coluna.nome}` : "nova coluna";

  const executar = (fn: () => Promise<{ ok: boolean; mensagem?: string }>) =>
    iniciar(async () => {
      const r = await fn();
      setErro(r.ok ? null : (r.mensagem ?? "Erro"));
    });

  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <input aria-label={`Nome da ${prefixo}`} placeholder="Nome da coluna" value={nome}
          onChange={(e) => setNome(e.target.value)} className={`${campo} w-48`} maxLength={60} />
        <select aria-label={`Tipo da ${prefixo}`} value={tipo} onChange={(e) => setTipo(e.target.value as Coluna["tipo"])} className={campo}>
          {TIPOS.map((t) => (
            <option key={t.valor} value={t.valor}>{t.rotulo}</option>
          ))}
        </select>
        {tipo === "LISTA" && (
          <input aria-label={`Opções da ${prefixo}`} placeholder="Opções separadas por ;" value={opcoes}
            onChange={(e) => setOpcoes(e.target.value)} className={`${campo} w-64`} />
        )}
        {coluna ? (
          <>
            <button type="button" className={botao} disabled={pendente || !alterado || !nome.trim()}
              onClick={() => executar(() => editarColuna(projetoId, coluna.id, { nome, tipo, opcoes }))}>
              Guardar
            </button>
            <button type="button" className={botao} disabled={pendente || primeira} aria-label={`Mover ${coluna.nome} para a esquerda`}
              onClick={() => executar(() => moverColuna(projetoId, coluna.id, -1))}>←</button>
            <button type="button" className={botao} disabled={pendente || ultima} aria-label={`Mover ${coluna.nome} para a direita`}
              onClick={() => executar(() => moverColuna(projetoId, coluna.id, 1))}>→</button>
            {confirmar ? (
              <>
                <button type="button" className={`${botao} border-red-300 text-red-700`} disabled={pendente}
                  onClick={() => executar(() => apagarColuna(projetoId, coluna.id))}>
                  Confirmar: apagar coluna e valores
                </button>
                <button type="button" className={botao} onClick={() => setConfirmar(false)}>Cancelar</button>
              </>
            ) : (
              <button type="button" className={`${botao} text-red-700`} disabled={pendente}
                onClick={() => (sujo ? setErro("Guarde o cronograma antes de apagar colunas.") : setConfirmar(true))}>
                Apagar
              </button>
            )}
          </>
        ) : (
          <button type="button" className={botao} disabled={pendente || !nome.trim()}
            onClick={() => executar(() => criarColuna(projetoId, { nome, tipo, opcoes }))}>
            {pendente ? "A criar…" : "Acrescentar coluna"}
          </button>
        )}
      </div>
      {erro && <p className="text-xs text-red-700">{erro}</p>}
    </div>
  );
}
