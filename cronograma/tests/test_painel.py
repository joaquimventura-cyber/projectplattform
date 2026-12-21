from datetime import date
from io import StringIO

import pytest
from django.core import mail
from django.core.management import call_command

from contas.models import PapelOrg
from cronograma.painel import calcular, emails_extra, enviar_alertas
from projetos.models import AlertaEnviado, MembroProjeto, MetaIndicador

from .test_evm import com_linha_base  # noqa: F401 - fixture
from .test_planeamento import projeto  # noqa: F401 - fixture

pytestmark = pytest.mark.django_db
HOJE = date(2027, 2, 1)


def url(p):
    return f"/projetos/{p.id}/painel/"


def por_codigo(linhas):
    return {l.indicador.codigo: l for l in linhas}


def medir(cliente, p, ac, avanco):
    cliente.post(f"/projetos/{p.id}/evm/", {"acao": "guardar", "metodo_ev": "AVANCO", "p-1-ac": ac, "p-1-avanco": avanco})


def test_metas_por_omissao_do_template(cliente_admin, projeto):  # noqa: F811
    m = MetaIndicador.objects.get(projeto=projeto, indicador_id="ATRASO_ENTREGA")
    assert (float(m.meta), float(m.limite_critico), m.alerta_email) == (0, 5, True)


def test_situacao_dos_indicadores(cliente_admin, com_linha_base):  # noqa: F811
    p = com_linha_base
    linhas = por_codigo(calcular(p, HOJE))
    assert linhas["CPI"].situacao == "Sem dados" and "medição EVM" in linhas["CPI"].nota
    assert linhas["VELOCIDADE"].situacao == "n.a." and not linhas["VELOCIDADE"].aplica  # Scrum, projecto preditivo
    assert "fase 2" in linhas["RISCOS_ALTOS"].nota
    # Entrega (marco) a 25/01/2027 por concluir → 1 marco atrasado a 01/02 (Atenção: meta 0, limite 2).
    assert (linhas["MARCOS_ATRASADOS"].valor, linhas["MARCOS_ATRASADOS"].situacao) == (1, "Atenção")

    medir(cliente_admin, p, "1000", "50")  # CPI 0,75 e SPI 0,50 → críticos
    linhas = por_codigo(calcular(p, HOJE))
    assert linhas["CPI"].valor_txt == "0,75" and linhas["CPI"].situacao == "Crítico" and linhas["CPI"].disparado
    assert linhas["AVANCO_VS_PLANO"].valor_txt == "-50,0%" and not linhas["AVANCO_VS_PLANO"].disparado  # sem alerta


def test_enviar_alertas_uma_vez_por_dia(cliente_admin, com_linha_base, admin):  # noqa: F811
    p = com_linha_base
    medir(cliente_admin, p, "1000", "50")
    MembroProjeto.objects.filter(projeto=p).update(recebe_alertas=False)
    r = enviar_alertas(p, HOJE)
    assert not r.enviado and "nenhum destinatário" in r.texto and not mail.outbox
    MembroProjeto.objects.filter(projeto=p).update(recebe_alertas=True)
    p.alertas_emails_extra = "sofia@fora.test"
    p.save()
    r = enviar_alertas(p, HOJE)
    assert r.enviado and r.alertas == 2
    [m] = mail.outbox
    assert m.to == ["ana@a.test", "sofia@fora.test"]
    assert "2 alerta(s) — 01/02/2027" in m.subject
    assert "• CPI: 0,75 (meta 1,00; limite crítico 0,90)" in m.body and f"/projetos/{p.id}/painel/" in m.body
    assert AlertaEnviado.objects.filter(projeto=p, data=HOJE).count() == 2
    assert not enviar_alertas(p, HOJE).enviado and len(mail.outbox) == 1  # não repete no mesmo dia


def test_configurar_metas_e_destinatarios(cliente_admin, com_linha_base, admin):  # noqa: F811
    p = com_linha_base
    membro = MembroProjeto.objects.get(projeto=p)
    dados = {"acao": "guardar", "i-CPI-meta": "1", "i-CPI-limite": "0,8", "i-CPI-alerta": "on",
             "i-AVANCO_VS_PLANO-meta": "0", "i-AVANCO_VS_PLANO-limite": "-20", f"m-{membro.id}-alertas": "on",
             "emails_extra": "x@y.test; z@w.test"}
    r = cliente_admin.post(url(p), dados, follow=True).content.decode()
    assert "Configuração do painel guardada" in r
    cpi = MetaIndicador.objects.get(projeto=p, indicador_id="CPI")
    av = MetaIndicador.objects.get(projeto=p, indicador_id="AVANCO_VS_PLANO")
    assert (float(cpi.limite_critico), cpi.alerta_email, float(av.limite_critico)) == (0.8, True, -0.2)
    assert not MetaIndicador.objects.get(projeto=p, indicador_id="SPI").alerta_email  # caixa desmarcada
    membro.refresh_from_db()
    p.refresh_from_db()
    assert membro.recebe_alertas and p.alertas_emails_extra == "x@y.test; z@w.test"

    r = cliente_admin.post(url(p), {**dados, "i-CPI-limite": "1,2", "emails_extra": "não-é-email"}).content.decode()
    assert "lado pior da meta" in r and "E-mails inválidos: não-é-email" in r and 'value="1,2"' in r
    assert float(MetaIndicador.objects.get(projeto=p, indicador_id="CPI").limite_critico) == 0.8


def test_botao_enviar_e_pagina(cliente_admin, com_linha_base):  # noqa: F811
    p = com_linha_base
    medir(cliente_admin, p, "1000", "50")
    MembroProjeto.objects.filter(projeto=p).update(recebe_alertas=True)
    r = cliente_admin.get(url(p)).content.decode()
    assert "Alertas disparados" in r and "ALERTA" in r and "servidor de e-mail ainda não está configurado" in r
    r = cliente_admin.post(url(p), {"acao": "enviar"}, follow=True).content.decode()
    assert "alerta(s) enviados para ana@a.test" in r and len(mail.outbox) == 1
    assert "Alertas enviados" in r and "Ainda não foi enviado" not in r


def test_patrocinador_nao_configura(cliente_admin, com_linha_base, client, criar_utilizador, admin):  # noqa: F811
    s = criar_utilizador("sofia@a.test", PapelOrg.MEMBRO, organizacao=admin.organizacao)
    MembroProjeto.objects.create(projeto=com_linha_base, utilizador=s, papel="PATROCINADOR")
    client.force_login(s)
    r = client.get(url(com_linha_base)).content.decode()
    assert "Só o gerente" in r and "Guardar configuração" not in r
    assert client.post(url(com_linha_base), {"acao": "enviar"}).status_code == 403


def test_comando_diario(cliente_admin, com_linha_base):  # noqa: F811
    p = com_linha_base
    p.data_referencia = HOJE
    p.save()
    medir(cliente_admin, p, "1000", "50")
    MembroProjeto.objects.filter(projeto=p).update(recebe_alertas=True)
    out = StringIO()
    call_command("enviar_alertas", stdout=out)
    assert "2 alerta(s) enviados" in out.getvalue() and len(mail.outbox) == 1
    call_command("enviar_alertas", stdout=StringIO())
    assert len(mail.outbox) == 1


def test_emails_extra():
    assert emails_extra("a@b.pt; c@d.pt,\nmau") == (["a@b.pt", "c@d.pt"], ["mau"])
