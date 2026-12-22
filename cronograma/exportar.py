"""Exportar o projecto para Excel, com as folhas e os cabeçalhos do template.

As folhas "02 Cronograma", "02d Dicionário EAP" e "03 Custos" têm os mesmos títulos de coluna que a
importação reconhece, por isso o ficheiro exportado pode voltar a ser importado.
"""

import io
from datetime import date
from decimal import Decimal

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from calc import escrever_predecessoras
from calc.cronograma import DependenciaEntrada
from projetos.models import Projeto

from . import evm as evm_servico
from . import painel as painel_servico
from . import planeamento
from .models import Dependencia

TITULO = Font(bold=True, size=14)
CABECALHO = Font(bold=True, color="FFFFFF")
FUNDO_CABECALHO = PatternFill("solid", fgColor="1F7A63")
FUNDO_CALCULADO = PatternFill("solid", fgColor="EDF0F3")
MOEDA = "#,##0.00"
PCT = "0.0%"
DATA = "DD/MM/YYYY"


def _num(v):
    if v is None:
        return None
    return float(v) if isinstance(v, Decimal) else v


def _r2(v, casas: int = 2):
    return None if v is None else round(v, casas)


def _folha(wb: Workbook, nome: str, titulo: str, nota: str, cabecalho: list[str], larguras: dict[int, int] | None = None,
           calculadas: set[int] | None = None):
    """Folha com título nas linhas 1–2 e cabeçalho na linha 4, como no template."""
    ws = wb.create_sheet(nome)
    ws["A1"], ws["A2"] = titulo, nota
    ws["A1"].font = TITULO
    ws["A2"].font = Font(italic=True, color="71717A")
    for j, t in enumerate(cabecalho, start=1):
        c = ws.cell(row=4, column=j, value=t)
        c.font, c.fill = CABECALHO, FUNDO_CABECALHO
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = (larguras or {}).get(j, max(12, min(40, len(t) + 4)))
    ws.freeze_panes = "A5"
    ws._calculadas = calculadas or set()
    return ws


def _linha(ws, valores: list, formatos: dict[int, str] | None = None):
    ws.append(valores)
    r = ws.max_row
    for j, f in (formatos or {}).items():
        ws.cell(row=r, column=j).number_format = f
    for j in ws._calculadas:
        ws.cell(row=r, column=j).fill = FUNDO_CALCULADO


def _tap(wb: Workbook, projeto: Projeto) -> None:
    ws = wb.create_sheet("01 Termo de Abertura")
    ws["A1"] = "01 • Termo de Abertura do Projecto (TAP)"
    ws["A1"].font = TITULO
    ws.append([])
    ws.append([])
    ws.append(["Campo", "Informações do projecto"])
    for c in ws[4]:
        c.font, c.fill = CABECALHO, FUNDO_CABECALHO
    tap = getattr(projeto, "termo_abertura", None)
    termino = max((a.calc_termino for a in projeto.atividades.all() if a.calc_termino), default=None)
    campos = [
        ("Nome do projecto", projeto.nome),
        ("Metodologia", projeto.get_metodologia_display()),
        ("Moeda do projecto / de reporte", f"{projeto.moeda_projeto} / {projeto.moeda_reporte}"),
    ]
    if tap:
        campos += [
            ("Elaborado por", tap.elaborado_por), ("Organização / contexto", tap.organizacao_contexto),
            ("Problema a resolver / necessidade de negócio", tap.problema), ("Objectivo do projecto", tap.objetivo),
            ("Benefício esperado", tap.beneficio), ("Escopo incluído", tap.escopo_incluido),
            ("Exclusões de escopo", tap.exclusoes), ("Stakeholders principais", tap.stakeholders),
            ("Patrocinador (sponsor)", tap.patrocinador), ("Gerente do projecto", tap.gerente),
            ("Premissas principais", tap.premissas), ("Restrições", tap.restricoes),
            ("Critérios de sucesso", tap.criterios_sucesso), ("Horizonte de referência (meses)", tap.horizonte_meses),
            ("Início de referência", tap.inicio_referencia),
            ("Data de término do projecto (automática)", termino),
            ("Data de entrega comprometida", tap.data_entrega_comprometida),
            ("Aprovado por", tap.aprovado_por),
        ]
    for rotulo, valor in campos:
        ws.append([rotulo, valor])
        if isinstance(valor, date):
            ws.cell(row=ws.max_row, column=2).number_format = DATA
        ws.cell(row=ws.max_row, column=2).alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 42, 90


def _cronograma(wb: Workbook, projeto: Projeto) -> None:
    colunas = list(projeto.colunas.all())
    cab = ["Id", "Nível", "EDT", "Nome da tarefa", "Duração informada", "Início mínimo (opcional)",
           "Término informado (opcional)", "Predecessoras", "Nomes dos recursos", "Custo total automático", "Marco",
           "% concluída", *[c.nome for c in colunas], "Início calculado", "Término calculado",
           "Duração calculada (dias úteis)", "Tipo", "Custo informado da atividade"]
    n = len(colunas)
    calc = {10, 13 + n, 14 + n, 15 + n, 16 + n}
    ws = _folha(wb, "02 Cronograma", "02 • Cronograma do projecto",
                "Exportado da plataforma. As colunas a cinzento são calculadas; ao importar, só as outras são lidas.",
                cab, {4: 40, 8: 16, 9: 20}, calc)
    deps: dict = {}
    for suc, pred, tipo, lag in Dependencia.objects.filter(sucessora__projeto=projeto).values_list(
            "sucessora_id", "predecessora__id_exibicao", "tipo", "defasagem_dias"):
        deps.setdefault(suc, []).append(DependenciaEntrada(pred, tipo, lag))
    tipos = {"RESUMO": "Resumo", "ATIVIDADE": "Atividade", "MARCO": "Marco"}
    for a in planeamento.atividades_ordenadas(projeto):
        extras = [a.extras.get(str(c.id), "") for c in colunas]
        extras = [_num(Decimal(v)) if c.tipo == "NUMERO" and v and _numero_ok(v) else
                  (date.fromisoformat(v) if c.tipo == "DATA" and v and len(v) == 10 else v)
                  for c, v in zip(colunas, extras, strict=True)]
        _linha(ws, [
            a.id_exibicao, len(a.edt.split(".")), a.edt, a.nome, _num(a.duracao_dias), a.inicio_minimo, a.termino_informado,
            escrever_predecessoras(sorted(deps.get(a.id, []), key=lambda d: d.predecessora)), a.recursos,
            _num(a.calc_custo), "Sim" if a.marco else "Não", float(a.pct_concluido) / 100, *extras,
            a.calc_inicio, a.calc_termino, _num(a.calc_duracao), tipos.get(a.calc_tipo or "", ""), _num(a.custo_informado),
        ], {6: DATA, 7: DATA, 10: MOEDA, 12: PCT, 13 + n: DATA, 14 + n: DATA, 17 + n: MOEDA,
            **{13 + k: DATA for k, c in enumerate(colunas) if c.tipo == "DATA"}})


def _numero_ok(v: str) -> bool:
    try:
        Decimal(v)
    except ArithmeticError:
        return False
    return True


def _eap(wb: Workbook, projeto: Projeto) -> None:
    nos, _, resumo = planeamento.eap(projeto)
    ws = _folha(wb, "02b EAP", "02b • EAP — Estrutura Analítica do Projecto",
                f"Entregáveis nível 1: {resumo['entregaveis_nivel1']} · pacotes de trabalho: {resumo['pacotes']} · "
                f"dicionário preenchido: {resumo['dicionario_pct']}%",
                ["Código EAP (EDT)", "Nível", "Elemento da EAP / Entregável", "Classificação",
                 f"Custo ({projeto.moeda_projeto})"], {3: 50, 4: 22})
    for no in nos:
        _linha(ws, [no.atividade.edt, no.nivel, "   " * (no.nivel - 1) + no.atividade.nome, no.classificacao,
                    _num(no.atividade.calc_custo)], {5: MOEDA})
    ws = _folha(wb, "02d Dicionário EAP", "02d • Dicionário da EAP",
                "Pode editar as colunas C:J e importar esta folha de volta no ecrã da EAP.",
                ["Código EAP", "Pacote de trabalho", "Descrição / escopo", "Entregável", "Critério de aceitação",
                 "Responsável", "Dependências", "Premissas / restrições", "Evidência", "Status"],
                {2: 30, 3: 50, 4: 30, 5: 40, 8: 30, 9: 30})
    for no in nos:
        d = no.dicionario
        _linha(ws, [no.atividade.edt, no.atividade.nome,
                    *([getattr(d, c) for c in planeamento.CAMPOS_DICIONARIO] if d else [""] * 8)])
        for c in ws[ws.max_row]:
            c.alignment = Alignment(wrap_text=True, vertical="top")


def _custos(wb: Workbook, projeto: Projeto) -> None:
    calc, totais = planeamento.calcular_orcamento(projeto, planeamento.carregar_orcamento(projeto))
    mp, mr = projeto.moeda_projeto, projeto.moeda_reporte
    ws = _folha(wb, "03 Custos", "03 • Orçamento e linha de base",
                f"Custos em {mp} por código EAP. Reserva % como fracção (10% = 0,1), como no template.",
                ["ID Atividade (EDT)", "Categoria", "Técnica", "Custo base", "Reserva %", f"Reserva {mp}", "Total",
                 "Premissa", "Risco associado", "Atividade (cronograma)", "Custo no cronograma",
                 "Diferença vs cronograma", f"Total ({mr})"], {8: 30, 9: 30, 10: 30}, {6, 7, 10, 11, 12, 13})
    for r in calc:
        reserva = planeamento.ler_numero(r.linha.reserva_pct)
        _linha(ws, [r.linha.edt, r.linha.categoria, r.linha.tecnica, r.base,
                    reserva / 100 if isinstance(reserva, float) else None, r.reserva, r.total, r.linha.premissa,
                    r.linha.risco, r.atividade.nome if r.atividade else ("⚠ EDT não encontrado" if r.linha.edt else ""),
                    r.custo_cronograma, r.diferenca, _r2(r.total_reporte)],
               {4: MOEDA, 5: PCT, 6: MOEDA, 7: MOEDA, 11: MOEDA, 12: MOEDA, 13: MOEDA})
    ws.append([])
    ws.append([None, None, None, "TOTAL BASE", None, "TOTAL RESERVA", "TOTAL PROJECTO", None, None, None,
               "TOTAL CRONOGRAMA", "Orçamento − cronograma", f"TOTAL ({mr})"])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    _linha(ws, [None, None, None, totais["base"], None, totais["reserva"], totais["total"], None, None, None,
                totais["custo_cronograma"], totais["diferenca"], _r2(totais["total_reporte"])],
           {4: MOEDA, 6: MOEDA, 7: MOEDA, 11: MOEDA, 12: MOEDA, 13: MOEDA})


def _linha_base(wb: Workbook, projeto: Projeto) -> None:
    lb = evm_servico.linha_base_activa(projeto)
    if lb is None:
        return
    comparacao, _ = planeamento.comparar(projeto, lb)
    ws = _folha(wb, "Linha de base", f"Linha de base v{lb.versao} × cronograma actual",
                f"Aprovada por {lb.aprovado_por} em {timezone.localtime(lb.aprovado_em):%d/%m/%Y}. {lb.motivo}".strip(),
                ["EDT", "Tarefa", "Início (base)", "Início (actual)", "Desvio início (dias)", "Término (base)",
                 "Término (actual)", "Desvio término (dias)", "Custo (base)", "Custo (actual)", "Variação de custo",
                 "Situação"], {2: 36, 12: 24})
    for c in comparacao:
        _linha(ws, [c.edt, c.nome, c.item.inicio if c.item else None, c.atual.calc_inicio if c.atual else None,
                    c.desvio_inicio, c.item.termino if c.item else None, c.atual.calc_termino if c.atual else None,
                    c.desvio_termino, _num(c.item.custo) if c.item else None,
                    _num(c.atual.calc_custo) if c.atual else None, c.variacao_custo, c.situacao],
               {3: DATA, 4: DATA, 6: DATA, 7: DATA, 9: MOEDA, 10: MOEDA, 11: MOEDA})
    ws = _folha(wb, "02c Físico-Financeiro", f"02c • Físico-financeiro planeado (linha de base v{lb.versao})",
                "Custo e trabalho de cada tarefa repartidos pelos meses na proporção dos dias úteis.",
                ["Mês", "Físico %", "Físico acumulado %", f"Financeiro ({projeto.moeda_projeto})",
                 "Financeiro acumulado"])
    for m in planeamento.meses_linha_base(lb):
        _linha(ws, [m["mes"], round(m["fisico"] / 100, 6), round(m["fisico_acum"] / 100, 6), round(m["financeiro"], 2),
                    round(m["financeiro_acum"], 2)],
               {1: "MM/YYYY", 2: PCT, 3: PCT, 4: MOEDA, 5: MOEDA})


def _evm(wb: Workbook, projeto: Projeto) -> None:
    lb = evm_servico.linha_base_activa(projeto)
    if lb is None:
        return
    lista, _ = evm_servico.calcular(projeto, lb, evm_servico.periodos(projeto, lb))
    ws = _folha(wb, "07 Controle EVM", "Controlo EVM | medição e decisões",
                f"Método do EV: {projeto.get_metodo_ev_display()} · BAC {float(lb.custo_total):,.2f} · linha de base "
                f"v{lb.versao}",
                ["Período (mês)", "Mês", "PV acumulado", "EV acumulado", "AC acumulado", "CV", "SV", "CPI", "SPI",
                 "Leitura executiva", "Ação aplicada / sugerida", "EAC (BAC / CPI)", "VAC", "EV informado (manual)",
                 "Avanço validado acumulado (%)", "Validação dos dados"], {10: 28, 11: 40, 16: 24},
                {3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 16})
    for p in lista:
        c = p.calc
        avanco = planeamento.ler_numero(p.avanco)
        ev_inf = planeamento.ler_numero(p.ev)
        ac = planeamento.ler_numero(p.ac)
        _linha(ws, [p.numero, p.mes, p.pv, c.ev, ac if isinstance(ac, float) else None, c.cv, c.sv, _r2(c.cpi, 4),
                    _r2(c.spi, 4),
                    c.leitura if c.validacao != "Sem registro" else "", c.acao_sugerida, c.eac, c.vac,
                    ev_inf if isinstance(ev_inf, float) else None,
                    avanco / 100 if isinstance(avanco, float) else None, c.validacao],
               {2: "MM/YYYY", 3: MOEDA, 4: MOEDA, 5: MOEDA, 6: MOEDA, 7: MOEDA, 8: "0.00", 9: "0.00", 12: MOEDA,
                13: MOEDA, 14: MOEDA, 15: PCT})


def _painel(wb: Workbook, projeto: Projeto) -> None:
    hoje = painel_servico.data_referencia(projeto)
    linhas = painel_servico.calcular(projeto, hoje)
    ws = _folha(wb, "Painel de Controle", "Painel de controlo — metas, alertas e acompanhamento",
                f"Data de referência {hoje:%d/%m/%Y} · metodologia {projeto.get_metodologia_display()} · "
                f"destinatários: {'; '.join(painel_servico.destinatarios(projeto)) or '—'}",
                ["#", "Indicador", "Aplica-se a", "Melhor", "Meta", "Limite crítico", "Valor atual", "Situação",
                 "Alerta por e-mail?", "Disparado?", "O que mede"], {2: 36, 3: 20, 11: 50})
    for k, l in enumerate(linhas, start=1):
        _linha(ws, [k, l.indicador.nome, l.aplica_txt, "↑" if l.indicador.sentido == "MAIOR_MELHOR" else "↓",
                    l.meta_txt, l.limite_txt, l.valor_txt if l.aplica else "n.a.", l.situacao,
                    "Sim" if l.meta.alerta_email else "Não", "ALERTA" if l.disparado else "—", l.indicador.descricao])


def exportar(projeto: Projeto) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    _tap(wb, projeto)
    _painel(wb, projeto)
    _cronograma(wb, projeto)
    _eap(wb, projeto)
    _linha_base(wb, projeto)
    _custos(wb, projeto)
    _evm(wb, projeto)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
