"""Catálogo de indicadores do "Painel de Controle" do template e moedas.

meta / limite nulos = a definir por projecto (o Excel deixa em branco).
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
    ("VELOCIDADE", "Velocidade média (últimas 3 sprints)", "SH", "MAIOR_MELHOR", None, None, False,
     "Pontos concluídos por sprint (média móvel)."),
    ("PREVISIBILIDADE", "Previsibilidade da sprint", "S", "MAIOR_MELHOR", None, None, True,
     "Parcela dos pontos comprometidos entregue na última sprint."),
    ("BURNUP", "Burn-up vs esperado (pp)", "S", "MAIOR_MELHOR", None, None, False,
     "% do backlog concluído menos % das sprints planejadas já realizadas."),
    ("SPRINTS_ADICIONAIS", "Sprints adicionais necessárias", "S", "MENOR_MELHOR", None, None, True,
     "Sprints necessárias na velocidade atual além das ainda planejadas."),
    ("VARIACAO_ESCOPO", "Variação de escopo (% do backlog inicial)", "S", "MENOR_MELHOR", None, None, False,
     "Pontos adicionados ao backlog após o início."),
    ("THROUGHPUT", "Throughput (itens concluídos, 30 dias)", "KH", "MAIOR_MELHOR", None, None, False,
     "Taxa de entrega do fluxo."),
    ("LEAD_TIME", "Lead time médio (dias)", "K", "MENOR_MELHOR", None, None, False,
     "Da entrada no backlog até a conclusão."),
    ("CYCLE_TIME", "Cycle time médio (dias)", "K", "MENOR_MELHOR", None, None, False,
     "Do início do trabalho até a conclusão."),
    ("WIP", "WIP vs limite", "K", "MENOR_MELHOR", None, None, True,
     "Itens em andamento (incl. bloqueados) ÷ limite de WIP."),
    ("BLOQUEADOS", "Itens bloqueados", "K", "MENOR_MELHOR", None, None, True,
     "Itens marcados como bloqueados e não concluídos."),
    ("RISCOS_ALTOS", "Riscos de prioridade alta", "PSKH", "MENOR_MELHOR", None, None, True,
     "Riscos com pontuação ≥ 16 na matriz de riscos."),
    ("ATRASO_ENTREGA", "Atraso vs data comprometida (dias)", "PSKH", "MENOR_MELHOR", None, None, True,
     "Término previsto menos data de entrega comprometida (TAP)."),
]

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
