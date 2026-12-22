// Tema e fundo animado, iguais aos do programa (web/comum.js).
// O fundo são duas fitas de seda feitas de fios, que mudam de cor e de forma com o que a página está fazendo.
const parado = matchMedia("(prefers-reduced-motion:reduce)"), sistemaEscuro = matchMedia("(prefers-color-scheme:dark)");
let tema = null;
try { tema = localStorage.getItem("tema"); } catch (e) {}

// ---- tema: claro, escuro ou o do sistema
const ICONES = { tema:"M20 14.500A8 8 0 0 1 9.500 4 8 8 0 1 0 20 14.500z", sol:"M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600l1.400 1.400M17 17l1.400 1.400M18.400 5.600L17 7M7 17l-1.400 1.400" };
function pintar() {
  if (tema) document.documentElement.dataset.tema = tema; else delete document.documentElement.dataset.tema;
  const escuro = tema ? tema === "escuro" : sistemaEscuro.matches;
  document.querySelector("meta[name=theme-color]").content = escuro ? "#101216" : "#ffffff";
  const b = document.getElementById("bt-tema");
  if (b) {
    b.innerHTML = `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONES[escuro ? "sol" : "tema"]}"/></svg>`;
    b.title = escuro ? "Usar tema claro" : "Usar tema escuro";
    b.setAttribute("aria-label", b.title);
  }
  return escuro;
}
function trocarTema() {
  tema = pintar() ? "claro" : "escuro";
  if (tema === (sistemaEscuro.matches ? "escuro" : "claro")) tema = null;  // voltou a ser o do sistema
  try { tema ? localStorage.setItem("tema", tema) : localStorage.removeItem("tema"); } catch (e) {}
  pintar();
  dispatchEvent(new Event("tema"));
}
sistemaEscuro.addEventListener("change", pintar);
pintar();

// ---- fundo
// alto: altura da onda; ritmo: velocidade; abre: distância entre as linhas; trama: dois feixes que se cruzam; fala: gomos de voz; varre: uma crista que passa lendo
const CLIMAS = {
  calmo:     { alto:1,   ritmo:1,   abre:1,   trama:0,  fala:0,  varre:0 },
  lendo:     { alto:.45, ritmo:3,   abre:1.1, trama:0,  fala:0,  varre:1 },
  traduzindo:{ alto:.5,  ritmo:2.5, abre:.5,  trama:1,  fala:0,  varre:0 },
  gravando:  { alto:.35, ritmo:2.5, abre:.3,  trama:0,  fala:.8, varre:0 },
  montando:  { alto:.5,  ritmo:2,   abre:.25, trama:.3, fala:.2, varre:0 },
  pronto:    { alto:1.3, ritmo:1.2, abre:2.4, trama:0,  fala:0,  varre:0 },
  erro:      { alto:.1,  ritmo:.4,  abre:.8,  trama:0,  fala:0,  varre:0 },
  ouvindo:   { alto:.3,  ritmo:2,   abre:.25, trama:0,  fala:1,  varre:0 },
};
const fundo = { clima:"calmo", parte:1 };  // parte: quanto do trabalho já foi (0 a 1)
self.clima = (nome, parte = 1) => {
  if (!CLIMAS[nome] || (fundo.clima === nome && fundo.parte === parte)) return;
  Object.assign(fundo, { clima:nome, parte });
  dispatchEvent(new Event("clima"));
};

function ondular() {
  const c = document.createElement("canvas"), x = c.getContext("2d"), PASSO = 14;
  if (!x) return;
  // a fita de trás é mais larga, apagada e lenta: dá profundidade
  const FITAS = [{ fios:18, luz:.34, vez:.6, desce:-.07, largo:1.5, giro:2.4 }, { fios:30, luz:.8, vez:1, desce:0, largo:1, giro:0 }];
  c.id = "fundo";
  c.setAttribute("aria-hidden", "true");
  c.dataset.clima = fundo.clima;
  document.body.prepend(c);
  let t = 40, antes = 0, pedido = 0, l = 0, a = 0, ate = 0;
  const agoraE = { ...CLIMAS[fundo.clima], parte:fundo.parte }, cores = getComputedStyle(c);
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
        x.globalAlpha = f.luz * (.12 + .88 * Math.sin(p * Math.PI) ** 1.5) * (.55 + .45 * Math.sin(p * 7 - q * .22));
        x.beginPath();
        for (let k = 0; k <= l + PASSO; k += PASSO) {
          const u = k / 1100 + f.giro, forca = .55 + .45 * Math.sin(u * 2.1 - q * .11);
          const torce = .2 + .95 * Math.sin(u * 2.3 + q * .07) * (1 - Math.min(1, fala));
          let y = .74 + f.desce + .24 * abre * f.largo * torce * (p - .5) + .17 * alto * forca * (Math.sin(u * 4.2 + q * .16 + p * .9) * .7 + Math.sin(u * 7.3 - q * .1 + p * 1.7) * .3);
          if (trama > .001) y += lado * trama * .085 * Math.sin(u * 5.5 - q * .3);
          if (fala > .001) y += (p - .5) * fala * .6 * f.largo * .8 * (.5 + .5 * Math.sin(u * 13 - q * .8)) * (.55 + .45 * Math.sin(u * 5.1 - q * .37)) * (.7 + .3 * Math.sin(u * 31 - q * 1.3));
          if (varre > .001) y += (p - .65) * varre * .3 * Math.exp(-(((k - crista) / 150) ** 2));
          k ? x.lineTo(k, y * a) : x.moveTo(k, y * a);
        }
        x.stroke();
      }
    }
  }
  // parado quando a aba não está em uso e nada está acontecendo, para não gastar o dispositivo
  const vivo = () => document.hasFocus() || !["calmo", "pronto", "erro"].includes(fundo.clima) || performance.now() < ate;
  function quadro(agora) {
    if (!vivo()) { pedido = 0; return; }
    pedido = requestAnimationFrame(quadro);
    if (agora - antes < (document.hasFocus() ? 32 : 64)) return;  // 30 por segundo bastam para algo tão lento
    const s = Math.min(.1, (agora - antes) / 1000), para = { ...CLIMAS[fundo.clima], parte:fundo.parte };
    antes = agora;
    for (const k in para) agoraE[k] += (para[k] - agoraE[k]) * (1 - Math.exp(-s * 1.6));  // uma forma vira a outra em uns 2 segundos
    t += s * agoraE.ritmo;
    desenhar();
  }
  function ajustar() {
    cancelAnimationFrame(pedido);
    pedido = 0;
    const d = Math.min(2, devicePixelRatio || 1);
    l = c.clientWidth; a = c.clientHeight;
    c.width = l * d; c.height = a * d;
    x.setTransform(d, 0, 0, d, 0, 0);
    if (parado.matches) Object.assign(agoraE, CLIMAS[fundo.clima], { parte:fundo.parte });
    desenhar();
    if (!parado.matches && !document.hidden && vivo()) pedido = requestAnimationFrame(quadro);
  }
  addEventListener("clima", () => {
    c.dataset.clima = fundo.clima;
    ate = performance.now() + 4000;  // termina a mudança mesmo com a aba atrás de outra janela
    requestAnimationFrame(() => { if (!pedido) ajustar(); });
  });
  for (const e of ["resize", "focus", "blur", "tema"]) addEventListener(e, () => requestAnimationFrame(ajustar));  // espera as cores do tema novo
  document.addEventListener("visibilitychange", ajustar);
  parado.addEventListener("change", ajustar);
  sistemaEscuro.addEventListener("change", () => requestAnimationFrame(ajustar));
  ajustar();
}

addEventListener("DOMContentLoaded", () => {
  pintar();
  document.getElementById("bt-tema")?.addEventListener("click", trocarTema);
  ondular();
});
