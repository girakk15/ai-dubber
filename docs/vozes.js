// Lista das vozes com o botão de ouvir a amostra, como na tela de vozes do programa
const GRUPOS = [  // como no programa: pelo quanto cada voz exige do computador
  ["Moderadas", "Naturais, no tempo de sempre. As que a maioria dos computadores roda bem.", [
    ["helena", "Helena", "calma e firme", "Forrest Gump"], ["bia", "Bia", "alegre e jovem", "Procurando Nemo"],
    ["clara", "Clara", "um pouco mais grave", "E o Vento Levou"], ["livia", "Lívia", "de ritmo ágil", "O Mágico de Oz"],
    ["marta", "Marta", "a mais grave delas", "A Malvada"], ["bruno", "Bruno", "animada e segura", "O Show de Truman"],
    ["otavio", "Otávio", "grave e calma", "O Poderoso Chefão"], ["caio", "Caio", "grave, de ritmo ágil", "O Sexto Sentido"],
    ["renato", "Renato", "tom médio", "De Volta para o Futuro"], ["heitor", "Heitor", "a mais grave", "O Senhor dos Anéis"],
    ["dora", "Dora", "natural e tranquila", "Alice no País das Maravilhas"], ["alex", "Alex", "natural, de conversa", "Clube da Luta"],
    ["noel", "Noel", "calorosa, de Papai Noel", "Esqueceram de Mim"]]],
  ["Leves", "Mais simples e um pouco robóticas, mas rápidas em qualquer computador.", [
    ["cadu", "Cadu", "simples e direta", "Star Wars"], ["edu", "Edu", "simples, de leitura", "Matrix"],
    ["fabiana", "Fabiana", "simples e clara", "Mary Poppins"], ["jeferson", "Jeferson", "simples, tom médio", "Gladiador"]]],
  ["Pesadas", "Falam vários idiomas, mas demoram mais e pedem 8 GB de memória. Cada uma nasceu em outra língua e pode ter sotaque.", [
    ["raul", "Raul", "firme e expressiva", "Rocky Balboa"], ["igor", "Igor", "clara e jovem", "Coração Valente"],
    ["fausto", "Fausto", "grave e madura", "Homem-Aranha"], ["erico", "Érico", "animada", "Kung Fu Panda"],
    ["diego", "Diego", "jovem e solta", "O Rei Leão"], ["viviane", "Viviane", "viva e clara", "Jerry Maguire"],
    ["serena", "Serena", "suave e calma", "O Diabo Veste Prada"], ["ana", "Ana", "leve e alegre", "A Viagem de Chihiro"],
    ["sofia", "Sofia", "doce e próxima", "Ratatouille"]]],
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
for (const [titulo, sobreGrupo, vozes] of GRUPOS) {
  const g = document.createElement("li");
  g.className = "grupo";
  g.innerHTML = "<b></b><small></small>";
  g.querySelector("b").textContent = titulo;
  g.querySelector("small").textContent = sobreGrupo;
  lista.append(g);
  for (const [arquivo, nome, sobre, filme] of vozes) {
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
}
