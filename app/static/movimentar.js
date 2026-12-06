// Melhorias progressivas da Tela 2 (ajustes da 1ª rodada de validação).
// Sem JavaScript o formulário continua funcionando normalmente.
(function () {
  // Busca por nome na lista de insumos.
  var busca = document.getElementById("busca_insumo");
  var lista = document.getElementById("item_id");
  busca.hidden = false;
  busca.addEventListener("input", function () {
    var termo = busca.value.trim().toLowerCase();
    var primeiro = null;
    Array.prototype.forEach.call(lista.options, function (opcao) {
      if (!opcao.value) return;
      var combina = opcao.text.toLowerCase().indexOf(termo) !== -1;
      opcao.hidden = !combina;
      if (combina && !primeiro) primeiro = opcao;
    });
    if (termo && primeiro) lista.value = primeiro.value;
  });

  // A validade do lote só aparece quando o tipo é "Entrada".
  var bloco = document.getElementById("bloco-validade");
  function atualizarValidade() {
    var entrada = document.querySelector("input[name=tipo][value=entrada]").checked;
    bloco.hidden = !entrada;
  }
  document.querySelectorAll("input[name=tipo]").forEach(function (r) {
    r.addEventListener("change", atualizarValidade);
  });
  atualizarValidade();
})();
