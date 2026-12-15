// Catálogo de indicadores do "Painel de Controle" do template Excel.
// meta / limite nulos = a definir por projecto (o Excel deixa em branco).
export const INDICADORES = [
  { codigo: "CPI", nome: "CPI", metodologias: "PH", sentido: "MAIOR_MELHOR", meta: 1, limite: 0.9, alerta: true, descricao: "Eficiência de custo: EV / AC (último período EVM válido)." },
  { codigo: "SPI", nome: "SPI", metodologias: "PH", sentido: "MAIOR_MELHOR", meta: 1, limite: 0.9, alerta: true, descricao: "Eficiência de prazo: EV / PV." },
  { codigo: "AVANCO_VS_PLANO", nome: "Avanço vs plano (EV−PV)/BAC", metodologias: "P", sentido: "MAIOR_MELHOR", meta: 0, limite: -0.1, alerta: false, descricao: "Avanço agregado menos planejado, em % do orçamento." },
  { codigo: "VAC_PCT", nome: "Variação no término (VAC % BAC)", metodologias: "P", sentido: "MAIOR_MELHOR", meta: 0, limite: -0.1, alerta: false, descricao: "Sobra (+) ou estouro (−) previsto no término." },
  { codigo: "MARCOS_ATRASADOS", nome: "Marcos atrasados", metodologias: "PH", sentido: "MENOR_MELHOR", meta: 0, limite: 2, alerta: true, descricao: "Marcos gerenciados vencidos e não concluídos." },
  { codigo: "VELOCIDADE", nome: "Velocidade média (últimas 3 sprints)", metodologias: "SH", sentido: "MAIOR_MELHOR", meta: null, limite: null, alerta: false, descricao: "Pontos concluídos por sprint (média móvel)." },
  { codigo: "PREVISIBILIDADE", nome: "Previsibilidade da sprint", metodologias: "S", sentido: "MAIOR_MELHOR", meta: null, limite: null, alerta: true, descricao: "Parcela dos pontos comprometidos entregue na última sprint." },
  { codigo: "BURNUP", nome: "Burn-up vs esperado (pp)", metodologias: "S", sentido: "MAIOR_MELHOR", meta: null, limite: null, alerta: false, descricao: "% do backlog concluído menos % das sprints planejadas já realizadas." },
  { codigo: "SPRINTS_ADICIONAIS", nome: "Sprints adicionais necessárias", metodologias: "S", sentido: "MENOR_MELHOR", meta: null, limite: null, alerta: true, descricao: "Sprints necessárias na velocidade atual além das ainda planejadas." },
  { codigo: "VARIACAO_ESCOPO", nome: "Variação de escopo (% do backlog inicial)", metodologias: "S", sentido: "MENOR_MELHOR", meta: null, limite: null, alerta: false, descricao: "Pontos adicionados ao backlog após o início." },
  { codigo: "THROUGHPUT", nome: "Throughput (itens concluídos, 30 dias)", metodologias: "KH", sentido: "MAIOR_MELHOR", meta: null, limite: null, alerta: false, descricao: "Taxa de entrega do fluxo." },
  { codigo: "LEAD_TIME", nome: "Lead time médio (dias)", metodologias: "K", sentido: "MENOR_MELHOR", meta: null, limite: null, alerta: false, descricao: "Da entrada no backlog até a conclusão." },
  { codigo: "CYCLE_TIME", nome: "Cycle time médio (dias)", metodologias: "K", sentido: "MENOR_MELHOR", meta: null, limite: null, alerta: false, descricao: "Do início do trabalho até a conclusão." },
  { codigo: "WIP", nome: "WIP vs limite", metodologias: "K", sentido: "MENOR_MELHOR", meta: null, limite: null, alerta: true, descricao: "Itens em andamento (incl. bloqueados) ÷ limite de WIP." },
  { codigo: "BLOQUEADOS", nome: "Itens bloqueados", metodologias: "K", sentido: "MENOR_MELHOR", meta: null, limite: null, alerta: true, descricao: "Itens marcados como bloqueados e não concluídos." },
  { codigo: "RISCOS_ALTOS", nome: "Riscos de prioridade alta", metodologias: "PSKH", sentido: "MENOR_MELHOR", meta: null, limite: null, alerta: true, descricao: "Riscos com pontuação ≥ 16 na matriz de riscos." },
  { codigo: "ATRASO_ENTREGA", nome: "Atraso vs data comprometida (dias)", metodologias: "PSKH", sentido: "MENOR_MELHOR", meta: null, limite: null, alerta: true, descricao: "Término previsto menos data de entrega comprometida (TAP)." },
] as const;

// Taxas indicativas do template (unidades por 1 USD, 04/12/2026). Confirmar antes de usar.
export const MOEDAS = [
  { codigo: "USD", nome: "Dólar americano", porUsd: 1 },
  { codigo: "EUR", nome: "Euro", porUsd: 0.9246 },
  { codigo: "BRL", nome: "Real", porUsd: 5.6934 },
  { codigo: "GBP", nome: "Libra esterlina", porUsd: 0.7683 },
  { codigo: "JPY", nome: "Iene japonês", porUsd: 160.8 },
] as const;
