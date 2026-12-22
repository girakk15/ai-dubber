const FIXAS = ["escolha", "destino", "tradutor", "qualidade"];
const PARES = ["qualidade", "tradutor"];  // aparecem na tela inicial (com 0 no nome) e na das vozes, sempre iguais
let est = {}, vozes = null, elenco = {}, chaveElenco = "", tocando = null;
const som = new Audio();

// ---- qualidade da voz: a recomendada depende do PC, e quem quiser troca tempo por qualidade
let niveis = null;
const minutos = m => m < 1 ? "menos de 1 min" : "cerca de " + Math.round(m) + " min";
function encherNiveis() {
  const rec = niveis.itens.find(n => n.id === niveis.recomendada);
  for (const i of ["qualidade", "qualidade0"]) $(i).replaceChildren(new Option(`Recomendada (${rec.nome})`, "auto"),
    ...niveis.itens.map(n => new Option(`${n.nome}: ${minutos(n.min10)}`, n.id)));
}
function notaNivel() {
  if (!niveis) return;  // ainda abrindo
  const v = $("qualidade").value, n = niveis.itens.find(n => n.id === (v === "auto" ? niveis.recomendada : v));
  for (const p of document.querySelectorAll(".nota-voz")) p.textContent = `${n.desc} Neste dispositivo, ${minutos(n.min10)} para cada 10 de fala. Vale para as vozes Supertonic.`;
}

// ---- opções lembradas entre usos
const valor = c => c.type === "checkbox" ? c.checked : c.value;
const guardar = () => localStorage.setItem("opcoes", JSON.stringify({ v:4, ...Object.fromEntries(FIXAS.map(i => [i, valor($(i))])) }));
const NOTAS = { auto:"Traduz sozinho neste dispositivo, sem conta.", claude:"No meio, você leva o texto pronto para a sua IA e traz a resposta." };
function resumir() {
  for (const p of document.querySelectorAll(".nota-trad")) { p.textContent = NOTAS[$("tradutor").value]; p.hidden = !p.textContent; }
  // fechadas, as opções viram uma frase curta: o idioma e só o que foge do automático
  const q = niveis && niveis.itens.find(n => n.id === $("qualidade").value);
  $("resumo").textContent = ["Opções: " + ($("destino").selectedOptions[0]?.text || "português"), $("escolha").value === "antes" && "escolher a voz", q && "qualidade " + q.nome.toLowerCase(),
    $("tradutor").value === "claude" && "sua IA traduz"].filter(Boolean).join(", ");
}
const igualar = (de, para) => { const c = $(de).type === "checkbox" ? "checked" : "value"; $(para)[c] = $(de)[c]; };
function lembrar() {
  let o = {};
  try { o = JSON.parse(localStorage.getItem("opcoes")) || {}; } catch (e) {}
  if (!(o.v >= 3) || o.v === 3 && o.tradutor === "claude") delete o.tradutor;  // era o padrão, não uma escolha
  for (const i of FIXAS) {
    if (!(i in o)) continue;
    const c = $(i);
    if (c.type === "checkbox") c.checked = !!o[i];
    else if ([...c.options].some(x => x.value === o[i])) c.value = o[i];
  }
  for (const i of PARES) igualar(i, i + "0");
  resumir();
}

function estrelas(n) {
  const s = el("span", { className:"estrelas" }, "★".repeat(n), el("s", {}, "★".repeat(5 - n)));
  s.setAttribute("role", "img");
  s.setAttribute("aria-label", n + " de 5 estrelas");
  return s;
}

// ---- elenco
// manter: trocar a qualidade refaz as contas de tempo, mas não desfaz a voz que a pessoa escolheu
async function carregarVozes(idioma, manter) {
  vozes = await (await fetch("/api/vozes?idioma=" + encodeURIComponent(idioma) + "&qualidade=" + $("qualidade").value)).json();
  elenco = manter ? { ...vozes.elenco, ...elenco } : { ...vozes.elenco };
  if (!manter) parar();
  desenharElenco();
}
const daVez = () => { const p = est.pessoas[0], l = vozes.pessoas[p.id]; return l.find(x => x.id === elenco[p.id]) || l[0]; };

// as vozes vêm em três grupos, pelo quanto exigem do PC; em cada um, a que mais combina com o vídeo vem primeiro
const GRUPOS = { leve:"Simples e rápidas. Rodam em qualquer PC.", moderado:"Naturais, no tempo de sempre.",
  pesado:"Falam vários idiomas, mas demoram mais e pedem 8 GB de memória." };
const tamanho = mb => mb >= 1000 ? (mb / 1000).toLocaleString("pt-BR", { maximumFractionDigits:1 }) + " GB" : mb + " MB";
function tempoGrupo(itens) {
  const [a, b] = [Math.min(...itens.map(x => x.min10)), Math.max(...itens.map(x => x.min10))].map(m => Math.max(1, Math.round(m)));
  const m = itens[0].min10 < 1 && b === 1 ? "menos de 1 min" : a === b ? `cerca de ${a} min` : `de ${a} a ${b} min`;
  return `Neste dispositivo, ${m} para cada 10 de fala.`;
}
function linhaVoz(x, p, melhor) {
  const r = el("input", { type:"radio", name:"voz", checked: x.id === daVez().id, disabled: !!x.trancada });
  r.onchange = () => { elenco[p.id] = x.id; $("b-voz").textContent = x.nome; if (tocando) ouvir(x.id); };  // ouvindo uma, trocar já toca a outra: dá para comparar
  r.onkeydown = e => { if (e.key === " " && r.checked && !e.ctrlKey) { e.preventDefault(); ouvir(x.id); } };
  const motivo = x.motivo ? ". " + x.motivo[0].toUpperCase() + x.motivo.slice(1) : "";
  const baixar = x.baixar_mb ? `. Baixa ${tamanho(x.baixar_mb)} na primeira vez` : "";
  const selo = x.trancada ? [el("em", { className:"assina" }, "Assinantes")] : melhor && p.tom && !limitado ? [el("em", {}, "Mais indicada")] : [];
  return el("li", { className: x.trancada ? "trancada" : "" }, el("label", {}, r, el("span", {}, el("b", {}, x.nome), el("i", { className:"familia" }, x.familia), ...selo),
    el("small", {}, (x.genero === "f" ? "Feminina. " : "Masculina. ") + x.desc + motivo + baixar), ...(notas ? [estrelas(x.estrelas)] : [])), botaoOuvir(x));
}
let notas = false;
function desenharElenco() {
  const p = est.pessoas[0], lista = vozes.pessoas[p.id];
  notas = new Set(lista.map(x => x.estrelas)).size > 1;  // todas com 5 estrelas não ajuda a escolher
  $("b-voz").textContent = daVez().nome;
  const linhas = [];
  const pesos = Object.entries(vozes.pesos).sort(([a], [b]) => (b === vozes.indicado) - (a === vozes.indicado));  // o grupo indicado para este PC vem primeiro
  for (const [peso, nome] of pesos) {
    const itens = lista.filter(x => x.peso === peso);
    if (!itens.length) continue;
    const indicado = peso === vozes.indicado ? [el("em", { className:"indicado" }, "Indicadas para este PC")] : [];
    linhas.push(el("li", { className:"grupo", role:"presentation" }, el("div", {}, el("b", {}, nome), ...indicado), el("small", {}, GRUPOS[peso] + " " + tempoGrupo(itens))));
    linhas.push(...itens.map(x => linhaVoz(x, p, x === lista[0])));
  }
  $("pessoas-lista").replaceChildren(...linhas);
  $("pessoas-lista").querySelector("input:checked")?.closest("li").scrollIntoView({ block:"nearest" });
}

// ---- ouvir amostras
function botaoOuvir(v) {
  const b = el("button", { type:"button", className:"bt ouvir", onclick:() => ouvir(v.id) });
  b.dataset.voz = v.id;
  b.dataset.nome = v.nome;
  pintarOuvir(b, "");
  return b;
}
function pintarOuvir(b, modo) {  // "", "abre" ou "toca"
  b.className = "bt ouvir " + modo;
  b.replaceChildren(modo === "toca" ? el("span", { className:"barras" }, el("i"), el("i"), el("i")) : icone("play"));
  b.title = modo ? "Parar" : "Ouvir";
  b.setAttribute("aria-label", (modo ? "Parar a voz " : "Ouvir a voz ") + b.dataset.nome);
}
const rotular = (id, modo) => document.querySelectorAll(".ouvir").forEach(b => pintarOuvir(b, b.dataset.voz === id ? modo : ""));
function parar() { som.pause(); tocando = null; rotular(null, ""); }
async function ouvir(id) {
  if (tocando === id) return parar();
  parar();
  tocando = id;
  rotular(id, "abre");
  const demora = setTimeout(() => { if (tocando === id) avisarTela("Preparando as vozes. Só a primeira demora."); }, 1800);
  try {
    const r = await fetch("/api/amostra?voz=" + encodeURIComponent(id) + "&idioma=" + encodeURIComponent($("destino2").value) + "&qualidade=" + $("qualidade").value);
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).erro || "");
    const b = await r.blob();
    if (tocando !== id) return;
    if (som.src.startsWith("blob:")) URL.revokeObjectURL(som.src);
    som.src = URL.createObjectURL(b);
    som.onended = parar;
    await som.play();
    rotular(id, "toca");
  } catch (e) {
    if (tocando === id) { parar(); avisarTela(e.message || "Não consegui tocar essa voz. Tente de novo.", { tipo:"ruim" }); }
  } finally { clearTimeout(demora); }
}

// ---- tela conforme o estado
let faseNaTela = null, ultimo = null, trocando = false, interrompi = false;
function receber(e) {
  ultimo = e;
  if (trocando) return;
  if (e.fase === faseNaTela) return mostrar(e);
  const primeira = faseNaTela === null;
  faseNaTela = e.fase;
  const trocar = () => {
    trocando = false;
    faseNaTela = ultimo.fase;
    mostrar(ultimo);
    scrollTo(0, 0);
    if (faseNaTela === "inicio") { $("entrada").focus({ preventScroll:true }); recentes(); }
    else if (!primeira) document.querySelector(".tela:not([hidden]) h1")?.focus({ preventScroll:true });  // quem usa leitor de tela ouve onde está
  };
  if (primeira || !document.startViewTransition || parado.matches || document.hidden) return trocar();
  trocando = true;
  document.startViewTransition(trocar).ready.catch(() => {});
}
function mostrar(e) {
  est = e;
  const andando = e.fase === "preparando" || e.fase === "dublando";
  $("t-inicio").hidden = e.fase !== "inicio";
  $("t-video").hidden = !e.video || e.fase === "inicio";
  $("t-elenco").hidden = e.fase !== "elenco";
  $("t-andamento").hidden = !andando;
  $("t-traducao").hidden = e.fase !== "traducao";
  $("t-pronto").hidden = e.fase !== "pronto";
  $("t-erro").hidden = e.fase !== "erro";
  $("detalhes").hidden = !e.log.length || ["inicio", "elenco", "pronto"].includes(e.fase);
  const t = e.log.join("\n");
  if ($("log").textContent !== t) { $("log").textContent = t; $("log").scrollTop = 1e9; }

  if (e.video) {
    $("v-titulo").textContent = e.video.titulo;
    $("v-info").textContent = [e.video.canal, e.video.duracao ? dur(e.video.duracao) : ""].filter(Boolean).join(", ");
    $("v-titulo").hidden = !e.video.titulo;
    const src = e.video.id ? capaDe(e.video.id) : "";
    $("v-img").hidden = !src;
    if (src && $("v-img").src !== src) $("v-img").src = src;
  }
  for (const i of ["bt-interromper", "bt-interromper2"]) { $(i).disabled = e.interrompendo; $(i).lastChild.textContent = e.interrompendo ? "Interrompendo…" : "Interromper"; }
  for (const i of ["bt-cancelar", "bt-cancelar2"]) $(i).hidden = e.fase === "preparando" || e.interrompendo;  // lendo o vídeo ainda não há vozes para onde voltar
  if (!ocupado() && $("interrompe").open) $("interrompe").close();  // terminou enquanto perguntava
  if (interrompi && !ocupado()) {
    interrompi = false;
    if (e.fase === "inicio") { limpar(); avisarTela("Dublagem interrompida. O que estava sendo feito foi apagado."); }
  }
  if (e.fase === "elenco") mostrarElenco(e);
  else if (tocando) parar();
  if (andando) mostrarAndamento(e);
  if (e.fase === "traducao" && e.trad) mostrarTraducao(e.trad);
  if (e.fase === "pronto" && e.resultado) {
    const r = e.resultado;
    $("p-info").textContent = "Levou " + r.tempo + ". Abra quando quiser, também em “Meus vídeos”.";
    $("p-assistir").hidden = !r.player;
    if (r.player) $("p-assistir").href = "/acompanhar.html?d=" + encodeURIComponent(r.player);
    $("p-aviso").textContent = e.aviso || "";  // com vozes automáticas, pula a tela que mostraria isso
    parcial(r);
  }
  if (e.fase === "erro") { $("er-msg").textContent = e.erro; $("er-assinar").hidden = !e.limite; $("er-voltar").hidden = !!e.limite; }
}
function mostrarElenco(e) {
  const chave = (e.video.id || e.video.titulo) + "|" + e.faixa.length + "|" + e.pessoas.length;
  if (chave === chaveElenco) return;
  chaveElenco = chave;
  $("destino2").value = e.idioma;
  $("e-aviso").textContent = e.aviso || "";
  $("e-ordem").hidden = !e.pessoas[0].tom || limitado;
  $("e-trancadas").hidden = !limitado;
  carregarVozes(e.idioma);
}
let chaveTira = "";
function mostrarAndamento(e) {
  const chave = (e.video ? e.video.id : "") + "|" + e.faixa.length;
  if (chave !== chaveTira || !$("faixa").children.length) { chaveTira = chave; tira($("faixa"), e.faixa, (e.video && e.video.duracao) || (e.faixa.at(-1) || [0, 1])[1]); }
  const f = e.etapa >= 3 ? 1 : e.frac || 0, pct = Math.round(f * 100);
  $("faixa").classList.toggle("vazia", !e.faixa.length || (e.frac == null && e.etapa < 3));
  $("faixa").style.setProperty("--p", f);
  $("faixa").style.setProperty("--cor", e.etapa < 2 ? "var(--acao)" : "var(--voz)");  // azul: já traduzida; amarelo: já tem voz
  if (e.frac == null) $("faixa").removeAttribute("aria-valuenow"); else $("faixa").setAttribute("aria-valuenow", pct);
  $("a-titulo").textContent = e.fase === "preparando" ? "Lendo o vídeo" : "Dublando";
  $("a-eta").textContent = e.eta ? "Faltam cerca de " + e.eta + " nesta etapa. Pode usar o PC normalmente." : "Pode usar o PC normalmente.";
  if (!$("passos").children.length) $("passos").append(...ETAPAS.map(t => el("li", {}, el("span", {}, t), el("small"))));
  [...$("passos").children].forEach((li, i) => {
    const c = i < e.etapa ? "feito" : i === e.etapa ? "agora" : "";
    if (li.className !== c) li.className = c;
    if (i === e.etapa) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
    const x = i !== e.etapa ? "" : (/: (.+)$/.exec(e.texto) || [])[1] || (e.frac != null ? pct + "%" : "");
    if (li.lastChild.textContent !== x) li.lastChild.textContent = x;
  });
  $("bt-sino").hidden = !("Notification" in window) || Notification.permission !== "default";
}
let parte = 0;  // a próxima parte que ainda tem falas faltando
function mostrarTraducao(t) {
  const n = t.partes.length;
  parte = Math.max(0, t.partes.findIndex(p => p.faltam));
  const p = t.partes[parte], resto = p.faltam < p.ate - p.de + 1;
  $("tr-resumo").textContent = `São ${t.total} falas` + (n > 1 ? `, em ${n} partes.` : ".") + (t.faltam < t.total ? ` Faltam ${t.faltam}.` : "");
  $("tr-passo").textContent = resto ? `Peça as ${p.faltam} falas que faltaram` + (n > 1 ? ` na parte ${parte + 1}` : "")
    : n > 1 ? `Abra a parte ${parte + 1} de ${n}` : "Abra o chat";
  if (t.aviso) recado(t.aviso, true);
}
function recado(t, ok) { $("recado").textContent = t; $("recado").className = "recado " + (ok ? "ok" : "ruim"); }
async function copiar(site) {
  try {
    const r = await (await fetch("/api/pedido?parte=" + parte)).json();
    if (r.erro) throw new Error(r.erro);
    await navigator.clipboard.writeText(r.texto);
    recado(site ? "Abrindo o chat. Depois, copie a resposta e volte para cá." : "Pedido copiado. Cole na sua IA com Ctrl+V, envie e copie a resposta.", true);
    await mandar("chat", { site, parte });
  } catch (e) { recado("Não consegui copiar: " + e.message, false); }
}
// voltou para esta janela: se copiou a resposta da IA, ela entra sozinha
async function conferirCopia() {
  if (est.fase !== "traducao") return;
  try {
    const r = await mandar("copiado");
    if (r.situacao === "repetida") recado(r.recado, true);
    if (r.situacao === "vazia") recado("Não consegui ler o que você copiou. Copie a resposta de novo e volte para cá.", false);
    if (r.situacao === "outra") recado("O último texto copiado não tem as falas numeradas, como [1]. Copie a resposta do chat, em qualquer um dos botões de copiar, e volte para cá.", false);
  } catch (e) {}
}
addEventListener("focus", conferirCopia);

// ---- ações
const avisar = (m, calmo = false) => { $("aviso").textContent = m; $("aviso").classList.toggle("calmo", calmo); };
const saida = () => ({ tradutor:$("tradutor").value, qualidade:$("qualidade").value });
// tem de ser no clique: o navegador só baixa um idioma novo assim. Sem saber o idioma do vídeo, aposta no inglês
const preparar = (de, para) => { if ($("tradutor").value === "auto" && de.split("-")[0] !== para.split("-")[0]) abrirTradutor(de, para); };
// com vozes automáticas vai até o fim com as mais bem avaliadas; senão, para na escolha das vozes
async function comecar(direto) {
  avisar("");
  guardar();
  preparar("en", $("destino").value);
  tentar(() => mandar("preparar", { entrada:$("entrada").value, destino:$("destino").value, direto, ...saida() }), e => { avisar(e.message); $("entrada").focus(); });
}
$("form").onsubmit = ev => { ev.preventDefault(); comecar($("escolha").value === "auto" || limitado); };
$("destino2").onchange = () => { $("destino").value = $("destino2").value; resumir(); guardar(); carregarVozes($("destino2").value); };
for (const i of PARES) {
  $(i).addEventListener("change", () => igualar(i, i + "0"));
  $(i + "0").addEventListener("change", () => { igualar(i + "0", i); guardar(); resumir(); });
}
for (const i of FIXAS) $(i).addEventListener("change", guardar);
for (const i of FIXAS) $(i).addEventListener("change", resumir);
for (const i of ["qualidade", "qualidade0"]) $(i).addEventListener("change", notaNivel);
$("qualidade").addEventListener("change", () => { const t = tocando; if (t) { parar(); ouvir(t); } if (vozes && est.fase === "elenco") carregarVozes($("destino2").value, true); });
$("bt-dublar").onclick = () => tentar(() => {
  recado("", true);
  $("resposta").value = "";
  if (est.origem) preparar(est.origem, $("destino2").value);
  return mandar("dublar", { idioma:$("destino2").value, elenco, ...saida() });
});
const enviar = () => tentar(async () => {
  await mandar("resposta", { texto:$("resposta").value });
  $("resposta").value = "";
}, e => recado(e.message, false));
$("bt-enviar").onclick = enviar;
$("resposta").addEventListener("paste", () => setTimeout(enviar));  // colou, já usa
for (const [i, s] of [["bt-gpt", "gpt"], ["bt-claude", "claude"], ["bt-so-copiar", ""]]) $(i).onclick = () => copiar(s);
$("bt-completar").onclick = () => { abrirTradutor(est.origem, est.idioma); tentar(() => mandar("completar")); };
for (const i of ["bt-cancelar", "bt-cancelar2"]) $(i).onclick = () => tentar(() => mandar("cancelar"));
const interromper = () => { $("interrompe").close(); interrompi = true; tentar(() => mandar("interromper"), e => { interrompi = false; avisarTela(e.message, { tipo:"ruim" }); }); };
// lendo o vídeo não há nada a perder; depois disso, pergunta antes
const pedirInterromper = () => est.fase === "preparando" ? interromper() : $("interrompe").showModal();
for (const i of ["bt-interromper", "bt-interromper2"]) $(i).onclick = pedirInterromper;
$("i-nao").onclick = () => $("interrompe").close();
$("i-sim").onclick = interromper;
for (const i of ["bt-outro", "p-outro", "er-outro"]) $(i).onclick = () => {
  limpar();
  tentar(() => mandar("novo"));
};
for (const i of ["p-vozes", "er-voltar"]) $(i).onclick = () => tentar(() => mandar("voltar"));
$("p-pasta").onclick = () => tentar(() => mandar("abrir"));
$("bt-sino").onclick = async () => {
  const r = await Notification.requestPermission();
  $("bt-sino").hidden = r !== "default";
  avisarTela(r === "granted" ? "Combinado: o Windows avisa quando terminar." : "Os avisos estão bloqueados neste navegador.", { tipo: r === "granted" ? "bom" : "ruim" });
};

// ---- link: reconhece o vídeo antes de começar
let dublados = [], idPrevia = null;
async function previa() {
  const id = idDoLink($("entrada").value);
  if (id) avisar("");
  if (id === idPrevia) return;
  idPrevia = id;
  $("previa").hidden = !id;
  $("t-inicio").classList.toggle("com-link", !!id);
  if (!id) return;
  const ja = dublados.find(v => v.id === id);
  $("pr-img").src = capaDe(id);
  $("pr-titulo").textContent = ja ? ja.titulo : "Buscando o título…";
  $("pr-info").textContent = ja ? "Você já dublou este vídeo. Dublar de novo substitui a dublagem no mesmo idioma." : "";
  $("pr-ver").hidden = !ja;
  if (ja) return $("pr-ver").href = "/acompanhar.html?d=" + encodeURIComponent(ja.pasta);
  let d = {};
  try { d = await (await fetch("/api/previa?id=" + id)).json(); } catch (e) {}
  if (idPrevia !== id) return;
  $("pr-titulo").textContent = d.titulo || "Vídeo do YouTube";
  $("pr-info").textContent = d.canal || "";
}
$("entrada").addEventListener("input", previa);
const ocupado = () => ["preparando", "dublando", "traducao"].includes(est.fase);
async function usarLink(link) {
  if (ocupado()) return avisarTela("Termine ou interrompa a dublagem atual antes de começar outra.", { tipo:"ruim" });
  if (est.fase !== "inicio") { limpar(); await tentar(() => mandar("novo")); }
  $("entrada").value = idDoLink(link) && !/^https?:/.test(link) ? "https://youtu.be/" + idDoLink(link) : link;
  $("entrada").focus();
  previa();
}
function limpar() { $("entrada").value = ""; chaveElenco = ""; previa(); resumir(); }
// Ctrl+V em qualquer lugar da tela já serve
addEventListener("paste", e => {
  if (escrevendo(e.target) || ocupado()) return;
  const t = e.clipboardData.getData("text").trim();
  if (idDoLink(t)) { e.preventDefault(); usarLink(t); }
});
let limitado = false, assinante = false;
// vídeo longo no plano grátis: só os primeiros minutos; assinando, dá para dublar o resto ali mesmo
function parcial(r) {
  $("p-parcial").hidden = !r.ate;
  if (!r.ate) return;
  $("p-parcial-t").textContent = assinante ? `Esta dublagem vai até ${dur(r.ate)}, do plano grátis.` : `O plano grátis dublou os primeiros ${Math.round(r.ate / 60)} minutos. O resto do vídeo fica com o som original.`;
  $("p-assinar").textContent = assinante ? "Dublar o vídeo inteiro" : "Assinar para dublar o vídeo inteiro";
}
$("p-assinar").onclick = () => assinante ? tentar(() => mandar("voltar")) : abrirConta(true);
async function verPlano() {
  try {
    const p = await (await fetch("/api/plano")).json();
    limitado = p.limitado;
    assinante = assinanteDe(p);
    $("escolha").disabled = limitado;  // com uma voz só, não há o que escolher antes
    pintarPlano();  // o selo da barra: depois de dublar, muda quantos vídeos restam hoje
    if (est.fase === "pronto" && est.resultado) parcial(est.resultado);
  } catch (e) {}
}
addEventListener("conta", async () => {
  await verPlano();
  if (!limitado && est.fase === "erro" && est.limite && est.video) usarLink("https://youtu.be/" + est.video.id);  // assinou: o vídeo volta, pronto para dublar
});
for (const i of ["er-assinar", "e-assinar"]) $(i).onclick = () => abrirConta(true);
async function recentes() {
  verPlano();
  try { dublados = await (await fetch("/api/lista")).json(); } catch (e) { return; }
  $("recentes").hidden = !dublados.length;
  $("primeiros").hidden = dublados.length > 0;
  $("r-grade").replaceChildren(...dublados.slice(0, 4).map(v => {
    const capa = el("div", { className:"capa" });
    capa.style.backgroundImage = `url(${capaDe(v.id)})`;
    return el("article", { className:"item" }, el("a", { href:"/acompanhar.html?d=" + encodeURIComponent(v.pasta), onclick:() => { capa.style.viewTransitionName = "capa"; } }, capa, el("b", {}, v.titulo), el("span", { className:"tempo" }, dur(v.duracao))));
  }));
}

// ---- atalhos desta tela
const em = (...f) => () => f.includes(est.fase), clicar = i => () => $(i).click();
comando("Dublar com a voz escolhida", clicar("bt-dublar"), { tecla:"Ctrl Enter", quando:em("elenco") });
comando("Ouvir a voz escolhida", () => ouvir(daVez().id), { tecla:"O", ic:"play", quando:em("elenco") });
comando("Trocar de vídeo", clicar("bt-outro"), { ic:"troca", quando:em("elenco") });
comando("Abrir no ChatGPT", clicar("bt-gpt"), { tecla:"G", ic:"fora", quando:em("traducao") });
comando("Abrir no Claude", clicar("bt-claude"), { tecla:"C", ic:"fora", quando:em("traducao") });
comando("Completar com a Automática", clicar("bt-completar"), { quando:em("traducao") });
comando("Interromper a dublagem", pedirInterromper, { ic:"x", quando:() => ocupado() && !est.interrompendo });
comando("Voltar às vozes", () => tentar(() => mandar("cancelar")), { ic:"onda", quando:() => ["dublando", "traducao"].includes(est.fase) && !est.interrompendo });
comando("Assistir", () => ir($("p-assistir").href), { tecla:"A", ic:"play", quando:em("pronto") });
comando("Trocar a voz", clicar("p-vozes"), { tecla:"V", ic:"onda", quando:em("pronto") });
comando("Dublar outro vídeo", clicar("p-outro"), { ic:"mais", quando:em("pronto", "erro") });
window.teclasExtras = () => est.fase === "inicio" ? [["Colar o link, em qualquer lugar", "Ctrl", "V"], ["Começar a dublar", "Enter"]] : est.fase === "elenco" ? [["Passar pelas vozes", "↑", "↓"]] : [];

(async () => {
  const [idiomas, qs] = await Promise.all(["/api/idiomas", "/api/qualidades"].map(async u => (await fetch(u)).json()));
  niveis = qs;
  encherNiveis();
  for (const [k, v] of Object.entries(idiomas)) {
    if (!niveis.sem_voz.includes(k)) for (const i of ["destino", "destino2"]) $(i).append(new Option(v, k));
  }
  await verPlano();
  lembrar();
  notaNivel();
  const url = new URLSearchParams(location.search), link = idDoLink("?v=" + url.get("link"));
  let novo = url.has("novo") || !!link, pendente = link;
  if (novo) history.replaceState(null, "", "/");
  acompanhar(e => {
    const zerar = novo && (e.fase === "pronto" || e.fase === "erro");
    novo = false;
    if (zerar) return tentar(() => mandar("novo"));
    receber(e);
    if (pendente) { const l = pendente; pendente = null; setTimeout(() => usarLink("https://youtu.be/" + l)); }
  });
})();
