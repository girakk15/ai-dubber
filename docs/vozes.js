// Lista das vozes com o botão de ouvir a amostra, como na tela de vozes do programa
const VOZES = [  // arquivo da amostra, nome, descrição, filme da fala que a amostra diz
  ["helena", "Helena", "calma e firme", "Forrest Gump"], ["bia", "Bia", "alegre e jovem", "Procurando Nemo"],
  ["clara", "Clara", "um pouco mais grave", "E o Vento Levou"], ["livia", "Lívia", "de ritmo ágil", "O Mágico de Oz"],
  ["marta", "Marta", "a mais grave delas", "A Malvada"], ["bruno", "Bruno", "animada e segura", "O Show de Truman"],
  ["otavio", "Otávio", "grave e calma", "O Poderoso Chefão"], ["caio", "Caio", "grave, de ritmo ágil", "O Sexto Sentido"],
  ["renato", "Renato", "tom médio", "De Volta para o Futuro"], ["heitor", "Heitor", "a mais grave", "O Senhor dos Anéis"]
];
const PLAY = '<svg class="i play" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.500v13l10.500-6.500z"/></svg>';
const BARRAS = '<span class="barras" aria-hidden="true"><i></i><i></i><i></i></span>';
const amostra = new Audio();
amostra.preload = "none";
let tocando = null;
function calar() {
  amostra.pause();
  if (tocando) { tocando.classList.remove("toca"); tocando.innerHTML = PLAY; tocando.setAttribute("aria-label", "Ouvir " + tocando.dataset.nome); }
  tocando = null;
  self.clima?.("calmo");
}
amostra.onended = calar;
const lista = document.getElementById("lista-vozes");
for (const [arquivo, nome, sobre, filme] of VOZES) {
  const li = document.createElement("li"), b = document.createElement("button");
  li.innerHTML = `<span><b></b><small></small></span>`;
  li.querySelector("b").textContent = nome;
  li.querySelector("small").textContent = `Voz ${sobre} · fala de ${filme}`;
  b.type = "button"; b.className = "bt ouvir"; b.dataset.nome = nome; b.innerHTML = PLAY; b.setAttribute("aria-label", "Ouvir " + nome);
  b.onclick = () => {
    const era = tocando === b;
    calar();
    if (era) return;
    tocando = b;
    b.classList.add("toca"); b.innerHTML = BARRAS; b.setAttribute("aria-label", "Parar " + nome);
    amostra.src = `vozes/${arquivo}.mp3`;
    amostra.play().then(() => { if (tocando === b) self.clima?.("ouvindo"); }, () => { if (tocando === b) calar(); });  // um clique em outra voz interrompe esta
  };
  li.append(b);
  lista.append(li);
}
