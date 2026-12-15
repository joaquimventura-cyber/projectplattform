"use client";

import { useActionState } from "react";
import { Botao, Campo } from "@/components/campo";
import { ROTULO_PAPEL_ORG, type PapelOrg } from "@/lib/auth/permissoes";
import type { EstadoFormulario } from "@/lib/projetos/esquemas";
import { convidar, type EstadoConviteCriado, mudarPapelOrg } from "./actions";

const classeSelect =
  "rounded-md border border-zinc-300 bg-white px-2 py-1 text-sm dark:border-zinc-700 dark:bg-zinc-900";

export function FormConvidar() {
  const [estado, acao, pendente] = useActionState<EstadoConviteCriado, FormData>(convidar, {});
  // O token só existe depois da acção, já no browser.
  const link = estado.token ? `${window.location.origin}/convite/${estado.token}` : null;

  return (
    <div className="space-y-4">
      <form action={acao} className="flex flex-wrap items-end gap-4">
        <div className="min-w-64 flex-1">
          <Campo nome="email" rotulo="E-mail" tipo="email" obrigatorio valor={estado.valores?.email} erros={estado.erros?.email} />
        </div>
        <div className="space-y-1">
          <label htmlFor="papelOrg" className="block text-sm font-medium">Papel na organização</label>
          <select id="papelOrg" name="papelOrg" defaultValue={estado.valores?.papelOrg ?? "MEMBRO"} className={`${classeSelect} py-2`}>
            {Object.entries(ROTULO_PAPEL_ORG).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </div>
        <Botao pendente={pendente} textoPendente="A criar…">Criar convite</Botao>
      </form>
      {estado.mensagem && <p role="alert" className="text-sm text-red-600">{estado.mensagem}</p>}
      {link && (
        <div role="status" className="space-y-2 rounded-md border border-green-300 bg-green-50 p-4 text-sm dark:border-green-800 dark:bg-green-950">
          <p>
            Convite criado para <strong>{estado.email}</strong>. Envie-lhe este link; é válido durante 7 dias e
            só aparece agora.
          </p>
          <div className="flex gap-2">
            <input readOnly value={link} aria-label="Link do convite" className="flex-1 rounded-md border border-zinc-300 bg-white px-2 py-1 font-mono text-xs dark:bg-zinc-900" />
            <button type="button" onClick={() => navigator.clipboard.writeText(link)} className="rounded-md border border-zinc-300 px-3 py-1 hover:bg-zinc-100 dark:hover:bg-zinc-800">
              Copiar
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export function FormPapelOrg({ utilizadorId, papel }: { utilizadorId: string; papel: PapelOrg }) {
  const [estado, acao, pendente] = useActionState<EstadoFormulario, FormData>(mudarPapelOrg, {});
  return (
    <form action={acao} className="flex items-center gap-2">
      <input type="hidden" name="utilizadorId" value={utilizadorId} />
      <select name="papelOrg" defaultValue={papel} aria-label="Papel na organização" className={classeSelect}
        onChange={(e) => e.currentTarget.form?.requestSubmit()} disabled={pendente}>
        {Object.entries(ROTULO_PAPEL_ORG).map(([v, r]) => <option key={v} value={v}>{r}</option>)}
      </select>
      {estado.mensagem && !estado.ok && <span className="text-xs text-red-600">{estado.mensagem}</span>}
    </form>
  );
}
