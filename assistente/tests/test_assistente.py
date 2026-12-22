"""O serviço de IA é simulado ao nível HTTP: o SDK verdadeiro lê o fluxo de eventos, sem rede nem custos."""

import json

import httpx2
import pytest

from assistente import agente
from assistente.formatar import para_html
from assistente.management.commands.configurar_ia import guardar_no_env
from assistente.models import Conversa

pytestmark = pytest.mark.django_db


def bloco_texto(texto, citacoes=()):
    return {"type": "text", "text": texto, "citations": [
        {"type": "web_search_result_location", "url": u, "title": t, "cited_text": "x", "encrypted_index": "e"}
        for u, t in citacoes]}


def pesquisa():
    return {"type": "server_tool_use", "id": "srvtoolu_1", "name": "web_search", "input": {"query": "PMI Angola"}}


def fluxo(blocos, motivo="end_turn"):
    eventos = [{"type": "message_start", "message": {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6", "content": [],
        "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}}]
    for i, b in enumerate(blocos):
        vazio = {**b, "text": "", "citations": []} if b["type"] == "text" else {**b, "input": {}}
        eventos.append({"type": "content_block_start", "index": i, "content_block": vazio})
        if b["type"] == "text":
            deltas = [{"type": "text_delta", "text": b["text"]}]
            deltas += [{"type": "citations_delta", "citation": c} for c in b["citations"]]
        else:
            deltas = [{"type": "input_json_delta", "partial_json": json.dumps(b["input"])}]
        eventos += [{"type": "content_block_delta", "index": i, "delta": d} for d in deltas]
        eventos.append({"type": "content_block_stop", "index": i})
    eventos.append({"type": "message_delta", "delta": {"stop_reason": motivo, "stop_sequence": None},
                    "usage": {"output_tokens": 5}})
    eventos.append({"type": "message_stop"})
    corpo = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in eventos)
    return httpx2.Response(200, text=corpo, headers={"content-type": "text/event-stream"})


def erro(codigo, tipo, mensagem="x"):
    return httpx2.Response(codigo, json={"type": "error", "error": {"type": tipo, "message": mensagem}})


@pytest.fixture
def servico(settings, monkeypatch):
    """Devolve a lista de pedidos recebidos; as respostas a dar ficam em servico.respostas."""
    import anthropic

    class Servico:
        pedidos: list = []
        respostas: list = []

    s = Servico()
    s.pedidos, s.respostas = [], []

    def tratar(pedido):
        s.pedidos.append(json.loads(pedido.content))
        return s.respostas.pop(0)

    settings.IA_CHAVE = "sk-ant-teste"
    monkeypatch.setattr(agente, "_cliente", lambda: anthropic.Anthropic(
        api_key="sk-ant-teste", max_retries=0, http_client=httpx2.Client(transport=httpx2.MockTransport(tratar))))
    return s


def perguntar(cliente, pergunta="Novidades?", conversa=""):
    r = cliente.post("/assistente/perguntar/", {"pergunta": pergunta, "conversa": conversa})
    assert r.status_code == 200
    return [json.loads(linha) for linha in b"".join(r.streaming_content).decode().splitlines()]


def test_pergunta_com_pesquisa_mostra_fontes_e_grava(cliente_admin, admin, servico):
    servico.respostas = [fluxo([pesquisa(), bloco_texto("Houve a IX Conferência.\n", [("https://a.test/x", "Ver Angola")]),
                                bloco_texto("Mais nada.")])]
    linhas = perguntar(cliente_admin)
    assert linhas[0] == {"estado": "A pesquisar na internet…"}
    assert "".join(x.get("texto", "") for x in linhas) == "Houve a IX Conferência.\nMais nada."
    assert 'href="https://a.test/x"' in linhas[-1]["html"] and "Ver Angola" in linhas[-1]["html"]
    c = Conversa.objects.get(utilizador=admin)
    assert [m.papel for m in c.mensagens.all()] == ["user", "assistant"]
    assert c.mensagens.last().fontes == [{"titulo": "Ver Angola", "url": "https://a.test/x"}]
    html = cliente_admin.get(linhas[-1]["endereco"]).content.decode()
    assert "Houve a IX Conferência." in html and "[1]" in html


def test_continua_a_conversa_so_com_texto(cliente_admin, servico):
    servico.respostas = [fluxo([bloco_texto("Primeira.")]), fluxo([bloco_texto("Segunda.")])]
    conversa = perguntar(cliente_admin, "Um?")[-1]["conversa"]
    assert perguntar(cliente_admin, "Dois?", conversa)[-1]["conversa"] == conversa
    assert servico.pedidos[1]["messages"] == [
        {"role": "user", "content": "Um?"}, {"role": "assistant", "content": "Primeira."},
        {"role": "user", "content": "Dois?"}]


def test_nao_envia_dados_dos_projectos(cliente_admin, servico):
    cliente_admin.post("/projetos/novo/", {"nome": "Obra Secreta", "metodologia": "PREDITIVA", "moeda_projeto": "EUR",
                                           "moeda_reporte": "USD", "inicio_referencia": "2027-01-04"})
    servico.respostas = [fluxo([bloco_texto("Olá.")])]
    perguntar(cliente_admin)
    enviado = json.dumps(servico.pedidos)
    assert "Obra Secreta" not in enviado and "ana@a.test" not in enviado


def test_retoma_pesquisa_em_pausa(cliente_admin, servico):
    servico.respostas = [fluxo([pesquisa()], "pause_turn"), fluxo([bloco_texto("Pronto.")])]
    assert "Pronto." in perguntar(cliente_admin)[-1]["html"]
    assert servico.pedidos[1]["messages"][-1]["role"] == "assistant"


@pytest.mark.parametrize("resposta, esperado", [
    (erro(401, "authentication_error"), "não é válida"),
    (erro(429, "rate_limit_error"), "limite"),
    (erro(400, "invalid_request_error", "Your credit balance is too low"), "saldo"),
    (erro(402, "billing_error"), "saldo"),
    (erro(529, "overloaded_error"), "indisponível"),
])
def test_erros_do_servico_nao_gravam(cliente_admin, servico, resposta, esperado):
    servico.respostas = [resposta]
    assert esperado in perguntar(cliente_admin)[-1]["erro"]
    assert not Conversa.objects.exists()


def test_recusa(cliente_admin, servico):
    servico.respostas = [fluxo([bloco_texto("Meia")], "refusal")]
    assert "segurança" in perguntar(cliente_admin)[-1]["erro"]
    assert not Conversa.objects.exists()


def test_sem_chave_explica_como_ligar(cliente_admin, settings):
    settings.IA_CHAVE = ""
    assert "configurar_ia.bat" in cliente_admin.get("/assistente/").content.decode()
    assert "falta a chave" in perguntar(cliente_admin)[-1]["erro"]


def test_conversa_e_privada(client, cliente_admin, admin, criar_utilizador):
    c = Conversa.objects.create(utilizador=admin, titulo="Minha")
    client.force_login(criar_utilizador("b@a.test", "ADMIN", organizacao=admin.organizacao))
    assert client.get(f"/assistente/{c.id}/").status_code == 404
    assert client.post(f"/assistente/{c.id}/apagar/").status_code == 404
    assert client.post("/assistente/perguntar/", {"pergunta": "x", "conversa": str(c.id)}).status_code == 404
    client.force_login(admin)
    client.post(f"/assistente/{c.id}/apagar/")
    assert not Conversa.objects.exists()


def test_perguntas_invalidas(cliente_admin):
    assert cliente_admin.post("/assistente/perguntar/", {"pergunta": " "}).status_code == 400
    assert cliente_admin.post("/assistente/perguntar/", {"pergunta": "x" * 4001}).status_code == 400
    assert cliente_admin.post("/assistente/perguntar/", {"pergunta": "x", "conversa": "abc"}).status_code == 404


def test_markdown_seguro():
    html = para_html("**a** <script>x</script> [l](javascript:alert(1)) ![i](https://a.test/i.png)\n\n|a|\n|-|\n|b|")
    assert "<strong>a</strong>" in html and "<table>" in html
    assert "<script" not in html and "href=\"javascript" not in html and "<img" not in html


def test_guardar_chave_mantem_o_resto_do_env(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DJANGO_DEBUG=1\nANTHROPIC_API_KEY=velha\nDATABASE_URL=sqlite:///dados.sqlite3")
    guardar_no_env(env, "ANTHROPIC_API_KEY", "nova")
    assert env.read_text() == "DJANGO_DEBUG=1\nDATABASE_URL=sqlite:///dados.sqlite3\nANTHROPIC_API_KEY=nova\n"
