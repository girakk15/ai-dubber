// Lê o player da aba aberta pelo AI Dubber e, quando a pessoa clica no roteiro do programa, leva o vídeo àquele ponto.
// Não baixa nem altera o vídeo, e não mexe em nenhuma outra aba.
(async () => {
  const pedir = m => chrome.runtime.sendMessage(m).catch(() => ({ minha:false }));
  const marca = /^#dublador=(\d+)$/.exec(location.hash);
  const video = () => new URLSearchParams(location.search).get("v") || "";
  const r = await pedir(marca ? { porta:+marca[1], video:video() } : {});
  if (!r || !r.minha) return;

  let minha = true, olhando = null;
  const anuncio = () => !!document.querySelector("#movie_player.ad-showing, #movie_player.ad-interrupting");
  async function contar() {
    const v = document.querySelector("video.html5-main-video");
    if (!v || !minha || !chrome.runtime?.id) return;
    const estado = { t:Date.now(), video:video(), pos:v.currentTime, dur:v.duration || 0, vel:v.playbackRate, anuncio:anuncio(),
                     pausado:v.paused || v.ended, tocando:!v.paused && !v.ended && !v.seeking && v.readyState > 2 };
    const r = await pedir({ estado });
    if (r && r.minha === false) minha = false;  // outra aba assumiu
    else if (r && typeof r.pular === "number" && isFinite(r.pular) && !anuncio()) v.currentTime = Math.min(r.pular, v.duration || r.pular);
  }
  // "timeupdate" vem do próprio vídeo umas 4 vezes por segundo, mesmo com a aba escondida
  for (const n of ["play", "playing", "pause", "waiting", "seeking", "seeked", "ratechange", "ended", "loadedmetadata", "timeupdate"])
    document.addEventListener(n, e => {
      if (!e.target.matches?.("video.html5-main-video")) return;
      const p = document.querySelector("#movie_player");
      if (p && p !== olhando) {  // começo e fim de anúncio
        olhando = p;
        let antes = anuncio();
        new MutationObserver(() => { if (anuncio() !== antes) { antes = !antes; contar(); } }).observe(p, { attributes:true, attributeFilter:["class"] });
      }
      contar();
    }, true);
  // fechou ou recarregou a página (recarregando, os avisos seguintes desfazem este)
  addEventListener("pagehide", () => { if (minha && chrome.runtime?.id) pedir({ estado:{ t:Date.now(), video:video(), fechada:true } }); });
  contar();
  setInterval(contar, 1000);  // com o vídeo pausado não há eventos: assim o programa ainda consegue pedir um pulo
})();
