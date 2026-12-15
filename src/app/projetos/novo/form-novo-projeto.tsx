"use client";

import { useActionState } from "react";
import { Botao, Campo } from "@/components/campo";
import { METODOLOGIAS, type EstadoFormulario } from "@/lib/projetos/esquemas";
import { criarProjeto } from "../actions";

export function FormNovoProjeto() {
  const [estado, acao, pendente] = useActionState<EstadoFormulario, FormData>(criarProjeto, {});
  return (
    <form action={acao} className="space-y-5">
      <Campo nome="nome" valor={estado.valores?.nome} rotulo="Nome do projecto" obrigatorio erros={estado.erros?.nome} />
      <div className="space-y-1">
        <label htmlFor="metodologia" className="block text-sm font-medium">Metodologia</label>
        <select
          id="metodologia"
          name="metodologia"
          defaultValue={estado.valores?.metodologia ?? "PREDITIVA"}
          className="w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
        >
          {Object.entries(METODOLOGIAS).map(([v, r]) => (
            <option key={v} value={v}>{r}</option>
          ))}
        </select>
        <p className="text-xs text-zinc-500">Define o dashboard, os indicadores e os alertas do projecto.</p>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <Campo nome="moedaProjeto" rotulo="Moeda do projecto" valor={estado.valores?.moedaProjeto ?? "BRL"} erros={estado.erros?.moedaProjeto} ajuda="Todos os valores são informados nesta moeda." />
        <Campo nome="moedaReporte" rotulo="Moeda de reporte" valor={estado.valores?.moedaReporte ?? "USD"} erros={estado.erros?.moedaReporte} ajuda="Conversão automática para relatórios." />
      </div>
      <Campo nome="inicioReferencia" valor={estado.valores?.inicioReferencia} rotulo="Início de referência" tipo="date" erros={estado.erros?.inicioReferencia} />
      {estado.mensagem && <p className="text-sm text-red-600">{estado.mensagem}</p>}
      <Botao pendente={pendente}>Criar projecto</Botao>
    </form>
  );
}
