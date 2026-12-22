"""Desenha as imagens do instalador com a cara do programa: fundo escuro, fitas de seda, a logo e o amarelo da voz.

Roda uma vez, quando o visual mudar: as imagens ficam guardadas nesta pasta e o dublae.iss usa direto.
Precisa do Microsoft Edge (já vem no Windows). Uso: python instalador/visual/desenhar.py
"""
import base64
import subprocess
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PROJETO = AQUI.parent.parent
EDGE = next(p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.is_file())

# tamanhos que o Inno Setup 6.7 usa em cada escala de tela (100% a 250%): ele escolhe o mais próximo
LATERAL = [(202, 386), (269, 515), (336, 643), (403, 772), (430, 824), (534, 1022)]
CANTO = [58, 77, 97, 116, 124, 143, 159]

PAGINA = """<!DOCTYPE html><meta charset="utf-8"><style>
@font-face { font-family:Jakarta; src:url(data:font/woff2;base64,@FONTE@) format("woff2"); font-weight:400 800; }
html, body { margin:0; width:@L@px; height:@A@px; overflow:hidden; background:@FUNDO@; }
#q { position:absolute; left:0; top:0; width:202px; height:386px; transform:scale(@ESCALA@); transform-origin:0 0; font-family:Jakarta, "Segoe UI", sans-serif; color:#f1f5f9; }
canvas { position:absolute; inset:0; width:202px; height:386px; }
.logo { position:absolute; left:24px; top:34px; width:44px; height:44px; border-radius:11px; background:#1e222a; box-shadow:inset 0 0 0 1px #2f3540, 0 6px 18px rgba(0,0,0,.45); display:grid; place-items:center; }
.logo svg { width:26px; height:26px; }
h1 { position:absolute; left:24px; top:98px; margin:0; font-size:25px; font-weight:800; letter-spacing:-.035em; line-height:1; }
p { position:absolute; left:24px; right:20px; top:134px; margin:0; font-size:13px; font-weight:500; line-height:1.45; color:#a3adbd; letter-spacing:-.005em; }
mark { background:linear-gradient(transparent 12%, #ffd84d 12%, #ffd84d 92%, transparent 92%); color:#0f172a; padding:0 3px; margin:0 -1px; border-radius:2px; font-weight:700; -webkit-box-decoration-break:clone; }
small { position:absolute; left:24px; bottom:20px; font-size:10px; font-weight:500; color:#66728a; letter-spacing:.01em; }
</style>
<div id="q">
  <canvas width="@CL@" height="@CA@"></canvas>
  <div class="logo"><svg viewBox="0 0 24 24" fill="#fff"><rect x="8" y="1" width="8" height="14" rx="2"/><path d="M5 10v3a5 5 0 0 0 5 5h4a5 5 0 0 0 5-5v-3" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round"/><path d="M11 18h2v4h-2z"/><rect x="7" y="21" width="10" height="2" rx="1"/></svg></div>
  <h1>AI Dubber</h1>
  <p>Ouça vídeos do YouTube <mark>em&nbsp;português</mark>, com vozes naturais.</p>
  <small>Funciona no seu PC</small>
</div>
<script>
// as mesmas fitas de seda do fundo do programa (web/comum.js), paradas num instante bonito e deitadas na lateral
const c = document.querySelector("canvas"), x = c.getContext("2d"), l = 202, a = 386, e = c.width / l;
x.scale(e, e);
const g = x.createLinearGradient(0, a * .45, 0, a);
for (const [onde, cor] of [[0, "#4f6488"], [.35, "#8d9cb5"], [.7, "#4f6488"], [1, "#8d9cb5"]]) g.addColorStop(onde, cor);
x.strokeStyle = g; x.lineWidth = 1;
const t = 47, FITAS = [{ fios:18, luz:.34, vez:.6, desce:-.07, largo:1.5, giro:2.4 }, { fios:30, luz:.8, vez:1, desce:0, largo:1, giro:0 }];
for (const f of FITAS) {
  const q = t * f.vez + f.giro * 9;
  for (let i = 0; i < f.fios; i++) {
    const p = i / (f.fios - 1);
    x.globalAlpha = 1.25 * f.luz * (.12 + .88 * Math.sin(p * Math.PI) ** 1.5) * (.55 + .45 * Math.sin(p * 7 - q * .22));
    x.beginPath();
    for (let k = 0; k <= l + 4; k += 2) {
      const u = k / 300 + f.giro, forca = .55 + .45 * Math.sin(u * 2.1 - q * .11);
      const torce = .2 + .95 * Math.sin(u * 2.3 + q * .07);
      const y = .74 + f.desce + .2 * f.largo * torce * (p - .5) + .1 * forca * (Math.sin(u * 4.2 + q * .16 + p * .9) * .7 + Math.sin(u * 7.3 - q * .1 + p * 1.7) * .3);
      k ? x.lineTo(k, y * a) : x.moveTo(k, y * a);
    }
    x.stroke();
  }
}
// some de leve no alto e embaixo, como no programa
x.globalAlpha = 1; x.globalCompositeOperation = "destination-out";
const m = x.createLinearGradient(0, 0, 0, a);
for (const [onde, al] of [[0, 1], [.5, 1], [.66, 0], [.9, 0], [1, .8]]) m.addColorStop(onde, `rgba(0,0,0,${al})`);
x.fillStyle = m; x.fillRect(0, 0, l, a);
</script>"""


def fotografar(html, largura, altura, destino):
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = Path(pasta) / "desenho.html"
        arquivo.write_text(html, encoding="utf-8")
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        f"--user-data-dir={Path(pasta) / 'perfil'}", "--default-background-color=00000000",
                        f"--window-size={largura},{altura}", "--virtual-time-budget=3000",
                        f"--screenshot={destino}", arquivo.as_uri()], check=True, capture_output=True)
    if not destino.is_file():
        raise SystemExit(f"O Edge não gerou {destino.name}")


def main():
    fonte = base64.b64encode((PROJETO / "web" / "jakarta.woff2").read_bytes()).decode()
    for largura, altura in LATERAL:
        escala = largura / 202
        html = (PAGINA.replace("@FONTE@", fonte).replace("@L@", str(largura)).replace("@A@", str(altura)).replace("@FUNDO@", "#101216")
                .replace("@ESCALA@", f"{escala:.4f}").replace("@CL@", str(round(202 * escala * 2))).replace("@CA@", str(round(386 * escala * 2))))
        fotografar(html, largura, altura, AQUI / f"lateral-{largura}.png")
    # a logo do canto é o próprio ícone do programa (quadrado escuro, microfone branco): fica bem no claro e no escuro.
    # O Edge não abre janela tão pequena, então só reduz o desenho grande
    ffmpeg = PROJETO / "ffmpeg" / "ffmpeg.exe"
    for lado in CANTO:
        subprocess.run([str(ffmpeg), "-v", "error", "-y", "-i", str(PROJETO / "web" / "icones" / "microfone.png"), "-vf",
                        f"scale={lado}:{lado}:flags=lanczos,format=rgba", str(AQUI / f"canto-{lado}.png")], check=True)
    print("Pronto:", ", ".join(sorted(p.name for p in AQUI.glob("*.png"))))


if __name__ == "__main__":
    main()
