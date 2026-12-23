// O vídeo toca no site do YouTube. A extensão conta a posição da página aberta pelo botão; nas outras, quem conta é o Windows. A voz segue daqui.
const pasta = new URLSearchParams(location.search).get("d") || "";
const base = "/dublados/" + encodeURIComponent(pasta) + "/";
const PEDACO = 20;
// diferença (s) que não vale a pena corrigir: cada correção é um pulinho na voz. O Windows é menos exato que a extensão
const FOLGA = { aba:0.1, windows:0.2 };
const memoria = "acompanhar:" + pasta;
let mem = { atraso:0, volume:100, titulo:null, dur:null };
try { Object.assign(mem, JSON.parse(localStorage.getItem(memoria))); } catch (e) {}
const lembrar = () => localStorage.setItem(memoria, JSON.stringify(mem));

let original = localStorage.getItem("original") !== "nao";  // ouvir o som do vídeo junto com a voz; o volume dele é o do YouTube
let prova = 0;        // quando o botão abriu uma página que a extensão tem que reconhecer
let aberto = 0;       // quando o vídeo foi aberto pelo botão (0 = ainda não foi)
let mudo = false;     // o navegador está sem som, a pedido desta tela
let tocou = 0;        // última vez em que o vídeo, ou um anúncio dele, estava tocando
let ligado = 0;       // quando a voz foi ligada
let achou = false;    // a página nova já apareceu tocando
let anuncioDesde = 0; // começo do que parece ser um anúncio no lugar do vídeo
let info = null, falas = [], candidato = null;
let lista = [];       // as falas mostradas no roteiro: as dubladas (falas) ou as do idioma do vídeo
let ultimaAba = null; // o que a extensão contou por último da página aberta pelo botão
let inicio = 0;       // de onde o vídeo aberto pelo botão começou (clicar numa fala antes de abrir começa nela)
// Web Audio, e não <audio>: um <audio> viraria "o que está tocando" no Windows no lugar do YouTube
let velAntes = 1;     // última velocidade com o vídeo tocando
let ctx = null, ganho = null, toca = null, fora = 0;
const pedacos = new Map();

acompanhar(e => { $("vozes").hidden = !(e.fase === "pronto" && e.resultado && e.resultado.player === pasta); });
$("vozes").onclick = async () => {
  tentar(async () => { await mandar("voltar"); location.href = "/"; });
};
function estado(t, explica = "", ok = false) {
  if ($("estado").textContent !== t) $("estado").textContent = t;
  $("explica").textContent = explica;
  $("explica").classList.toggle("solta", !explica && !ok && t !== "Carregando");  // tocando, o espaço fica guardado para nada pular
  $("ponto").className = "ponto" + (ok ? " ok" : "");
  clima(ok ? "ouvindo" : { "Tudo pronto":"pronto", "É este vídeo?":"pronto", "Pausado":"pausado", "Voz desligada":"pausado", "Falta um clique":"pausado", "Anúncio":"pausado", "Vídeo fechado":"calmo",
    "Abrindo o vídeo":"lendo", "Esperando o vídeo":"lendo", "Carregando o vídeo":"lendo", "Carregando":"lendo" }[t] || "erro");
}

// ---- áudio em pedaços
const comFundo = () => mudo && !!(info && info.fundo);  // sem o som do navegador, a música e os efeitos do vídeo vêm com a voz
function pegar(n, vel) {
  const f = comFundo() ? 1 : 0, k = n + "|" + vel + "|" + f;
  if (!pedacos.has(k)) {
    const p = (async () => {
      const r = await fetch(`/api/pedaco?d=${encodeURIComponent(pasta)}&n=${n}&vel=${vel}&fundo=${f}`);
      if (!r.ok) throw new Error();
      const pcm = new Int16Array(await r.arrayBuffer());
      if (!pcm.length) return null;  // acabou a dublagem
      const b = ctx.createBuffer(1, pcm.length, +r.headers.get("X-Taxa") || 24000), c = b.getChannelData(0);
      for (let i = 0; i < pcm.length; i++) c[i] = pcm[i] / 32768;
      return b;
    })();
    p.catch(() => pedacos.delete(k));
    pedacos.set(k, p);
    if (pedacos.size > 12) pedacos.delete(pedacos.keys().next().value);
  }
  return pedacos.get(k);
}
function parar() {
  if (!toca) return;
  for (const f of toca.fontes) { try { f.stop(); } catch (e) {} }
  toca = null;
  fora = 0;
}
const posVoz = () => toca.pos + (ctx.currentTime - toca.quando) * toca.vel;
function comecar(pos, vel) {
  parar();
  toca = { pos, vel, quando:ctx.currentTime, fontes:[], prox:Math.floor(pos / PEDACO), buscando:false };
  completar(toca);
}
async function completar(t) {  // mantém sempre o pedaço seguinte já marcado para tocar
  if (t.buscando) return;
  t.buscando = true;
  try {
    while (toca === t && t.prox * PEDACO < posVoz() + PEDACO) {
      const n = t.prox, b = await pegar(n, t.vel);
      if (toca !== t) return;
      t.prox++;
      if (!b) { t.prox = Infinity; break; }
      const hora = t.quando + (n * PEDACO - t.pos) / t.vel, atrasado = Math.max(0, ctx.currentTime - hora);
      if (atrasado >= b.duration) continue;
      const f = ctx.createBufferSource();
      f.buffer = b;
      f.connect(ganho);
      f.start(Math.max(hora, ctx.currentTime), atrasado);
      f.onended = () => t.fontes.splice(t.fontes.indexOf(f), 1);
      t.fontes.push(f);
    }
  } catch (e) {} finally { t.buscando = false; }
}

// ---- qual dos sons do computador é este vídeo
function avaliar(s) {
  const titulo = igual(s.titulo) && [info.titulo, mem.titulo].some(t => t && igual(t) === igual(s.titulo));
  // durante um anúncio o Windows mostra a duração do anúncio: é assim que a voz sabe esperar
  const certa = mem.dur;  // a transcrição não diz a duração: ela é aprendida na primeira vez
  const duracao = certa ? Math.abs(s.dur - certa) < 2.5 : s.dur >= info.duracao - 15;
  // o YouTube troca o título pelo traduzido, às vezes com o vídeo já tocando. Aí vale a duração aprendida, quase
  // sem margem, ou, na primeira vez, o mesmo canal com um vídeo que acaba logo depois da transcrição
  const canal = !!igual(info.canal) && igual(info.canal) === igual(s.canal);
  const outro = certa ? Math.abs(s.dur - certa) < 0.6 : canal && duracao && s.dur <= info.duracao + 90;
  return { s, titulo, serve: titulo ? duracao : outro };
}
const SOLTA = 60000;  // sem o vídeo por este tempo, o som do navegador volta: a pessoa foi fazer outra coisa
function calar(sim) {
  if (sim === mudo) return;
  const antes = comFundo();
  mudo = sim;
  mandar("som", { mudo:sim }).catch(() => { mudo = !sim; });
  if (toca && comFundo() !== antes) comecar(posVoz(), toca.vel);  // a música entra ou sai já no próximo instante
}
function seguir(d) {
  if (!info) return;
  if (!aberto && sozinho()) adotar(d);
  trocarDeVideo(d);
  ler(d);
  if (aberto) calar(!original && !!ctx && performance.now() - tocou < SOLTA);
}
// a pessoa abriu o vídeo por conta própria: a voz entra de onde ele estiver
function adotar(d) {
  if (!(d.aba && d.aba.tocando && d.aba.video === info.id) && !d.sessoes.some(s => s.tocando && ehEste(s, info, mem))) return;
  entrar();
}
function entrar() {
  aberto = tocou = performance.now();
  prova = 0;  // a extensão só cuida da página aberta pelo botão
  achou = true;
  anuncioDesde = 0;
  $("ligar").hidden = false;
  if (!ctx) ligar();
}
// passou para outro vídeo que também tem dublagem: vai para a tela dele
async function trocarDeVideo(d) {
  if (!sozinho() || d.aba || (aberto && (!achou || !ctx))) return;
  if (d.sessoes.some(s => s.tocando && ehEste(s, info, mem))) return;
  const v = await tocandoDublado(d.sessoes, pasta);
  if (v) irPara(v);
}
function ler(d) {
  candidato = null;
  ultimaAba = d.aba;
  $("este").hidden = true;
  if (d.extensao) prova = 0;
  if (!aberto) {
    // título traduzido, na primeira vez: parece ser este, mas quem confirma é a pessoa
    const talvez = d.sessoes.map(avaliar).find(x => x.s.tocando && x.serve);
    if (talvez) { candidato = talvez.s; $("este").hidden = false; return estado("É este vídeo?", `Tocando agora: ${candidato.titulo}. Se for, confirme abaixo e a voz entra.`); }
    return estado("Tudo pronto", sozinho() ? "Abra o vídeo no YouTube e a voz entra sozinha. Ou clique em “Assistir no YouTube” para ele abrir do começo."
      : "Clique em “Assistir no YouTube”: o vídeo abre do começo, já com a voz.");
  }
  // o aviso pode ter esperado para ser lido, com esta janela atrás do navegador
  const espera = d.hora ? Math.max(0, Date.now() - d.hora) / 1000 : 0;
  for (const s of [d.aba, ...d.sessoes]) if (s && s.tocando) s.pos += espera * s.vel;
  if (d.aba) return seguirAba(d.aba);
  const l = d.sessoes.map(avaliar).sort((a, b) => b.s.tocando - a.s.tocando);
  // com o vídeo aberto em mais de um lugar, vale o que está tocando; empatando, o de título igual
  let achado = l.filter(x => x.serve).sort((a, b) => b.s.tocando - a.s.tocando || b.titulo - a.titulo)[0];
  if (achado && !achou) {
    // só vale a página que acabou de abrir, que começa do zero; o mesmo vídeo já aberto em outra aba está mais adiante
    const passou = (performance.now() - aberto) / 1000;
    if (achado.s.tocando && (Math.abs(achado.s.pos - inicio) < passou + 2 || passou > 15)) achou = true;
    else { parar(); legenda(null); return estado("Abrindo o vídeo", "Se ele não começar sozinho, dê play no YouTube."); }
  }
  if (!achado) {
    parar();
    legenda(null);
    const outro = l.find(x => x.s.tocando && x.s.titulo);
    if (d.erro) return estado("Não consigo ver o vídeo", d.erro);
    if (outro) {
      candidato = outro.s;
      const cabe = outro.s.dur >= info.duracao - 15;
      if (!cabe && outro.s.dur < 180 && !anuncioDesde) anuncioDesde = performance.now();
      if (anuncioDesde && performance.now() - anuncioDesde < 180000) tocou = performance.now();
      $("este").hidden = !cabe;
      return estado("Esperando o vídeo", `Tocando agora: ${outro.s.titulo}.` + (cabe ? "" : " Se for um anúncio, a voz volta sozinha depois dele."));
    }
    return estado("Esperando o vídeo", achou && original ? "Se o volume do YouTube está no zero, aumente um pouco: sem som, a voz perde o vídeo de vista. Em anúncios, ela volta sozinha."
      : "Se for um anúncio, a voz entra sozinha depois dele. Se estiver parado, dê play no YouTube.");
  }
  const s = achado.s;
  if (mem.dur !== s.dur || !achado.titulo) {
    mem.dur = s.dur;
    if (!achado.titulo) mem.titulo = s.titulo;
    lembrar();
  }
  anuncioDesde = 0;
  if (!s.tocando || !(s.vel > 0)) return pausado(s.pos, velAntes);
  tocou = performance.now();
  // o vídeo do botão está tocando e só o Windows contou: a extensão foi removida ou desligada. Sem ela, a tela fecha até ela voltar
  if (prova && !d.extensao && performance.now() - prova > 8000) semExtensao();
  tocar(s, FOLGA.windows);
}

function semExtensao() {
  prova = 0;
  localStorage.setItem("extensao", "0");
  mandar("extensao", { vista:false }).then(() => exigirExtensao(true)).catch(() => {});
}
function seguirAba(a) {
  const calar = (t, x) => { parar(); legenda(null); estado(t, x); };
  if (a.fechada) return calar("Vídeo fechado", "Clique em “Assistir no YouTube” para ver de novo.");
  if (a.video !== info.id) return calar("Esperando o vídeo", "A página do YouTube está em outro vídeo.");
  if (a.anuncio) return calar("Anúncio", "A voz entra sozinha quando ele acabar.");
  if (a.pausado) return pausado(a.pos, a.vel);
  if (!a.tocando) { parar(); return estado("Carregando o vídeo", "A voz volta junto com ele."); }
  tocar(a, FOLGA.aba);
}
function pausado(pos, vel) {
  parar();
  legenda(pos);
  if (ctx) pegar(Math.max(0, Math.floor((pos - mem.atraso) / PEDACO)), vel).catch(() => {});  // pronto para o play
  estado("Pausado", "Dê play no YouTube.");
}
function tocar(s, folga) {
  legenda(s.pos);
  if (!ctx) return estado("Voz desligada", "Clique em “Ligar a voz” para voltar a ouvir.");
  if (ctx.state !== "running") {  // o navegador só solta som depois de um clique nesta janela
    ctx.resume();
    parar();
    if (performance.now() - ligado < 1500) return estado("Carregando");
    if ($("estado").textContent !== "Falta um clique") chamar("Falta um clique", "Clique na janela do AI Dubber para a voz entrar.");
    return estado("Falta um clique", "Clique em qualquer lugar desta janela para a voz entrar.");
  }
  velAntes = s.vel;
  const alvo = s.pos - mem.atraso + (ctx.outputLatency || 0) * s.vel;
  if (alvo < 0) { parar(); return estado("Sincronizado", "", true); }
  const dif = toca ? alvo - posVoz() : Infinity;
  // um pulo corrige na hora; uma diferença pequena só depois de se repetir
  fora = Math.abs(dif) > folga ? fora + 1 : 0;
  if (!toca || toca.vel !== s.vel || Math.abs(dif) > 0.5 || fora >= 3) comecar(alvo, s.vel);
  else completar(toca);
  const x = [s.vel !== 1 && "Velocidade " + String(s.vel).replace(".", ",") + "x.", mudo ? (info.fundo ? "O som do navegador está desligado: você ouve a voz com a música e os efeitos do vídeo." : "O navegador está sem som, para você ouvir só a voz.") : "Para mudar o som original, use o volume do YouTube."];
  estado("Sincronizado", x.filter(Boolean).join(" "), true);
}

// ---- legenda
function lerSrt(txt) {
  const t = s => { const m = s.match(/(\d+):(\d+):(\d+)[,.](\d+)/); return m ? m[1] * 3600 + m[2] * 60 + +m[3] + m[4] / 1000 : 0; };
  return txt.replace(/\r/g, "").split(/\n\n+/).map(b => {
    const l = b.trim().split("\n"), i = l.findIndex(x => x.includes("-->"));
    if (i < 0) return null;
    const [a, z] = l[i].split("-->");
    return { ini:t(a), fim:t(z), txt:l.slice(i + 1).join(" ") };
  }).filter(Boolean);
}
// plano grátis em vídeo longo: a voz para nos primeiros minutos, e o resto é dublado por quem assina
function parcial() {
  $("parcial").hidden = !info.ate;
  if (!info.ate) return;
  const ja = conta.assinante;
  $("parcial-t").textContent = `A dublagem vai até ${dur(info.ate)}` + (ja ? ", do plano grátis." : ". O plano grátis dubla os primeiros minutos; depois, o vídeo segue com o som original.");
  $("parcial-ir").textContent = ja ? "Dublar o vídeo inteiro" : "Assinar para dublar o vídeo inteiro";
  $("parcial-ir").href = ja ? "/?link=" + info.id : "#";
  $("parcial-ir").onclick = ja ? null : e => { e.preventDefault(); abrirConta(true); };
}
addEventListener("conta", () => { if (info) parcial(); });
let naVez = null, mexeu = -1e9, passouDoFim = false;
function legenda(t) {  // marca no roteiro a fala da vez e anda na linha do tempo
  const v = t == null ? null : Math.max(0, t - mem.atraso);
  if (v != null && info && info.ate && v >= info.ate && !passouDoFim) {
    passouDoFim = true;
    avisarTela("A parte dublada acabou. O vídeo segue com o som original.", conta.assinante ? { acao:["Dublar o resto", () => ir("/?link=" + info.id)] } : { acao:["Assinar", () => abrirConta(true)] });
  }
  if (v != null) {
    $("faixa").style.setProperty("--p", Math.min(1, v / fimDoVideo()));
    $("t-agora").textContent = dur(Math.floor(v));
  }
  const i = v == null ? -1 : lista.findLastIndex(f => f.ini <= v);
  const li = i >= 0 && v <= lista[i].fim + 1.5 ? $("roteiro").children[i] : null;
  $("roteiro").classList.toggle("andando", !!li);
  if (li === naVez) return;
  if (naVez) { naVez.classList.remove("vez"); naVez.removeAttribute("aria-current"); }
  naVez = li;
  if (!li) return;
  li.classList.add("vez");
  li.setAttribute("aria-current", "true");
  // se a pessoa rolou o texto para ler ou está buscando, espera antes de puxar de volta
  if (performance.now() - mexeu > 6000 && !$("procura").value) $("roteiro").scrollTo({ top:li.offsetTop - $("roteiro").clientHeight * .38, behavior:parado.matches ? "auto" : "smooth" });
}
const fimDoVideo = () => Math.max(info ? info.duracao : 0, falas.length ? falas.at(-1).fim : 0) || 1;
for (const e of ["wheel", "pointerdown", "keydown"]) $("roteiro").addEventListener(e, () => { mexeu = performance.now(); }, { passive:true });

// ---- o roteiro como controle: cada fala e cada palavra levam o vídeo até ela
const curto = nome => (nome || "").replace(/\s*\(.*\)$/, "");  // “Português (Brasil)” vira “Português”
function mostrarRoteiro(nova) {
  lista = nova;
  naVez = null;
  $("roteiro").replaceChildren(...lista.map((f, n) => {
    // cada palavra guarda onde começa no texto: o tempo dela é estimado pela posição dentro da fala
    const palavras = [];
    for (const m of f.txt.matchAll(/(\S+)(\s*)/g)) palavras.push(Object.assign(el("span", {}, m[1]), { o:m.index }), m[2]);
    const ir = el("button", { type:"button", className:"ir", title:"Ir para " + dur(f.ini) }, icone("play"), dur(f.ini));
    return Object.assign(el("li", {}, ir, el("span", { className:"fala" }, el("mark", {}, ...palavras))), { n });
  }));
  procurar(false);
}
function recado(texto) { lista = []; naVez = null; $("roteiro").replaceChildren(el("li", { className:"recado" }, texto)); procurar(false); }
$("roteiro").addEventListener("click", ev => {
  if (!getSelection().isCollapsed) return;  // estava selecionando um trecho para copiar
  const li = ev.target.closest("li"), f = li && lista[li.n];
  if (!f) return;
  const p = ev.target.closest(".fala span");
  pularPara(p ? f.ini + (f.fim - f.ini) * p.o / f.txt.length : f.ini);
});
// t é o tempo do roteiro; o vídeo está mem.atraso adiante. Volta um tiquinho para não cortar o começo da fala
async function pularPara(t) {
  const pos = Math.max(0, t + mem.atraso - 0.15);
  if (!info) return;
  const a = ultimaAba;
  if (!a || a.fechada || a.video !== info.id) return assistir(info.id, pos);  // o vídeo ainda não está aberto pelo botão: abre já ali
  if (!a.versao) return avisarTela("Para pular pelo roteiro, atualize a extensão: na página de extensões do navegador, clique em “Recarregar” no AI Dubber.", { tipo:"ruim" });
  legenda(pos);  // a marca já anda; a voz vem com o próximo aviso da extensão
  tentar(() => mandar("pular", { pos }));
}
// as duas versões do roteiro: a dublada e a do idioma do vídeo, que vem do programa na primeira vez
let textoOriginal = null;
async function trocarRoteiro(qual) {
  for (const b of [$("aba-dub"), $("aba-orig")]) b.setAttribute("aria-selected", String(b.id === "aba-" + qual));
  if (qual === "dub") return mostrarRoteiro(falas);
  if (textoOriginal) return mostrarRoteiro(textoOriginal);
  recado("Buscando o texto original no YouTube…");
  try {
    const r = await fetch("/api/original?d=" + encodeURIComponent(pasta)), j = await r.json();
    if (!r.ok) throw new Error(j.erro || "Não deu para buscar o texto original.");
    textoOriginal = lerSrt(j.srt);
    if (j.idioma) $("aba-orig").textContent = curto(j.idioma);
  } catch (e) {
    if ($("aba-orig").getAttribute("aria-selected") === "true") recado(e.message || "Não deu para buscar o texto original.");
    return;
  }
  if ($("aba-orig").getAttribute("aria-selected") === "true") mostrarRoteiro(textoOriginal);
}
$("aba-dub").onclick = () => trocarRoteiro("dub");
$("aba-orig").onclick = () => trocarRoteiro("orig");
$("copiar").onclick = () => tentar(async () => {
  if (!lista.length) return;
  await navigator.clipboard.writeText(lista.map(f => f.txt).join("\n"));
  avisarTela(`Roteiro ${$("aba-orig").getAttribute("aria-selected") === "true" ? "original" : "dublado"} copiado.`, { tipo:"bom" });
});
// ---- busca: marca no texto, sem mexer nele (CSS Highlight), e anda de resultado em resultado
let achados = [], atual = -1;
const dobrar = s => s.split("").map(c => c.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase()[0] || c).join("");  // sem acento e sem maiúscula, letra por letra
function procurar(irAoPrimeiro = true) {
  const q = dobrar($("procura").value.trim());
  achados = [];
  if (q) for (const li of $("roteiro").children) {
    const mark = li.querySelector("mark");
    if (!mark) continue;
    const nos = [], texto = [];
    const andar = document.createTreeWalker(mark, NodeFilter.SHOW_TEXT);
    for (let no; (no = andar.nextNode());) { nos.push([no, texto.join("").length]); texto.push(no.data); }
    const tudo = dobrar(texto.join(""));
    const ponto = k => { const [no, base] = nos.findLast(([, b]) => b <= k); return [no, k - base]; };
    for (let k = tudo.indexOf(q); k >= 0; k = tudo.indexOf(q, k + q.length)) {
      const r = new Range();
      r.setStart(...ponto(k));
      const [no, fim] = ponto(k + q.length - 1);
      r.setEnd(no, fim + 1);
      achados.push({ li, r });
    }
  }
  CSS.highlights.set("achado", new Highlight(...achados.map(a => a.r)));
  atual = -1;
  if (irAoPrimeiro && achados.length) {
    // o primeiro resultado a partir da fala da vez, para não jogar a pessoa para o começo
    const daVez = naVez ? naVez.n : 0;
    irAchado(Math.max(0, achados.findIndex(a => a.li.n >= daVez)));
  } else contarAchados();
}
function contarAchados() {
  CSS.highlights.set("achado-atual", new Highlight(...(atual >= 0 ? [achados[atual].r] : [])));
  $("achados").textContent = !$("procura").value.trim() ? "" : !achados.length ? "Nada" : atual >= 0 ? `${atual + 1} de ${achados.length}` : String(achados.length);
  $("ant").disabled = $("prox").disabled = !achados.length;
}
function irAchado(k) {
  if (!achados.length) return;
  atual = (k + achados.length) % achados.length;
  contarAchados();
  const li = achados[atual].li;
  mexeu = performance.now();
  $("roteiro").scrollTo({ top:li.offsetTop - $("roteiro").clientHeight * .38, behavior:parado.matches ? "auto" : "smooth" });
}
$("procura").oninput = () => procurar();
$("procura").onkeydown = ev => {
  if (ev.key === "Enter") { ev.preventDefault(); irAchado(atual + (ev.shiftKey ? -1 : 1)); }
  else if (ev.key === "Escape" && $("procura").value) { ev.preventDefault(); ev.stopPropagation(); $("procura").value = ""; procurar(); }
};
$("ant").onclick = () => irAchado(atual - 1);
$("prox").onclick = () => irAchado(atual + 1);
contarAchados();

// ---- controles
async function ligar() {
  ctx = new AudioContext();
  ligado = performance.now();
  ganho = ctx.createGain();
  ganho.gain.value = mem.volume / 100;
  ganho.connect(ctx.destination);
  // o fundo acompanha a altura da voz
  const ouve = ctx.createAnalyser(), onda = new Float32Array(ouve.fftSize = 1024);
  ganho.connect(ouve);
  fundo.volume = () => {
    if (!toca) return 0;
    ouve.getFloatTimeDomainData(onda);
    return Math.min(1, Math.sqrt(onda.reduce((s, v) => s + v * v, 0) / onda.length) / Math.max(.02, ganho.gain.value) * 5);
  };
  $("ligar").textContent = "Desligar a voz";
  await ctx.resume();
}
$("ligar").onclick = () => {
  if (ctx) {
    parar();
    ctx.close();
    ctx = null;
    fundo.volume = null;
    pedacos.clear();
    $("ligar").textContent = "Ligar a voz";
    calar(false);
    return;
  }
  ligar();
};
// um clique só: liga a voz e abre sempre uma página nova, do começo
async function assistir(id, t = 0) {
  if (!ctx) ligar();
  prova = 0;
  inicio = Math.floor(t);
  parar();
  legenda(t || null);
  pegar(Math.max(0, Math.floor((inicio - mem.atraso) / PEDACO)), 1).catch(() => {});  // o começo já fica carregado, para a voz entrar junto
  achou = false;
  aberto = tocou = performance.now();
  anuncioDesde = 0;
  mudo = !original;  // o programa já cala o navegador ao abrir o vídeo
  $("ligar").hidden = false;
  try { await mandar("video", { id, dur:mem.dur, mudo, t:inicio }); prova = performance.now(); } catch (e) { aberto = 0; mudo = false; deuErro(e); }
}
$("este").onclick = () => { if (candidato) { mem.titulo = candidato.titulo; mem.dur = candidato.dur; lembrar(); entrar(); } };
$("volume").value = mem.volume;
$("volume").oninput = () => { mem.volume = +$("volume").value; if (ganho) ganho.gain.value = mem.volume / 100; lembrar(); };
$("original").checked = original;
$("original").onchange = () => { original = $("original").checked; localStorage.setItem("original", original ? "sim" : "nao"); };  // vale na próxima leitura
$("sozinho").checked = sozinho();
$("sozinho").onchange = () => localStorage.setItem("sozinho", $("sozinho").checked ? "sim" : "nao");
addEventListener("pointerdown", () => { if (ctx && ctx.state !== "running") ctx.resume(); });
// para o programa saber qual janela é a da voz, e não calar ela junto com o navegador
const estaJanela = () => { if (document.hasFocus()) mandar("janela").catch(() => {}); };
addEventListener("focus", estaJanela);
estaJanela();
sessionStorage.removeItem("largado");
addEventListener("pagehide", () => { if (aberto) sessionStorage.setItem("largado", pasta); });
function mudaAtraso(d) {
  mem.atraso = Math.round((mem.atraso + d) * 10) / 10;
  $("atraso").textContent = (mem.atraso > 0 ? "+" : "") + mem.atraso.toFixed(1).replace(".", ",") + " s";
  parar();  // recomeça no ponto novo na próxima leitura
  lembrar();
}
$("menos").onclick = () => mudaAtraso(-0.2);
$("mais").onclick = () => mudaAtraso(+0.2);

comando("Assistir no YouTube", () => $("abrir").click(), { tecla:"A", ic:"play", quando:() => !$("abrir").disabled });
comando("Ligar ou desligar a voz", () => $("ligar").click(), { tecla:"L", quando:() => !$("ligar").hidden });
comando("Ligar ou desligar o som original", () => $("original").click(), { tecla:"S", palavras:"mudo youtube volume" });
comando("Adiantar a voz", () => mudaAtraso(-0.2), { tecla:"[", ic:"troca" });
comando("Atrasar a voz", () => mudaAtraso(+0.2), { tecla:"]", ic:"troca" });
comando("Buscar no roteiro", () => { $("procura").focus(); $("procura").select(); }, { tecla:"Ctrl F", ic:"busca", palavras:"procurar palavra legenda texto" });
comando("Copiar o roteiro inteiro", () => $("copiar").click(), { ic:"copiar", palavras:"legenda texto transcricao" });
comando("Ver o roteiro original", () => trocarRoteiro("orig"), { palavras:"legenda idioma ingles transcricao", quando:() => $("aba-orig").getAttribute("aria-selected") !== "true" });
comando("Ver o roteiro dublado", () => trocarRoteiro("dub"), { palavras:"legenda portugues", quando:() => $("aba-dub").getAttribute("aria-selected") !== "true" });
comando("Trocar a voz", () => $("vozes").click(), { tecla:"V", quando:() => !$("vozes").hidden });

(async () => {
  try {
    const r = await fetch(base + "info.json");
    if (!r.ok) throw new Error();
    const i = await r.json();
    falas = lerSrt(await (await fetch(base + "legenda.srt")).text());
    document.title = $("titulo").textContent = i.titulo;
    $("detalhe").textContent = [i.canal, i.idioma, i.vozes && i.vozes.length ? "voz " + i.vozes.join(" e ") : ""].filter(Boolean).join(", ");
    if (i.id) { $("capa").src = capaDe(i.id); $("capa").hidden = false; }
    $("aba-dub").textContent = curto(i.idioma) || "Dublado";
    if (i.origem) $("aba-orig").textContent = curto(i.origem);
    mostrarRoteiro(falas);
    $("abrir").onclick = () => assistir(i.id);
    $("abrir").disabled = false;
    mudaAtraso(0);
    info = i;
    tira($("faixa"), falas.map(f => [f.ini, f.fim, f.txt.length]), fimDoVideo(), true, { ao:pularPara, dica:t => { const f = falas.findLast(f => f.ini <= t); return f && t - f.fim < 4 ? f.txt : ""; } });
    $("t-fim").textContent = dur(fimDoVideo());
    await verConta();
    parcial();
  } catch (e) { return estado("Não achei os arquivos desta dublagem"); }
  estado("Tudo pronto");
  const fonte = ligacao("/api/tocando");
  fonte.onmessage = e => seguir(JSON.parse(e.data));
  fonte.onerror = () => { parar(); legenda(null); estado("Sem contato com o programa", "Abra o AI Dubber de novo."); };
})();
