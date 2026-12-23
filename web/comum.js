const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
const dur = s => {
  s = Math.round(s || 0);
  const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, "0");
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + x;
};
const lisa = t => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const idDoLink = t => (/(?:youtu\.be\/|[?&]v=|\/(?:shorts|embed|live)\/)([\w-]{11})(?![\w-])/.exec(t || "") || [])[1];
const capaDe = id => "https://i.ytimg.com/vi/" + encodeURIComponent(id) + "/mqdefault.jpg";
const parado = matchMedia("(prefers-reduced-motion:reduce)");

// ---- tema: claro, escuro ou o do Windows
function pintar() {
  const t = localStorage.getItem("tema");
  if (t) document.documentElement.dataset.tema = t; else delete document.documentElement.dataset.tema;
  const escuro = t ? t === "escuro" : matchMedia("(prefers-color-scheme:dark)").matches;
  document.querySelector("meta[name=theme-color]").content = escuro ? "#101216" : "#ffffff";
  const b = document.getElementById("bt-tema");
  if (b) { b.replaceChildren(icone(escuro ? "sol" : "tema")); b.title = escuro ? "Usar tema claro" : "Usar tema escuro"; b.setAttribute("aria-label", b.title); }
  return escuro;
}
matchMedia("(prefers-color-scheme:dark)").addEventListener("change", pintar);
pintar();
const teclasLigadas = () => localStorage.getItem("teclas") !== "nao";
document.documentElement.dataset.teclas = teclasLigadas() ? "sim" : "nao";

// ---- ícones
const ICONES = {
  mais:"M12 5v14M5 12h14", pasta:"M3 7a2 2 0 0 1 2-2h4l2.500 2.500H19a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z", busca:"M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4",
  tecla:"M4 6h16a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2zM6 10h.1M10 10h.1M14 10h.1M18 10h.1M8 14h8", play:"M8 5.500v13l10.500-6.500z", pausa:"M9 6v12M15 6v12",
  certo:"M5 12.500l4.500 4.500L19 7.500", x:"M6 6l12 12M18 6L6 18", alerta:"M12 8v5M12 16.500v.1M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z", lixo:"M4 7h16M9 7V4.500h6V7M6 7l1 13h10l1-13M10 11v5M14 11v5",
  onda:"M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4", tema:"M20 14.500A8 8 0 0 1 9.500 4 8 8 0 1 0 20 14.500z", sol:"M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600l1.400 1.400M17 17l1.400 1.400M18.400 5.600L17 7M7 17l-1.400 1.400", fora:"M14 5h5v5M19 5l-8 8M17 14v5H5V7h5", sino:"M6 16V11a6 6 0 0 1 12 0v5l1.500 2h-15zM10 21h4", troca:"M4 8h13l-3-3M20 16H7l3 3",
  copiar:"M9 9h10a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1V10a1 1 0 0 1 1-1zM5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1", cima:"M6 15l6-6 6 6", baixo:"M6 9l6 6 6-6",
  ajustes:"M4 7h9M17 7h3M15 5v4M4 17h3M11 17h9M9 15v4" };
const icone = n => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "i " + n); s.setAttribute("aria-hidden", "true"); s.innerHTML = `<path d="${ICONES[n]}"/>`; return s; };
const tecla = t => el("kbd", { className: t.length === 1 ? "uma" : "", textContent:t });

// ---- barra do alto, igual em todas as telas
function casca(pagina) {
  const link = (href, nome, ic, id) => { const a = el("a", { href }, icone(ic), el("span", {}, nome)); if (id === pagina) a.setAttribute("aria-current", "page"); a.id = "ir-" + id; return a; };
  const nav = el("nav", {}, link("/", "Nova dublagem", "mais", "novo"), link("/biblioteca.html", "Meus vídeos", "pasta", "videos"));
  nav.setAttribute("aria-label", "Principal");
  const obra = el("a", { className:"obra", id:"obra", href:"/", hidden:true }, el("span", { id:"obra-t" }), el("i"));
  // a busca parece um campo e mostra o atalho: quem vê aprende o Ctrl K
  const busca = el("button", { type:"button", className:"buscar", onclick:() => abrirPaleta() }, icone("busca"), el("span", { className:"rotulo" }, "Buscar"), tecla("Ctrl K"));
  busca.setAttribute("aria-label", "Buscar vídeos e comandos");
  // o plano fica aqui, em poucas palavras, e não no meio da tela; a frase inteira aparece ao parar o mouse em cima
  const plano = el("button", { type:"button", id:"bt-plano", className:"selo-plano", hidden:true, onclick:() => abrirConta(true) }, el("span", { id:"plano-t" }), el("b", {}, "Assinar"));
  const ajustes = el("button", { id:"bt-ajustes", type:"button", className:"so", title:"Configurações", onclick:() => abrirAjustes() }, icone("ajustes"));
  ajustes.setAttribute("aria-label", "Configurações");
  const barra = el("header", { className:"barra" }, el("a", { className:"marca", href:"/", title:"Nova dublagem" }, el("i"), "AI Dubber"), nav,
    el("div", { className:"pe" }, obra, busca, plano, el("button", { id:"bt-tema", type:"button", className:"so", onclick:trocarTema }), ajustes, el("button", { id:"bt-conta", type:"button", onclick:() => abrirConta() })));
  document.body.append(barra);
  pintarConta();
  verConta();
  pintarPlano();
  addEventListener("conta", pintarPlano);
  pintar();
  ondular();
  for (const i of document.querySelectorAll("[data-i]")) i.replaceWith(icone(i.dataset.i));
  exigirExtensao();
}

// ---- a animação dos passos, no jeito do navegador da pessoa: um cursor liga o modo do desenvolvedor, clica no botão de carregar,
// cola o caminho na janela da pasta e a extensão aparece. É desenho (CSS), não imagem: segue o tema e o nome de cada botão
function demoExtensao(x, edge, botao) {
  const chave = () => el("i", { className:"chave" });
  const final = x.pasta.split(/[\\/]/).filter(Boolean).slice(-2).join("\\");
  const d = el("div", { className:"demo " + (edge ? "edge" : "cromo") },
    el("div", { className:"jan" },
      el("div", { className:"topo" }, el("i"), el("i"), el("i"), el("span", { className:"endereco" }, x.pagina)),
      el("div", { className:"pag" },
        el("b", { className:"tit" }, "Extensões"),
        el("span", { className:"dev" }, "Modo do desenvolvedor", chave()),
        el("span", { className:"carregar" }, botao),
        el("div", { className:"ext" }, el("i", { className:"logo" }), el("span", {}, el("b", {}, "AI Dubber"), el("small", {}, "Pronta")), chave())),
      el("div", { className:"pasta" },
        el("b", {}, "Selecionar pasta"),
        el("span", { className:"campo" }, el("span", { className:"digita" }, "…\\" + final)),
        el("span", { className:"ok" }, "Selecionar pasta")),
      el("i", { className:"cursor" })));
  d.setAttribute("aria-hidden", "true");
  return d;
}

// ---- a extensão é obrigatória: é ela que conta onde o vídeo está, e sem ela a voz sai do tempo
// A janela não fecha enquanto a extensão não responder ao programa. Ela responde ao ser instalada, quando o navegador abre e na
// página de conferência; quem a tinha antes desta versão já está anotado nesta janela (localStorage)
let travaExtensao = null;
async function exigirExtensao(sumiu = false) {
  let x;
  try { x = await (await fetch("/api/extensao")).json(); } catch (e) { return; }
  if (x.vista === null && localStorage.getItem("extensao") === "1") return mandar("extensao", { vista:true }).catch(() => {});
  if (x.vista || travaExtensao) return;
  const d = travaExtensao = el("dialog", { id:"extensao", className:"suavemente" });
  d.setAttribute("aria-labelledby", "x-titulo");
  d.addEventListener("cancel", ev => ev.preventDefault());  // o Esc não fecha: sem a extensão, não dá para usar
  const copiar = texto => el("button", { type:"button", className:"bt", textContent:"Copiar", onclick:async ev => {
    const b = ev.currentTarget;
    await navigator.clipboard.writeText(texto);
    b.textContent = "Copiado";
    setTimeout(() => { b.textContent = "Copiar"; }, 1500);
  } });
  const erro = el("p", { className:"aviso" });
  erro.setAttribute("role", "alert");
  const fazer = (nome, rotulo) => el("button", { type:"button", className:"bt forte grande", textContent:rotulo, onclick:() => { erro.textContent = ""; mandar(nome).catch(e => { erro.textContent = e.message; }); } });
  let pagina;
  const pintarTrava = () => {
    pagina = x.pagina;
    if (!pagina) return d.replaceChildren(el("h2", { id:"x-titulo" }, "Use o Chrome, o Edge, o Brave, o Opera ou o Vivaldi"),
      el("p", {}, "O AI Dubber abre os vídeos no seu navegador padrão e precisa da extensão dele, que só existe para esses navegadores. Deixe um deles como navegador padrão do Windows e esta janela continua sozinha."),
      erro, el("div", { className:"linha" }, fazer("padrao", "Escolher o navegador padrão")));
    // cada navegador escreve e põe as coisas num lugar: o Edge chama o botão de outro jeito e põe o interruptor embaixo
    const edge = x.nome === "Edge", botao = edge ? "Carregar sem pacote" : "Carregar sem compactação";
    const abrir = el("button", { type:"button", className:"bt", textContent:"Abrir no " + x.nome, onclick:async () => {
      erro.textContent = "";
      try { await mandar("abrir_extensoes"); } catch (e) { erro.textContent = e.message; return; }
      // o caminho já vai junto: na janela de escolher a pasta, é só colar
      navigator.clipboard.writeText(x.pasta).then(() => avisarTela("Página aberta no " + x.nome + ". O caminho da pasta já está copiado para colar no passo 3."), () => {});
    } });
    d.replaceChildren(el("h2", { id:"x-titulo" }, "Adicione a extensão do AI Dubber"),
      el("p", {}, (sumiu ? "A extensão não respondeu quando o vídeo abriu: ela pode ter sido removida ou desligada. " : "")
        + "Ela conta ao programa, só neste computador, quando o vídeo toca, pausa ou pula, para a voz acompanhar certinho. Sem ela, o AI Dubber não funciona. Leva um minuto:"),
      demoExtensao(x, edge, botao),
      el("ol", { className:"passos-ext" },
        el("li", {}, el("span", {}, "Abra a página de extensões do " + x.nome + ". ", el("span", { className:"nota" }, "Ou copie ", el("code", {}, x.pagina), " e cole na barra de endereço.")), abrir, copiar(x.pagina)),
        el("li", {}, el("span", {}, "Ligue o “Modo do desenvolvedor”, " + (edge ? "embaixo, à esquerda." : "no alto, à direita."))),
        el("li", {}, el("span", {}, `Clique em “${botao}”. Na janela que abrir, cole este caminho na barra de endereço e clique em “Selecionar pasta”: `, el("code", {}, x.pasta)), copiar(x.pasta))),
      el("p", { className:"nota" }, "Já tinha adicionado? Clique em “Recarregar” nela e depois em “Conferir”. Esta janela fecha sozinha quando a extensão responder."),
      erro, el("div", { className:"linha" }, fazer("conferir_extensao", "Conferir")));
  };
  pintarTrava();
  document.body.append(d);
  d.showModal();
  d.querySelector(".linha .bt").focus();  // o botão principal, e não o primeiro “Copiar”
  // a pessoa instala ou troca de navegador padrão com esta janela aberta: confere de novo a cada pouco
  while (true) {
    await new Promise(r => setTimeout(r, 1500));
    try { x = await (await fetch("/api/extensao")).json(); } catch (e) { continue; }
    if (x.vista) break;
    if (x.pagina !== pagina) { pintarTrava(); d.querySelector(".linha .bt").focus(); }
  }
  d.close();
  d.remove();
  travaExtensao = null;
  localStorage.setItem("extensao", "1");
  avisarTela("Extensão conectada. Pode usar o AI Dubber.", { tipo:"bom" });
}
addEventListener("DOMContentLoaded", () => { for (const i of document.querySelectorAll("[data-i]")) i.replaceWith(icone(i.dataset.i)); });

// ---- conta: entra com um código mandado por e-mail
let conta = { email:null };
function pintarConta() {
  const b = $("bt-conta"), e = conta.email;
  b.className = e ? "so dentro" : "entrar";
  b.replaceChildren(e ? el("span", { className:"inicial", textContent:e[0].toUpperCase() }) : "Entrar");
  b.title = e ? "Sua conta: " + e : "";
  b.setAttribute("aria-label", e ? "Sua conta" : "Entrar");
}
// ---- plano: o teste grátis, o limite do dia ou nada, para quem assina
let plano = null;
const assinanteDe = p => !p.limitado && !(p.teste || {}).resta_dias;
function frasePlano(p) {
  const t = p.teste || {}, resta = p.por_dia - p.usados;
  if (!p.limitado) return t.comecou ? `Teste grátis: todas as vozes e vídeos de qualquer tamanho, sem limite, ${t.resta_dias === 1 ? "até amanhã" : `por mais ${t.resta_dias} dias`}.`
    : `Nos primeiros ${t.dias} dias, você usa tudo de graça: todas as vozes e vídeos de qualquer tamanho, sem limite.`;
  return (t.acabou_ha != null && t.acabou_ha < 3 ? "O teste grátis acabou. " : "")
    + `Plano grátis: ${resta ? `${resta === 1 ? "resta 1 vídeo" : `restam ${resta} vídeos`} hoje, com a voz Helena e os primeiros ${p.minutos} minutos de cada` : "você já usou os vídeos de hoje"}.`;
}
async function pintarPlano() {
  try { plano = await (await fetch("/api/plano")).json(); } catch (e) { return; }
  const t = plano.teste || {}, resta = plano.por_dia - plano.usados, b = $("bt-plano");
  b.hidden = assinanteDe(plano);
  $("plano-t").textContent = !plano.limitado ? (!t.comecou ? `Teste grátis de ${t.dias} dias` : t.resta_dias === 1 ? "Teste grátis: último dia" : `Teste grátis: ${t.resta_dias} dias`)
    : resta ? `Grátis: ${resta === 1 ? "1 vídeo" : resta + " vídeos"} hoje` : "Vídeos de hoje usados";
  b.title = frasePlano(plano);
  b.setAttribute("aria-label", b.title + " Assinar.");
}
async function verConta() { try { conta = await (await fetch("/api/conta")).json(); pintarConta(); } catch (e) {} }
async function abrirConta(assinar = false) {
  if (document.querySelector("dialog[open]")) return;
  await verConta();
  const d = el("dialog", { id:"conta", className:"suavemente" });
  d.setAttribute("aria-labelledby", "c-titulo");
  d.onclose = () => d.remove();
  const erro = el("p", { className:"aviso" }), titulo = t => el("h2", { id:"c-titulo" }, t);
  // cada passo da janela tem o X no canto: o botão de baixo fica só para seguir em frente
  const x = el("button", { type:"button", className:"bt quieto fecha-janela", onclick:() => d.close() }, icone("x"));
  x.setAttribute("aria-label", "Fechar");
  const marca = () => el("span", { className:"marca-janela" }, el("i"));
  // o foco vai para onde se escreve ou para o botão principal, nunca para o X
  const mostrar = (...filhos) => { d.replaceChildren(x, ...filhos); if (d.open) focar(); };
  const focar = () => (d.querySelector("input:not([type=radio]), .largo") || d.querySelector("button:not(.fecha-janela)"))?.focus();
  erro.setAttribute("role", "alert");
  const mudou = () => { pintarConta(); dispatchEvent(new Event("conta")); };
  const fechar = () => el("button", { type:"button", className:"bt", textContent:"Fechar", onclick:() => d.close() });
  // um campo e um botão; enquanto o servidor responde, o botão não aceita outro clique
  const passo = (nome, texto, rotulo, campo, botao, enviar, outro) => {
    const vai = el("button", { className:"bt forte grande largo", textContent:botao }), f = el("form", { className:"passo" }, marca(), titulo(nome), el("p", {}, texto), el("label", { htmlFor:campo.id }, rotulo), campo, erro, vai, ...(outro ? [outro] : []));
    f.onsubmit = async ev => { ev.preventDefault(); erro.textContent = ""; vai.disabled = true; try { await enviar(); } catch (e) { erro.textContent = e.message; campo.focus(); } vai.disabled = false; };
    erro.textContent = "";
    mostrar(f);
    campo.focus();
  };
  const pedir = (antes = "") => {
    const c = el("input", { id:"c-email", type:"email", autocomplete:"email", required:true, value:antes, placeholder:"voce@email.com" });
    passo(assinar ? "Entre para assinar" : "Entrar no AI Dubber", "Mandamos um código para o seu e-mail. Não precisa de senha.", "Seu e-mail", c, "Mandar código", async () => { await mandar("codigo", { email:c.value }); digitar(c.value.trim()); });
  };
  const digitar = email => {
    const c = el("input", { id:"c-codigo", className:"codigo", type:"text", inputMode:"numeric", autocomplete:"one-time-code", required:true, maxLength:14 });
    passo("Digite o código", `Mandamos para ${email}. Se não chegar em um minuto, olhe no spam.`, "Código", c, "Entrar", async () => { conta = await mandar("entrar", { email, codigo:c.value }); mudou(); avisarTela("Pronto, você entrou."); if (assinar && !conta.assinante) planos(); else d.close(); },
      el("button", { type:"button", className:"link outro", textContent:"Usar outro e-mail", onclick:() => pedir(email) }));
  };
  const bt = (t, f, forte = "") => el("button", { type:"button", className:"bt " + forte, textContent:t, onclick:f });
  const fazer = f => async ev => { const b = ev.currentTarget; erro.textContent = ""; b.disabled = true; try { await f(); } catch (e) { erro.textContent = e.message; } b.disabled = false; };
  const sair = () => bt("Sair da conta", fazer(async () => { await mandar("sair"); conta = { email:null }; mudou(); d.close(); }), "quieto");
  const planos = () => {
    // os dois planos lado a lado, como duas etiquetas de preço; o anual já vem marcado
    const opcao = (id, nome, preco, por, nota, marcado) => el("label", { className:"plano" }, el("input", { type:"radio", name:"plano", value:id, checked:marcado }),
      el("span", { className:"plano-nome" }, nome, ...(marcado ? [el("em", {}, "2 meses de graça")] : [])), el("strong", {}, preco, el("small", {}, por)), el("small", {}, nota));
    const c = el("input", { id:"c-pagador", type:"email", autocomplete:"email", required:true, value:conta.email }), vai = el("button", { className:"bt forte grande largo", textContent:"Ir para o pagamento" });
    const ganho = t => el("li", {}, icone("certo"), t);
    const f = el("form", { className:"assinar" }, titulo(conta.assinante ? "Assinar de novo" : "Assine o AI Dubber"), ...(plano && plano.limitado ? [el("p", {}, frasePlano(plano))] : []),
      el("ul", { className:"ganhos" }, ganho("Vídeos sem limite por dia"), ganho("O vídeo inteiro, de qualquer tamanho"), ganho("Todas as vozes, uma para cada pessoa que fala")),
      el("div", { className:"planos" }, opcao("anual", "Anual", "R$ 20", " por ano", "Sai a R$ 1,67 por mês", true), opcao("mensal", "Mensal", "R$ 2", " por mês", "Cobrado todo mês", false)),
      el("label", { htmlFor:"c-pagador" }, "E-mail da sua conta no Mercado Pago"), c, el("p", { className:"nota" }, "Tem de ser o mesmo de lá, senão o pagamento é recusado."),
      erro, vai,
      el("p", { className:"nota rodape" }, "Pago pelo Mercado Pago. Renova sozinha, e você cancela quando quiser, em Conta. Veja a ", el("a", { href:"https://github.com/girakk15/ai-dubber/blob/main/PRIVACIDADE.md", target:"_blank", textContent:"política de privacidade" }), "."),
      ...(conta.email && (conta.assinante || !assinar) ? [el("button", { type:"button", className:"link outro", textContent:"Voltar para a conta", onclick:resumo })] : []));
    f.onsubmit = async ev => { ev.preventDefault(); erro.textContent = ""; vai.disabled = true; try { await mandar("assinar", { plano:f.elements.plano.value, email:c.value }); esperar(); } catch (e) { erro.textContent = e.message; } vai.disabled = false; };
    erro.textContent = "";
    mostrar(f);
  };
  // a janela fica perguntando enquanto a pessoa paga no navegador
  const esperar = () => {
    const antes = conta.renova;
    mostrar(titulo("Termine no navegador"), el("p", {}, "A página do Mercado Pago foi aberta. Quando o pagamento for confirmado, esta janela muda sozinha."), el("div", { className:"tira vazia espera" }), erro, el("div", { className:"linha" }, bt("Voltar", planos), fechar()));
    const fim = Date.now() + 15 * 60000, meu = d.children[1];
    const ver = async () => {
      if (!d.open || d.children[1] !== meu || Date.now() > fim) return;
      try { conta = await mandar("conferir"); } catch (e) {}
      if (!d.open || d.children[1] !== meu) return;
      if (conta.assinante && conta.renova && !antes) { mudou(); resumo(); return avisarTela("Pagamento confirmado. Obrigado por assinar!"); }
      setTimeout(ver, 6000);
    };
    setTimeout(ver, 6000);
  };
  const cancelar = () => mostrar(titulo("Cancelar a assinatura?"), el("p", {}, "Ela deixa de renovar. O que você já pagou continua valendo até o fim do período."), erro,
    el("div", { className:"linha" }, bt("Manter", resumo), bt("Cancelar assinatura", fazer(async () => { conta = await mandar("desassinar"); mudou(); resumo(); }), "perigo")));
  const resumo = () => {
    erro.textContent = "";
    const dia = conta.ate ? new Date(conta.ate * 1000).toLocaleDateString("pt-BR") : "";
    const situacao = conta.assinante ? `Assinatura ${conta.plano}, ${conta.renova ? "renova em" : "cancelada. Vale até"} ${dia}.` : plano ? frasePlano(plano) : "Plano grátis.";
    mostrar(el("div", { className:"quem" }, el("span", { className:"inicial grande" }, (conta.email || "?")[0].toUpperCase()), el("div", {}, titulo("Sua conta"), el("p", {}, conta.email))),
      el("div", { className:"situacao" }, el("b", {}, conta.assinante ? "Assinante" : plano && !plano.limitado ? "Teste grátis" : "Plano grátis"), el("p", {}, situacao.replace(/^Teste grátis: (.)/, (_, c) => c.toUpperCase()))), erro,
      ...(conta.assinante && conta.renova ? [] : [el("button", { type:"button", className:"bt forte grande largo", textContent:"Assinar", onclick:planos })]),
      el("div", { className:"linha" }, sair(), ...(conta.assinante && conta.renova ? [bt("Cancelar assinatura", cancelar, "quieto")] : [])));
  };
  if (!conta.email) pedir(); else if (assinar && !(conta.assinante && conta.renova)) planos(); else resumo();
  document.body.append(d);
  d.showModal();
  focar();
}

// ---- fundo: duas fitas de seda, feitas de fios, que se torcem devagar como uma voz e mudam de cor (estilo.css) e de forma com o que o programa está fazendo.
// Para sozinho quando a janela não está em uso, para não gastar o dispositivo; só segue, mais devagar, se houver trabalho ou voz tocando
const fundoLigado = () => localStorage.getItem("fundo") !== "nao";
// alto: altura da onda; ritmo: velocidade; abre: distância entre as linhas; trama: dois feixes que se cruzam; fala: gomos de voz; varre: uma crista que passa lendo
const CLIMAS = {
  calmo:     { alto:1,   ritmo:1,   abre:1,   trama:0,  fala:0,  varre:0 },
  lendo:     { alto:.45, ritmo:3,   abre:1.1, trama:0,  fala:0,  varre:1 },
  escolher:  { alto:.8,  ritmo:.8,  abre:2,   trama:0,  fala:0,  varre:0 },
  traduzindo:{ alto:.5,  ritmo:2.5, abre:.5,  trama:1,  fala:0,  varre:0 },
  gravando:  { alto:.35, ritmo:2.5, abre:.3,  trama:0,  fala:.8, varre:0 },
  montando:  { alto:.5,  ritmo:2,   abre:.25, trama:.3, fala:.2, varre:0 },
  pronto:    { alto:1.3, ritmo:1.2, abre:2.4, trama:0,  fala:0,  varre:0 },
  erro:      { alto:.1,  ritmo:.4,  abre:.8,  trama:0,  fala:0,  varre:0 },
  ouvindo:   { alto:.3,  ritmo:2,   abre:.25, trama:0,  fala:1,  varre:0 },
  pausado:   { alto:.25, ritmo:.4,  abre:.4,  trama:0,  fala:0,  varre:0 },
};
const fundo = { clima:"calmo", parte:1, volume:null };  // parte: quanto do trabalho já foi (0 a 1); volume: função que dá a altura da voz que está tocando
function clima(nome, parte = 1) {
  if (fundo.clima === nome && fundo.parte === parte) return;
  Object.assign(fundo, { clima:nome, parte });
  dispatchEvent(new Event("clima"));
}
function ondular() {
  const c = el("canvas", { id:"fundo" }), x = c.getContext("2d"), PASSO = 14;
  // a fita de trás é mais larga, apagada e lenta: dá profundidade
  const FITAS = [{ fios:18, luz:.34, vez:.6, desce:-.07, largo:1.5, giro:2.4 }, { fios:30, luz:.8, vez:1, desce:0, largo:1, giro:0 }];
  c.setAttribute("aria-hidden", "true");
  document.documentElement.dataset.fundo = fundoLigado() ? "sim" : "nao";
  let t = 40, antes = 0, pedido = 0, l = 0, a = 0, ate = 0, som = .6;
  try {  // ao trocar de tela, continua de onde estava
    const g = JSON.parse(sessionStorage.getItem("fundo"));
    if (CLIMAS[g.clima]) { t = g.t; Object.assign(fundo, { clima:g.clima, parte:g.parte }); }
  } catch (e) {}
  const agoraE = { ...CLIMAS[fundo.clima], parte:fundo.parte };
  c.dataset.clima = fundo.clima;
  document.body.prepend(c);
  const cores = getComputedStyle(c);
  function desenhar() {
    const { alto, abre, trama, fala, varre, parte } = agoraE;
    x.clearRect(0, 0, l, a);
    const g = x.createLinearGradient(0, 0, l, 0), feito = parte * .87;
    if (parte > .995) for (const [onde, cor] of [[0, cores.borderTopColor], [.3, cores.color], [.62, cores.borderTopColor], [.85, cores.color], [1, cores.borderTopColor]]) g.addColorStop(onde, cor);
    else {  // a cor da etapa avança da esquerda para a direita, junto com o trabalho
      g.addColorStop(0, cores.borderTopColor);
      g.addColorStop(feito, cores.color);
      g.addColorStop(feito + .13, cores.outlineColor);
    }
    x.strokeStyle = g;
    const crista = ((t * .09) % 1.5 - .25) * l;
    for (const f of FITAS) {
      const q = t * f.vez + f.giro * 9;
      for (let i = 0; i < f.fios; i++) {
        const p = i / (f.fios - 1), lado = i % 2 ? 1 : -1;
        // as bordas somem e um reflexo corre de um fio para o outro, como luz na seda
        x.globalAlpha = f.luz * (.12 + .88 * Math.sin(p * Math.PI) ** 1.5) * (.55 + .45 * Math.sin(p * 7 - q * .22));
        x.beginPath();
        for (let k = 0; k <= l + PASSO; k += PASSO) {
          const u = k / 1100 + f.giro, forca = .55 + .45 * Math.sin(u * 2.1 - q * .11);  // trechos altos e baixos, como na fala
          const torce = .2 + .95 * Math.sin(u * 2.3 + q * .07) * (1 - Math.min(1, fala));  // onde passa por zero, a fita vira do avesso
          let y = .74 + f.desce + .24 * abre * f.largo * torce * (p - .5) + .17 * alto * forca * (Math.sin(u * 4.2 + q * .16 + p * .9) * .7 + Math.sin(u * 7.3 - q * .1 + p * 1.7) * .3);
          if (trama > .001) y += lado * trama * .085 * Math.sin(u * 5.5 - q * .3);
          if (fala > .001) y += (p - .5) * fala * som * f.largo * .8 * (.5 + .5 * Math.sin(u * 13 - q * .8)) * (.55 + .45 * Math.sin(u * 5.1 - q * .37)) * (.7 + .3 * Math.sin(u * 31 - q * 1.3));
          if (varre > .001) y += (p - .65) * varre * .3 * Math.exp(-(((k - crista) / 150) ** 2));
          k ? x.lineTo(k, y * a) : x.moveTo(k, y * a);
        }
        x.stroke();
      }
    }
  }
  const vivo = () => document.hasFocus() || !["calmo", "pronto", "erro", "pausado", "escolher"].includes(fundo.clima) || performance.now() < ate;
  function quadro(agora) {
    if (!vivo()) { pedido = 0; return; }
    pedido = requestAnimationFrame(quadro);
    if (agora - antes < (document.hasFocus() || fundo.volume ? 32 : 64)) return;  // 30 por segundo bastam para algo tão lento
    const s = Math.min(.1, (agora - antes) / 1000), para = { ...CLIMAS[fundo.clima], parte:fundo.parte };
    antes = agora;
    for (const k in para) agoraE[k] += (para[k] - agoraE[k]) * (1 - Math.exp(-s * 1.6));  // uma forma vira a outra em uns 2 segundos
    const alvo = fundo.volume ? fundo.volume() : .6;
    som += (alvo - som) * (1 - Math.exp(-s * (alvo > som ? 7 : 2.5)));  // sobe com a voz e desce devagar, sem piscar
    t += s * agoraE.ritmo;
    desenhar();
  }
  function ajustar() {
    cancelAnimationFrame(pedido);
    pedido = 0;
    if (!fundoLigado()) return;
    const d = Math.min(2, devicePixelRatio || 1);
    l = c.clientWidth;
    a = c.clientHeight;
    c.width = l * d;
    c.height = a * d;
    x.scale(d, d);
    if (parado.matches) Object.assign(agoraE, CLIMAS[fundo.clima], { parte:fundo.parte });
    desenhar();
    if (!parado.matches && !document.hidden && vivo()) pedido = requestAnimationFrame(quadro);
  }
  addEventListener("clima", () => {
    c.dataset.clima = fundo.clima;
    ate = performance.now() + 4000;  // termina a mudança mesmo com a janela atrás de outra
    if (!pedido) ajustar();
  });
  for (const e of ["resize", "focus", "blur", "fundo"]) addEventListener(e, ajustar);
  document.addEventListener("visibilitychange", ajustar);
  parado.addEventListener("change", ajustar);
  matchMedia("(prefers-color-scheme:dark)").addEventListener("change", ajustar);
  addEventListener("pagehide", () => sessionStorage.setItem("fundo", JSON.stringify({ t, clima:fundo.clima, parte:fundo.parte })));
  ajustar();
}
function porFundo(liga) {
  localStorage.setItem("fundo", liga ? "sim" : "nao");
  document.documentElement.dataset.fundo = liga ? "sim" : "nao";
  dispatchEvent(new Event("fundo"));
}

// ---- avisos que somem sozinhos
function avisarTela(texto, { tipo = "", acao = null, tempo = tipo === "ruim" ? 9000 : 5000 } = {}) {
  let c = $("recados");
  if (!c) { c = el("div", { id:"recados", popover:"manual" }); c.setAttribute("aria-live", "polite"); document.body.append(c); }
  if (c.matches(":popover-open")) c.hidePopover();
  c.showPopover();  // sempre por cima, até de janelas de confirmação
  const r = el("div", { className:"recadinho " + tipo }, icone(tipo === "ruim" ? "alerta" : "certo"), el("p", {}, texto));
  let t;
  const some = () => { clearTimeout(t); r.remove(); }, conta = () => { t = setTimeout(some, tempo); };
  if (acao) r.append(el("button", { className:"bt", textContent:acao[0], onclick:() => { some(); acao[1](); } }));
  const x = el("button", { className:"bt quieto fecha", onclick:some }, icone("x"));
  x.setAttribute("aria-label", "Fechar aviso");
  r.append(x);
  r.onmouseenter = () => clearTimeout(t);
  r.onmouseleave = conta;
  while (c.children.length > 2) c.firstChild.remove();
  c.append(r);
  conta();
}
const deuErro = e => avisarTela(e.message || String(e), { tipo:"ruim", acao:e.limite ? ["Assinar", () => abrirConta(true)] : null });
async function tentar(f, onde = deuErro) { try { await f(); } catch (e) { onde(e); } }

async function mandar(nome, dados = {}) {
  let r;
  try {
    r = await fetch("/api/" + nome, { method:"POST", headers:{ "X-Dublador":"1", "Content-Type":"application/json" }, body:JSON.stringify(dados) });
  } catch (e) { throw new Error("O programa foi fechado. Abra o AI Dubber de novo."); }
  let j;
  try { j = await r.json(); } catch (e) { throw new Error("O programa foi atualizado com esta janela aberta. Feche todas as janelas do AI Dubber e abra de novo."); }
  if (!r.ok) throw Object.assign(new Error(j.erro || "Erro " + r.status), { limite:!!j.limite });
  return j;
}

// ---- andamento, visível em qualquer tela. Enquanto houver uma tela ligada aqui, o programa continua aberto
// o navegador só aceita 6 ligações abertas com o programa, e guarda a tela anterior para o “voltar”: sem desligar, elas se esgotam
const ligacoes = [];
const ligacao = u => { const s = new EventSource(u); ligacoes.push(s); return s; };
addEventListener("pagehide", () => ligacoes.forEach(s => s.close()));
addEventListener("pageshow", e => { if (e.persisted) location.reload(); });
let faseGeral = null;
const ETAPAS = ["Ler a transcrição", "Traduzir", "Gravar as vozes", "Montar o áudio"];
function acompanhar(f) {
  const s = ligacao("/api/eventos");
  s.onmessage = e => { const d = JSON.parse(e.data); situar(d); traduzirAqui(d.nav); if (f) f(d); };
  return s;
}
function situar(d) {
  const antes = faseGeral, inicio = location.pathname === "/", a = $("ir-novo");
  faseGeral = d.fase;
  const ativo = ["preparando", "elenco", "dublando", "traducao"].includes(d.fase);
  a.querySelector("span").textContent = ativo ? "Em andamento" : "Nova dublagem";
  a.href = document.querySelector(".barra .marca").href = d.fase === "pronto" || d.fase === "erro" ? "/?novo" : "/";
  $("obra").hidden = !ativo || inicio;
  $("obra-t").textContent = d.fase === "elenco" ? "Falta escolher a voz" : d.fase === "traducao" ? "Esperando a tradução" : ETAPAS[d.etapa] + (d.frac != null ? `: ${Math.round(d.frac * 100)}%` : "");
  $("obra").style.setProperty("--p", d.frac || 0);
  const trabalhou = ["preparando", "dublando"].includes(antes) && d.fase !== antes;
  if (location.pathname !== "/acompanhar.html") {  // ali quem manda no fundo é a voz
    const c = { preparando:"lendo", elenco:"escolher", traducao:"traduzindo", dublando:["lendo", "traduzindo", "gravando", "montando"][d.etapa] }[d.fase];
    const fim = inicio || trabalhou ? d.fase : fundo.clima;  // fora da tela inicial, o fim só aparece para quem o viu chegar
    clima(c || (["pronto", "erro"].includes(fim) && fim === d.fase ? fim : "calmo"), c && d.frac != null ? Math.round(d.frac * 100) / 100 : 1);
  }
  if (!trabalhou) return;
  const nome = d.video ? d.video.titulo : "Seu vídeo";
  if (d.fase === "pronto") {
    const ver = () => { location.href = "/acompanhar.html?d=" + encodeURIComponent(d.resultado.player); };
    chamar("Dublagem pronta", nome);
    if (!inicio) avisarTela("Dublagem pronta.", { tipo:"bom", acao:["Assistir", ver], tempo:12000 });
  }
  if (d.fase === "traducao") chamar("Falta a tradução", nome);
  if (d.fase === "erro") chamar("A dublagem parou", nome);
}
function chamar(titulo, corpo) {  // aviso do Windows, só se a pessoa pediu e está em outra janela
  if (document.hasFocus() || !("Notification" in window) || Notification.permission !== "granted") return;
  const n = new Notification(titulo, { body:corpo, icon:"/icones/favicon.png?v=5", tag:"dublador" });
  n.onclick = () => { window.focus(); n.close(); };
}

// ---- reconhecer sozinho, pelo que o Windows conta, um vídeo já dublado que a pessoa abriu por conta própria
const igual = t => (t || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
const sozinho = () => localStorage.getItem("sozinho") !== "nao";
const lembrado = p => { try { return JSON.parse(localStorage.getItem("acompanhar:" + p)) || {}; } catch (e) { return {}; } };
// só quando não há dúvida: mesmo título e duração que cabe ou, com o título traduzido, mesmo canal e a duração exata já aprendida
function ehEste(s, v, m) {
  const titulo = !!igual(s.titulo) && [v.titulo, m.titulo].some(t => igual(t) === igual(s.titulo));
  if (titulo) return m.dur ? Math.abs(s.dur - m.dur) < 2.5 : s.dur >= v.duracao - 15;
  return !!m.dur && Math.abs(s.dur - m.dur) < 0.6 && !!igual(v.canal) && igual(v.canal) === igual(s.canal);
}
let jaDublados = [], conhecidos = new Set(), visto = { pasta:null, desde:0 };
// pasta da dublagem que está tocando há 2 segundos (menos a desta tela), ou null
async function tocandoDublado(sessoes, menos) {
  const l = sessoes.filter(s => s.tocando && s.titulo);
  if (l.some(s => !conhecidos.has(s.titulo + s.dur))) {  // título novo: a lista pode ter mudado
    for (const s of l) conhecidos.add(s.titulo + s.dur);
    try { jaDublados = await (await fetch("/api/lista")).json(); } catch (e) {}
  }
  const v = jaDublados.find(v => v.pasta !== menos && l.some(s => ehEste(s, v, lembrado(v.pasta)))), p = v ? v.pasta : null;
  if (p !== visto.pasta) visto = { pasta:p, desde:performance.now() };
  return p && performance.now() - visto.desde > 2000 ? v : null;
}
let indo = false;  // pedir a mesma tela de novo a cada leitura recomeçaria o carregamento
function irPara(v) {
  if (indo) return;
  indo = true;
  location.href = "/acompanhar.html?d=" + encodeURIComponent(v.pasta);
}
if (["/", "/biblioteca.html"].includes(location.pathname)) addEventListener("DOMContentLoaded", () => {
  let avisado = null;
  ligacao("/api/tocando").onmessage = async e => {
    if (indo || !sozinho()) return;
    const v = await tocandoDublado(JSON.parse(e.data).sessoes);
    if (!visto.pasta) { avisado = null; sessionStorage.removeItem("largado"); }
    if (!v || avisado === v.pasta) return;
    // troca de tela só se a pessoa está no navegador, sem nada pela metade aqui, e não acabou de sair da tela deste vídeo
    const livre = ["inicio", "pronto", "erro"].includes(faseGeral) && !document.querySelector("dialog[open]") && !document.body.classList.contains("escolhendo") && !($("entrada") && $("entrada").value);
    const largado = sessionStorage.getItem("largado") === v.pasta;
    if (livre && !largado && !document.hasFocus()) return irPara(v);
    if (!document.hasFocus() && !largado) return;  // está com algo pela metade: tenta de novo na próxima leitura
    avisado = v.pasta;
    if (!largado) avisarTela(`Você está vendo “${v.titulo}”, que já tem dublagem.`, { tipo:"bom", acao:["Ouvir dublado", () => irPara(v)], tempo:12000 });
  };
});

// ---- tradutor do navegador: grátis, sem conta, roda neste PC. O motor pede (tradutor.py) e qualquer tela aberta do programa atende
const TELA = Math.random().toString(36).slice(2), tradutores = new Map(), esperar = ms => new Promise(r => setTimeout(r, ms));
let navAtual = null;
// baixar um idioma pela primeira vez exige um clique: por isso “Dublar” já chama isto na hora
function abrirTradutor(de, para) {
  const chave = de + ">" + para;
  if (!tradutores.has(chave)) {
    const t = { preparo:0 };
    t.pronto = "Translator" in self ? Translator.create({ sourceLanguage:de, targetLanguage:para, monitor:m => m.addEventListener("downloadprogress", e => { t.preparo = e.loaded; }) })
      : Promise.reject(new Error("este navegador não tem tradutor"));
    t.pronto.catch(() => tradutores.delete(chave));
    tradutores.set(chave, t);
  }
  return tradutores.get(chave);
}
const pedirClique = () => new Promise(r => avisarTela("O navegador precisa do seu clique para baixar o tradutor deste idioma, só na primeira vez.", { acao:["Preparar", r], tempo:600000 }));
addEventListener("pagehide", () => {  // trocou de tela no meio: a próxima continua de onde esta parou
  if (navAtual) fetch("/api/falas", { method:"POST", keepalive:true, headers:{ "X-Dublador":"1" }, body:JSON.stringify({ id:navAtual, tela:TELA, solta:true }) }).catch(() => {});
});
async function traduzirAqui(nav) {
  if (!nav || navAtual === nav.id) { if (!nav) navAtual = null; return; }
  navAtual = nav.id;
  const { id, de, para } = nav, minha = () => navAtual === id, falar = d => mandar("falas", { id, tela:TELA, ...d });
  let situacao = {}, pulso = 0;
  try {
    let r = await falar({});
    while (r.espera && minha()) { await esperar(2000); r = await falar({}); }  // outra janela já está traduzindo
    if (r.fim || !minha()) return;
    pulso = setInterval(() => falar(situacao).catch(() => {}), 2000);
    if (!tradutores.has(de + ">" + para) && "Translator" in self && !navigator.userActivation.isActive) {
      const ha = await Translator.availability({ sourceLanguage:de, targetLanguage:para });
      if (ha === "unavailable") throw new Error("o navegador não traduz este par de idiomas");
      if (ha !== "available") {
        if (nav.reserva) throw new Error("o navegador pediu um clique para baixar o idioma");
        situacao = { clique:true };
        await pedirClique();
        situacao = {};
      }
    }
    const t = abrirTradutor(de, para), olho = setInterval(() => { situacao = { preparo:t.preparo }; }, 500);
    let tr;
    try { tr = await t.pronto; } finally { clearInterval(olho); clearInterval(pulso); }
    while (!r.fim && !r.espera && minha()) {
      const prontas = {};
      await Promise.all(r.falas.map(async ([n, x]) => { prontas[n] = await tr.translate(x); }));
      r = await falar({ prontas });
    }
  } catch (e) {
    if (minha()) falar({ erro:e.message || String(e) }).catch(() => {});
  } finally { clearInterval(pulso); }
}

// ---- linha do tempo das falas
// A faixa do vídeo desenhada como a onda de uma voz: colunas iguais, de ponta a ponta, e a altura de cada uma diz quanto se
// fala naquele pedaço. falas: [início, fim, peso?]; sem peso, vale o tempo de fala. O que já passou fica na cor da voz (--p).
// Com "ao", a faixa vira controle: mostra o tempo sob o mouse (e o que "dica" disser dele) e leva o vídeo ao ponto clicado
function tira(caixa, falas, total, agulha, { ao = null, dica = null } = {}) {
  caixa.classList.toggle("vazia", !falas.length);
  const desenhar = () => {
    const n = Math.max(24, Math.floor((caixa.clientWidth || 600) / 5)), passo = total / n, peso = new Float64Array(n);  // 3 px de coluna e 2 de folga
    for (const [a, b, w] of falas) {
      const dens = (w ?? b - a) / Math.max(0.05, b - a);
      for (let i = Math.max(0, Math.floor(a / passo)); i < Math.min(n, Math.ceil(b / passo)); i++)
        peso[i] += Math.max(0, Math.min(b, (i + 1) * passo) - Math.max(a, i * passo)) * dens;
    }
    const cheios = [...peso].filter(Boolean).sort((x, y) => x - y), topo = cheios[Math.floor(cheios.length * .9)] || 1;  // uns poucos picos não achatam o resto
    const colunas = () => [...peso].map(p => { const s = el("s"); if (p) s.style.height = Math.round(Math.min(1, .2 + .8 * p / topo) * 100) + "%"; else s.className = "zero"; return s; });
    caixa.replaceChildren(el("div", { className:"onda" }, ...colunas()), el("div", { className:"onda feita" }, ...colunas()),
      ...(ao ? [el("div", { className:"sombra" }), el("div", { className:"dica" })] : []), ...(agulha ? [el("div", { className:"agulha" })] : []));
  };
  desenhar();
  if (!caixa.vigia) {  // a janela mudou de largura: refaz as colunas para continuarem do mesmo tamanho
    let largura = caixa.clientWidth;
    caixa.vigia = new ResizeObserver(() => { if (caixa.clientWidth !== largura) { largura = caixa.clientWidth; caixa.refazer(); } });
    caixa.vigia.observe(caixa);
  }
  caixa.refazer = desenhar;
  if (!ao) return;
  caixa.classList.add("controle");
  caixa.tabIndex = 0;
  caixa.setAttribute("role", "slider");
  caixa.setAttribute("aria-label", "Ponto do vídeo");
  const borda = 8;  // a onda começa e acaba a 8 px das pontas (--e8), como a agulha
  const fracao = ev => { const r = caixa.getBoundingClientRect(); return Math.min(1, Math.max(0, (ev.clientX - r.left - borda) / (r.width - 2 * borda))); };
  caixa.onpointermove = ev => {
    const f = fracao(ev), d = caixa.querySelector(".dica"), t = f * total, extra = dica ? dica(t) : "";
    caixa.style.setProperty("--h", f);
    d.replaceChildren(el("b", {}, dur(t)), ...(extra ? [el("span", {}, extra)] : []));
    const meia = d.offsetWidth / 2, x = Math.min(caixa.clientWidth - meia, Math.max(meia, borda + f * (caixa.clientWidth - 2 * borda)));  // o balão não passa das pontas
    d.style.left = x + "px";
  };
  caixa.onclick = ev => ao(fracao(ev) * total);
  caixa.onkeydown = ev => {  // setas: 5 segundos para cada lado
    const passo = { ArrowLeft:-5, ArrowRight:5 }[ev.key];
    if (!passo) return;
    ev.preventDefault();
    ao(Math.min(total, Math.max(0, (+getComputedStyle(caixa).getPropertyValue("--p") || 0) * total + passo)));
  };
}

// ---- comandos: um lugar só define nome, tecla e ação; a paleta, a ajuda e o teclado leem daqui
const comandos = [];
const comando = (nome, fazer, { tecla = "", ic = "onda", grupo = "Nesta tela", quando = () => true, palavras = "" } = {}) => comandos.push({ nome, fazer, tecla, ic, grupo, quando, palavras });
let peloTeclado = false;  // quem usa o teclado repete muito: para essa pessoa, trocar de tela é imediato
addEventListener("pagereveal", e => {
  const seco = sessionStorage.getItem("seco"), v = e.viewTransition;
  sessionStorage.removeItem("seco");
  if (!v) return;
  for (const p of [v.ready, v.finished]) p.catch(() => {});  // pular a animação não é erro
  if (seco) v.skipTransition();
});
const ir = u => { if (peloTeclado) sessionStorage.setItem("seco", "1"); location.href = u; };
const temas = { "":"o do Windows", claro:"claro", escuro:"escuro" };
function porTema(t) { t ? localStorage.setItem("tema", t) : localStorage.removeItem("tema"); pintar(); dispatchEvent(new Event("fundo")); }
function trocarTema() {  // o botão e a tecla T: do claro para o escuro e de volta
  const trocar = () => porTema(pintar() ? "claro" : "escuro");
  if (peloTeclado || parado.matches || !document.startViewTransition) return trocar();
  document.startViewTransition(trocar).ready.catch(() => {});
}
addEventListener("DOMContentLoaded", () => {
  comando("Nova dublagem", () => ir($("ir-novo").href), { tecla:"N", ic:"mais", grupo:"Ir para", palavras:"inicio criar link andamento" });
  comando("Meus vídeos", () => ir("/biblioteca.html"), { tecla:"M", ic:"pasta", grupo:"Ir para", palavras:"biblioteca lista" });
  comando("Trocar entre claro e escuro", () => trocarTema(), { tecla:"T", ic:"tema", grupo:"Programa", palavras:"tema aparencia modo noturno dark" });
  for (const [t, n] of Object.entries(temas)) comando("Usar tema " + (t || "do Windows"), () => porTema(t), { ic:"tema", grupo:"Programa", palavras:"aparencia cor modo noturno " + n, quando:() => (localStorage.getItem("tema") || "") !== t });
  for (const liga of [true, false]) comando((liga ? "Ligar" : "Desligar") + " o fundo animado", () => porFundo(liga), { ic:"onda", grupo:"Programa", palavras:"animacao ondas", quando:() => fundoLigado() !== liga });
  comando("Abrir a pasta das dublagens", () => tentar(() => mandar("abrir")), { ic:"fora", grupo:"Programa", palavras:"arquivos explorer" });
  comando("Abrir as configurações", () => abrirAjustes(), { ic:"ajustes", grupo:"Programa", palavras:"opcoes preferencias estatisticas privacidade" });
  comando("Ver os atalhos", () => abrirAjuda(), { tecla:"?", ic:"tecla", grupo:"Programa", palavras:"teclado ajuda" });
});
// ---- versão nova: avisa uma vez por janela, e só atualiza se a pessoa quiser
addEventListener("load", () => setTimeout(async () => {
  if (sessionStorage.getItem("viuNova")) return;
  let nova;
  try { ({ nova } = await (await fetch("/api/atualizacao")).json()); } catch (e) { return; }
  if (!nova) return;
  sessionStorage.setItem("viuNova", nova);
  avisarTela(`Saiu a versão ${nova} do AI Dubber.`, { tempo:20000, acao:["Atualizar", () => tentar(async () => {
    avisarTela("Baixando a versão nova. O AI Dubber fecha e abre de novo sozinho.", { tempo:600000 });
    await mandar("atualizar");
  })] });
}, 4000));
const rodarComando = c => { peloTeclado = true; c.fazer(); peloTeclado = false; };
const escrevendo = e => e.isContentEditable || e.matches("textarea, select, input:not([type=radio], [type=checkbox], [type=range])");
addEventListener("keydown", e => {
  if (e.ctrlKey && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "k") {
    e.preventDefault();
    return $("paleta")?.open ? $("paleta").close() : abrirPaleta();
  }
  if (e.repeat || e.altKey || e.metaKey || document.querySelector("dialog[open]")) return;
  const t = e.ctrlKey ? "Ctrl " + e.key : e.key;
  if (!e.ctrlKey && (escrevendo(e.target) || !teclasLigadas())) return;
  const c = comandos.find(c => c.tecla && c.tecla.toLowerCase() === t.toLowerCase() && c.quando());
  if (!c) return;
  e.preventDefault();
  rodarComando(c);
});

let videosPaleta = null;
function abrirPaleta() {
  let d = $("paleta");
  if (!d) {
    const campo = el("input", { type:"text", placeholder:"Busque um vídeo, um comando ou cole um link", autocomplete:"off", spellcheck:false });
    for (const [k, v] of Object.entries({ role:"combobox", "aria-expanded":"true", "aria-controls":"p-lista", "aria-label":"Buscar e comandar" })) campo.setAttribute(k, v);
    const lista = el("div", { id:"p-lista" });
    lista.setAttribute("role", "listbox");
    d = el("dialog", { id:"paleta" }, el("div", {}, icone("busca"), campo), lista);
    d.setAttribute("aria-label", "Buscar e comandar");
    document.body.append(d);
    let itens = [], n = 0;
    const marcar = k => {
      n = (k + itens.length) % itens.length || 0;
      itens.forEach((x, i) => x.no.setAttribute("aria-selected", i === n));
      if (itens[n]) { campo.setAttribute("aria-activedescendant", itens[n].no.id); itens[n].no.scrollIntoView({ block:"nearest" }); }
    };
    const usar = x => { d.close(); rodarComando(x); };
    d.desenhar = () => {
      const q = campo.value.trim(), id = idDoLink(q), ps = lisa(q).split(/\s+/).filter(Boolean), bate = t => ps.every(p => lisa(t).includes(p));
      const achados = id ? [{ nome:"Dublar este vídeo", ic:"onda", grupo:"Link", tecla:"", fazer:() => window.usarLink ? usarLink(q) : ir("/?link=" + id) }]
        : comandos.filter(c => c.quando() && bate(c.nome + " " + c.palavras));
      const vs = id ? [] : (videosPaleta || []).filter(v => bate(v.titulo)).slice(0, q ? 8 : 4).map(v => ({ nome:v.titulo, ic:"play", grupo:"Vídeos dublados", tecla:"", fazer:() => ir("/acompanhar.html?d=" + encodeURIComponent(v.pasta)) }));
      const tudo = [...achados, ...vs], grupos = [...new Set(tudo.map(x => x.grupo))].sort((a, b) => (b === "Nesta tela") - (a === "Nesta tela"));
      itens = [];
      lista.replaceChildren();
      for (const g of grupos) {
        lista.append(el("h3", { textContent:g }));
        for (const c of tudo.filter(x => x.grupo === g)) {
          const no = el("div", { id:"p-" + itens.length, onclick:() => usar(c) }, icone(c.ic), el("span", {}, c.nome));
          no.setAttribute("role", "option");
          const i = itens.length;
          no.onmousemove = () => { if (n !== i) marcar(i); };
          itens.push({ no, c });
          lista.append(no);
        }
      }
      if (!itens.length) lista.append(el("p", { className:"suave", textContent:"Nada com esse nome. Para dublar, cole um link do YouTube." }));
      marcar(0);
    };
    campo.oninput = d.desenhar;
    campo.onkeydown = e => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); marcar(n + (e.key === "ArrowDown" ? 1 : -1)); }
      if (e.key === "Enter") { e.preventDefault(); if (itens[n]) usar(itens[n].c); }
    };
    d.onclick = e => { if (e.target === d) d.close(); };
  }
  const campo = d.querySelector("input");
  campo.value = "";
  d.desenhar();
  d.showModal();
  campo.focus();
  fetch("/api/lista").then(r => r.json()).then(l => { videosPaleta = l; if (d.open) d.desenhar(); }).catch(() => {});
}
// ---- configurações: o que antes ficava espalhado, num lugar só
async function abrirAjustes() {
  if (document.querySelector("dialog[open]")) return;
  let est = null;
  try { est = await (await fetch("/api/estatisticas")).json(); } catch (e) {}
  const d = el("dialog", { id:"ajustes", className:"suavemente" });
  d.setAttribute("aria-labelledby", "aj-titulo");
  d.onclose = () => d.remove();
  const caixa = (rotulo, nota, ligado, mudar) => {
    const c = el("input", { type:"checkbox", checked:ligado });
    c.onchange = () => mudar(c.checked, c);
    return el("label", { className:"opcao" }, c, el("span", {}, el("b", {}, rotulo), ...(nota ? [el("small", {}, ...[].concat(nota))] : [])));
  };
  const tema = el("select", { id:"aj-tema" }, ...Object.entries(temas).map(([t, n]) => el("option", { value:t, textContent:n[0].toUpperCase() + n.slice(1), selected:(localStorage.getItem("tema") || "") === t })));
  tema.onchange = () => porTema(tema.value);
  const politica = el("a", { href:"https://github.com/girakk15/ai-dubber/blob/main/PRIVACIDADE.md", target:"_blank", textContent:"política de privacidade" });
  d.append(el("h2", { id:"aj-titulo" }, "Configurações"),
    el("label", { htmlFor:"aj-tema", className:"rotulo" }, "Tema"), tema,
    caixa("Fundo animado", "As ondas atrás da tela.", fundoLigado(), liga => porFundo(liga)),
    caixa("Atalhos de uma tecla só", "Como N para nova dublagem e T para o tema. O Ctrl K funciona sempre.", teclasLigadas(), liga => {
      localStorage.setItem("teclas", liga ? "sim" : "nao"); document.documentElement.dataset.teclas = liga ? "sim" : "nao"; }),
    ...(est ? [caixa("Ajudar a melhorar o AI Dubber",
      ["Manda quando o programa abre e quando uma dublagem termina ou dá erro, com a versão e o plano. Nunca o seu e-mail, os vídeos ou os textos. Veja a ", politica, "."],
      est.ligado, async (liga, c) => {
        try { await mandar("estatisticas", { ligado:liga }); } catch (e) { c.checked = !liga; avisarTela(e.message, { tipo:"ruim" }); }
      })] : []),
    ...(est && est.vozes ? [vozesLembradas(est.vozes)] : []),
    el("div", { className:"linha" }, el("button", { className:"bt", textContent:"Fechar", onclick:() => d.close() })));
  d.onclick = e => { if (e.target === d) d.close(); };
  document.body.append(d);
  d.showModal();
}
// as vozes que o programa reconhece de um vídeo para outro: ficam só neste computador, e dá para apagar
function vozesLembradas(n) {
  const nota = el("small", {}, `O programa reconhece ${n === 1 ? "1 voz" : n + " vozes"} de vídeos anteriores e dá a elas a mesma voz de dublagem. Isso fica só neste computador.`);
  const bt = el("button", { className:"bt quieto", textContent:"Esquecer as vozes" });
  bt.onclick = async () => {
    try { await mandar("esquecer_vozes"); nota.textContent = "Pronto: nenhuma voz é lembrada agora."; bt.remove(); }
    catch (e) { avisarTela(e.message, { tipo:"ruim" }); }
  };
  return el("div", { className:"opcao" }, el("span", {}, el("b", {}, "Vozes reconhecidas"), nota), bt);
}
function abrirAjuda() {
  $("ajuda")?.remove();
  const dl = el("dl"), por = (n, ...t) => dl.append(el("dt", {}, n), el("dd", {}, ...t.map(x => { const k = tecla(x); k.className = ""; return k; })));
  por("Buscar vídeos e comandos", "Ctrl", "K");
  for (const c of comandos) if (c.tecla && c.quando()) por(c.nome, ...c.tecla.split(" "));
  for (const [n, ...t] of window.teclasExtras ? teclasExtras() : []) por(n, ...t);
  const liga = el("input", { type:"checkbox", checked:teclasLigadas() });
  liga.onchange = () => { localStorage.setItem("teclas", liga.checked ? "sim" : "nao"); document.documentElement.dataset.teclas = liga.checked ? "sim" : "nao"; };
  const d = el("dialog", { id:"ajuda", className:"suavemente" }, el("h2", {}, "Atalhos desta tela"), dl, el("label", {}, liga, "Usar atalhos de uma tecla só"),
    el("div", { className:"linha" }, el("button", { className:"bt", textContent:"Fechar", onclick:() => d.close() })));
  d.onclick = e => { if (e.target === d) d.close(); };
  document.body.append(d);
  d.showModal();
}
