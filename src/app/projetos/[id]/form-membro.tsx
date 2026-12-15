"use client";

import { useActionState } from "react";
import { Botao } from "@/components/campo";
import { ROTULO_PAPEL_PROJETO } from "@/lib/auth/permissoes";
import type { EstadoFormulario } from "@/lib/projetos/esquemas";
import { adicionarMembro } from "../actions";

const classe = "rounded-md border border-zinc-300 bg-white px-2 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900";

export function FormAdicionarMembro({ projetoId, pessoas }: { projetoId: string; pessoas: { id: string; nome: string }[] }) {
  const [estado, acao, pendente] = useActionState<EstadoFormulario, FormData>(adicionarMembro.bind(null, projetoId), {});
  return (
    <form action={acao} className="space-y-2">
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1">
          <label htmlFor="utilizadorId" className="block text-sm font-medium">Pessoa</label>
          <select id="utilizadorId" name="utilizadorId" defaultValue={estado.valores?.utilizadorId ?? ""} className={classe}>
            <option value="" disabled>Escolher…</option>
            {pessoas.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor="papel" className="block text-sm font-medium">Papel</label>
          <select id="papel" name="papel" defaultValue={estado.valores?.papel ?? "EQUIPA"} className={classe}>
            {Object.entries(ROTULO_PAPEL_PROJETO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </div>
        <label className="flex items-center gap-2 pb-2 text-sm">
          <input type="checkbox" name="recebeAlertas" defaultChecked={estado.valores?.recebeAlertas === "on"} /> Recebe alertas
        </label>
        <Botao pendente={pendente} textoPendente="A adicionar…">Adicionar</Botao>
      </div>
      {estado.erros?.utilizadorId?.map((e) => <p key={e} className="text-xs text-red-600">{e}</p>)}
      {estado.mensagem && <p role="status" className={`text-sm ${estado.ok ? "text-green-700" : "text-red-600"}`}>{estado.mensagem}</p>}
    </form>
  );
}
