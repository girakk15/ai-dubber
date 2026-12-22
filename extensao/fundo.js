// Cuida de uma aba só: a que o Dublador abriu. Nada sai deste PC: o aviso vai para o programa, em 127.0.0.1.
const avisar = (porta, dados) => fetch(`http://127.0.0.1:${porta}/api/aba`, {
  method:"POST", headers:{ "X-Dublador":"1", "Content-Type":"application/json" }, body:JSON.stringify(dados)
}).then(r => r.json()).catch(() => ({}));  // o Dublador foi fechado
const qual = url => { try { const u = new URL(url); return u.searchParams.get("v") || (/^\/(?:shorts|live)\/([\w-]{11})/.exec(u.pathname) || [])[1]; } catch (e) {} };

async function tratar(m, aba) {
  if (m.porta >= 8865 && m.porta < 8900) {  // página nova aberta pelo botão "Assistir"
    // um link qualquer com #dublador= não basta: o programa confirma que acabou de abrir este vídeo
    if (!/^[\w-]{11}$/.test(m.video || "") || !(await avisar(m.porta, { confirmar:m.video })).ok) return { minha:false };
    await chrome.storage.session.set({ aba:aba.id, porta:m.porta });
    const outras = await chrome.tabs.query({ url:"https://www.youtube.com/*" });
    const repetidas = outras.filter(t => t.id !== aba.id && qual(t.url) === m.video).map(t => t.id);
    if (repetidas.length) await chrome.tabs.remove(repetidas).catch(() => {});
    return { minha:true };
  }
  const g = await chrome.storage.session.get(["aba", "porta"]);
  if (g.aba !== aba.id) return { minha:false };
  if (!m.estado) return { minha:true };
  // a resposta do programa pode trazer o ponto para onde o vídeo deve ir (a pessoa clicou no roteiro)
  const r = await avisar(g.porta, { ...m.estado, aba:aba.id, versao:chrome.runtime.getManifest().version });
  return { minha:true, pular:r.pular };
}
chrome.runtime.onMessage.addListener((m, de, responder) => {
  if (!de.tab) return;
  tratar(m, de.tab).then(responder, () => responder({ minha:false }));
  return true;
});
chrome.tabs.onRemoved.addListener(async id => {
  const g = await chrome.storage.session.get(["aba", "porta"]);
  if (g.aba !== id) return;
  await chrome.storage.session.remove("aba");
  avisar(g.porta, { aba:id, t:Date.now(), fechada:true });
});
// avisa o programa que a extensão está pronta (as portas são as do programa)
const ola = () => { for (let p = 8865; p < 8900; p++) avisar(p, { ola:true }); };
chrome.runtime.onInstalled.addListener(ola);
chrome.runtime.onStartup.addListener(ola);
