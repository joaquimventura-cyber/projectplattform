"""Catálogo de indicadores do "Painel de Controle" do template e moedas.

Metas, limites e alertas por omissão iguais aos do Painel de Controle do template.
"""

INDICADORES = [
    ("CPI", "CPI", "PH", "MAIOR_MELHOR", 1, 0.9, True, "Eficiência de custo: EV / AC (último período EVM válido)."),
    ("SPI", "SPI", "PH", "MAIOR_MELHOR", 1, 0.9, True, "Eficiência de prazo: EV / PV."),
    ("AVANCO_VS_PLANO", "Avanço vs plano (EV−PV)/BAC", "P", "MAIOR_MELHOR", 0, -0.1, False,
     "Avanço agregado menos planejado, em % do orçamento."),
    ("VAC_PCT", "Variação no término (VAC % BAC)", "P", "MAIOR_MELHOR", 0, -0.1, False,
     "Sobra (+) ou estouro (−) previsto no término."),
    ("MARCOS_ATRASADOS", "Marcos atrasados", "PH", "MENOR_MELHOR", 0, 2, True,
     "Marcos gerenciados vencidos e não concluídos."),
    ("VELOCIDADE", "Velocidade média (últimas 3 sprints)", "SH", "MAIOR_MELHOR", 30, 20, False,
     "Pontos concluídos por sprint (média móvel)."),
    ("PREVISIBILIDADE", "Previsibilidade da sprint", "S", "MAIOR_MELHOR", 0.9, 0.7, True,
     "Parcela dos pontos comprometidos entregue na última sprint."),
    ("BURNUP", "Burn-up vs esperado (pp)", "S", "MAIOR_MELHOR", 0, -0.15, False,
     "% do backlog concluído menos % das sprints planejadas já realizadas."),
    ("SPRINTS_ADICIONAIS", "Sprints adicionais necessárias", "S", "MENOR_MELHOR", 0, 2, True,
     "Sprints necessárias na velocidade atual além das ainda planejadas."),
    ("VARIACAO_ESCOPO", "Variação de escopo (% do backlog inicial)", "S", "MENOR_MELHOR", 0.1, 0.25, False,
     "Pontos adicionados ao backlog após o início."),
    ("THROUGHPUT", "Throughput (itens concluídos, 30 dias)", "KH", "MAIOR_MELHOR", 10, 5, False,
     "Taxa de entrega do fluxo."),
    ("LEAD_TIME", "Lead time médio (dias)", "K", "MENOR_MELHOR", 10, 20, False,
     "Da entrada no backlog até a conclusão."),
    ("CYCLE_TIME", "Cycle time médio (dias)", "K", "MENOR_MELHOR", 5, 10, False,
     "Do início do trabalho até a conclusão."),
    ("WIP", "WIP vs limite", "K", "MENOR_MELHOR", 1, 1.2, True,
     "Itens em andamento (incl. bloqueados) ÷ limite de WIP."),
    ("BLOQUEADOS", "Itens bloqueados", "K", "MENOR_MELHOR", 0, 3, True,
     "Itens marcados como bloqueados e não concluídos."),
    ("RISCOS_ALTOS", "Riscos de prioridade alta", "PSKH", "MENOR_MELHOR", 0, 3, True,
     "Riscos com pontuação ≥ 16 na matriz de riscos."),
    ("ATRASO_ENTREGA", "Atraso vs data comprometida (dias)", "PSKH", "MENOR_MELHOR", 0, 5, True,
     "Término previsto menos data de entrega comprometida (TAP)."),
]

# Formato do valor, como na coluna N do Painel: r = índice (2 casas), p = percentagem, i = inteiro, d = 1 casa.
FORMATOS = {
    "CPI": "r", "SPI": "r", "AVANCO_VS_PLANO": "p", "VAC_PCT": "p", "MARCOS_ATRASADOS": "i", "VELOCIDADE": "d",
    "PREVISIBILIDADE": "p", "BURNUP": "p", "SPRINTS_ADICIONAIS": "i", "VARIACAO_ESCOPO": "p", "THROUGHPUT": "i",
    "LEAD_TIME": "d", "CYCLE_TIME": "d", "WIP": "p", "BLOQUEADOS": "i", "RISCOS_ALTOS": "i", "ATRASO_ENTREGA": "i",
}

# Taxas indicativas do template (unidades por 1 USD, 04/12/2026). Confirmar antes de usar.
MOEDAS = [
    ("USD", "Dólar americano", "1"),
    ("EUR", "Euro", "0.9246"),
    ("BRL", "Real", "5.6934"),
    ("GBP", "Libra esterlina", "0.7683"),
    ("JPY", "Iene japonês", "160.8"),
]
DATA_TAXAS = "2026-12-04"


def carregar(apps) -> None:
    """Cria ou actualiza o catálogo (usado pela migração de dados)."""
    Indicador = apps.get_model("projetos", "Indicador")
    Moeda = apps.get_model("projetos", "Moeda")
    TaxaCambio = apps.get_model("projetos", "TaxaCambio")
    for codigo, nome, metod, sentido, meta, limite, alerta, desc in INDICADORES:
        Indicador.objects.update_or_create(codigo=codigo, defaults={
            "nome": nome, "metodologias": metod, "sentido": sentido, "meta_padrao": meta,
            "limite_padrao": limite, "alerta_padrao": alerta, "descricao": desc,
        })
    for codigo, nome, por_usd in MOEDAS:
        Moeda.objects.update_or_create(codigo_iso=codigo, defaults={"nome": nome})
        TaxaCambio.objects.update_or_create(
            moeda_id=codigo, data_ref=DATA_TAXAS, defaults={"unidades_por_usd": por_usd, "fonte": "Template Excel"}
        )


def completar_metas(apps) -> None:
    """Preenche metas e limites que ficaram em branco nos projectos já criados com o catálogo antigo."""
    Indicador = apps.get_model("projetos", "Indicador")
    MetaIndicador = apps.get_model("projetos", "MetaIndicador")
    for ind in Indicador.objects.all():
        MetaIndicador.objects.filter(indicador=ind, meta__isnull=True).update(meta=ind.meta_padrao)
        MetaIndicador.objects.filter(indicador=ind, limite_critico__isnull=True).update(limite_critico=ind.limite_padrao)
