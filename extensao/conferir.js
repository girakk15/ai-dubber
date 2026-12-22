// A página de conferência do AI Dubber, aberta por ele neste PC: responde que a extensão está aqui. Nada sai deste PC.
fetch("/api/aba", { method:"POST", headers:{ "X-Dublador":"1", "Content-Type":"application/json" }, body:JSON.stringify({ ola:true }) })
  .then(r => { if (r.ok) document.documentElement.dataset.extensao = "ok"; }, () => {});
