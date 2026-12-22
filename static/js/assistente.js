/* Conversa com o assistente: envia a pergunta e mostra a resposta à medida que chega (uma linha JSON de cada vez). */
(function () {
  "use strict";
  var form = document.getElementById("perguntar");
  var caixa = document.getElementById("pergunta");
  var conversa = document.getElementById("conversa");
  var estado = document.getElementById("estado");
  var sugestoes = document.getElementById("sugestoes");
  var botao = form.querySelector("button[type=submit]");
  var ocupado = false;

  function fala(classe, texto) {
    var div = document.createElement("div");
    div.className = "fala " + classe;
    div.textContent = texto;
    conversa.appendChild(div);
    return div;
  }

  async function enviar(pergunta) {
    if (ocupado || !pergunta.trim()) return;
    ocupado = botao.disabled = true;
    var dados = new FormData(form);
    dados.set("pergunta", pergunta);
    var minha = fala("pessoa", pergunta);
    var dele = null;
    var concluido = false;
    caixa.value = "";
    if (sugestoes) sugestoes.hidden = true;
    estado.textContent = "A pensar…";

    function tratar(m) {
      if (m.erro) throw new Error(m.erro);
      if (m.estado) estado.textContent = m.estado;
      if (m.texto) {
        dele = dele || fala("agente a-escrever", "");
        dele.textContent += m.texto;
        estado.textContent = "A escrever…";
      }
      if (m.html) {
        dele = dele || fala("agente", "");
        dele.className = "fala agente";
        dele.innerHTML = m.html; // HTML já limpo no servidor
        form.elements.conversa.value = m.conversa;
        history.replaceState(null, "", m.endereco);
        concluido = true;
      }
    }

    try {
      var r = await fetch(form.action, { method: "POST", body: dados });
      if (r.redirected) { location.reload(); return; } // a sessão terminou
      if (!r.ok) {
        var corpo = await r.json().catch(function () { return {}; });
        throw new Error(corpo.erro || "A plataforma não aceitou a pergunta (erro " + r.status + ").");
      }
      var leitor = r.body.getReader();
      var decifrar = new TextDecoder();
      var resto = "";
      for (;;) {
        var parte = await leitor.read();
        if (parte.done) break;
        resto += decifrar.decode(parte.value, { stream: true });
        var linhas = resto.split("\n");
        resto = linhas.pop();
        linhas.filter(Boolean).forEach(function (l) { tratar(JSON.parse(l)); });
      }
      if (!concluido) throw new Error("A resposta foi interrompida. Tente outra vez.");
      estado.textContent = "";
    } catch (e) {
      // Nada ficou gravado: devolve a pergunta à caixa para tentar outra vez.
      minha.remove();
      if (dele) dele.remove();
      if (!caixa.value) caixa.value = pergunta;
      if (sugestoes && !conversa.children.length) sugestoes.hidden = false;
      estado.textContent = e instanceof TypeError ? "Sem ligação à plataforma. Veja se a janela preta está aberta." : e.message;
    } finally {
      ocupado = botao.disabled = false;
      caixa.focus();
    }
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); enviar(caixa.value); });
  caixa.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); enviar(caixa.value); }
  });
  if (sugestoes) sugestoes.addEventListener("click", function (e) {
    var b = e.target.closest("[data-pergunta]");
    if (b) enviar(b.dataset.pergunta);
  });
})();
