/* Modo claro / nocturno. Sem escolha guardada segue o sistema; a escolha fica neste browser. */
(function () {
  "use strict";
  var CHAVE = "tema";
  var raiz = document.documentElement;
  var sistema = window.matchMedia("(prefers-color-scheme: dark)");

  function guardado() {
    try { return localStorage.getItem(CHAVE); } catch (e) { return null; }
  }
  function aplicar() {
    var g = guardado();
    raiz.dataset.tema = g === "claro" || g === "escuro" ? g : sistema.matches ? "escuro" : "claro";
    mostrar();
  }
  function mostrar() {
    var botao = document.querySelector("[data-alternar-tema]");
    if (!botao) return;
    var escuro = raiz.dataset.tema === "escuro";
    botao.hidden = false;
    botao.textContent = (escuro ? "☾" : "☀") + " Modo nocturno: " + (escuro ? "ligado" : "desligado");
  }

  aplicar();
  sistema.addEventListener("change", aplicar);
  // Outra aba mudou o modo.
  window.addEventListener("storage", function (e) { if (e.key === CHAVE) aplicar(); });
  document.addEventListener("DOMContentLoaded", function () {
    mostrar();
    document.querySelector("[data-alternar-tema]").addEventListener("click", function () {
      var novo = raiz.dataset.tema === "escuro" ? "claro" : "escuro";
      raiz.dataset.tema = novo;
      try { localStorage.setItem(CHAVE, novo); } catch (e) { /* sem armazenamento: vale só nesta página */ }
      mostrar();
    });
  });
})();
