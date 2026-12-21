# -*- coding: utf-8 -*-
"""Monta o AI Dubber para clientes (com o Python 3.14 de 64 bits; internet só na primeira vez).

python montar.py          instalador comum (.exe)
python montar.py --loja   pacote da Microsoft Store (.msix), com os dados de loja/identidade.json. Precisa do Windows SDK

Tudo o que vem de fora tem versão fixa e é conferido pela impressão digital. Só entra o que está listado aqui:
dublagens, canais e backups desta pasta nunca vão junto. O resultado fica em instalador/saida.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

AQUI = Path(__file__).resolve().parent
PROJETO, CACHE, PACOTE, SAIDA = AQUI.parent, AQUI / "_cache", AQUI / "_pacote", AQUI / "saida"
sys.path.insert(0, str(PROJETO))
import lugares   # noqa: E402
import recursos  # noqa: E402

PYTHON = ("https://www.python.org/ftp/python/3.14.7/python-3.14.7-embed-amd64.zip",
          "d297e5ff019966817ad8502465176139f2d3d840fa4ed84b13bed399a6ab1f15")
INNO = ("https://github.com/jrsoftware/issrc/releases/download/is-6_7_3/innosetup-6.7.3.exe",
        "9c73c3bae7ed48d44112a0f48e66742c00090bdb5bef71d9d3c056c66e97b732")
PROGRAMA = ["app.py", "area.py", "atualizador.py", "conta.py", "ed25519.py", "janela.py", "legenda.py", "lugares.py", "midia.py", "midia.ps1", "motor.py", "plano.py", "quem.py",
            "recursos.py", "servidor.py", "silencio.py", "texto.py", "tradutor.py", "transcricao.py", "voz_local.py", "vozes.py",
            "nomes.txt", "LICENSE.md", "PRIVACIDADE.md", "CONDICOES-DE-USO.txt", "LICENCAS-VOZES.txt", "LICENCA-SUPERTONIC.txt", "LICENCA-FONTE-JAKARTA.txt",
            "web", "extensao", "amostras", "ffmpeg"]


def baixar(url, sha):
    arq = CACHE / url.rsplit("/", 1)[-1]
    if not arq.is_file():
        print("Baixando", arq.name)
        urllib.request.urlretrieve(url, arq)
    if hashlib.sha256(arq.read_bytes()).hexdigest() != sha:
        arq.unlink()
        raise SystemExit(f"{arq.name}: impressão digital diferente da esperada.")
    return arq


def python():
    pasta, pacotes = PACOTE / "python", PACOTE / "python" / "Lib" / "site-packages"
    with zipfile.ZipFile(baixar(*PYTHON)) as z:
        z.extractall(pasta)
    # ".." é a pasta do programa: neste Python fechado, só entra o que está nesta lista
    (pasta / "python314._pth").write_text("python314.zip\n.\nLib\\site-packages\n..\n", encoding="ascii")
    rodas = CACHE / "pacotes"
    pip = [sys.executable, "-m", "pip", "--disable-pip-version-check", "-q"]
    lista = ["--require-hashes", "--only-binary", ":all:", "--no-deps", "-r", str(AQUI / "pacotes.txt")]
    if not rodas.is_dir() or (rodas / "lista.txt").read_bytes() != (AQUI / "pacotes.txt").read_bytes():
        shutil.rmtree(rodas, ignore_errors=True)
        subprocess.run([*pip, "download", "-d", str(rodas), *lista], check=True)
        shutil.copy(AQUI / "pacotes.txt", rodas / "lista.txt")
    subprocess.run([*pip, "install", "--no-index", "--find-links", str(rodas), "--no-compile", "--target", str(pacotes), *lista], check=True)
    # num Windows limpo faltam estas DLLs da Microsoft: vão ao lado do python.exe
    with zipfile.ZipFile(next(rodas.glob("msvc_runtime-*.whl"))) as z:
        for n in z.namelist():
            if n.lower().endswith(".dll"):
                (pasta / n.rsplit("/", 1)[-1].lower()).write_bytes(z.read(n))
    for lixo in ("bin", "Scripts"):
        shutil.rmtree(pacotes / lixo, ignore_errors=True)
    if not (pasta / "msvcp140.dll").is_file():
        raise SystemExit("Faltou a msvcp140.dll.")


def licencas():
    destino = PACOTE / "licencas"
    destino.mkdir()
    shutil.copy(PACOTE / "python" / "LICENSE.txt", destino / "python.txt")
    shutil.copy(PACOTE / "ffmpeg" / "LICENSE.txt", destino / "ffmpeg.txt")
    shutil.copy(PROJETO / "web" / "icones" / "LICENCAS.txt", destino / "icones.txt")
    for info in sorted((PACOTE / "python" / "Lib" / "site-packages").glob("*.dist-info")):
        nome = info.name.split("-")[0]
        pacote = info.parent / nome
        textos = [a for a in [*info.rglob("*"), *(pacote.glob("*") if pacote.is_dir() else [])]
                  if a.is_file() and a.name.upper().startswith(("LICEN", "COPYING", "NOTICE", "AUTHORS", "THIRD"))]
        extra = AQUI / "licencas-extras" / f"{nome.removesuffix('_core')}.txt"  # pacotes que não trazem o texto
        if not textos and extra.is_file():
            textos = [extra]
        if not textos:
            raise SystemExit(f"Falta o texto da licença de {nome}: guarde em licencas-extras.")
        for n, a in enumerate(textos):
            shutil.copy(a, destino / f"{nome}{'-' + str(n + 1) if n else ''}.txt")


def inno():
    exe = CACHE / "inno" / "ISCC.exe"
    if not exe.is_file():
        subprocess.run([str(baixar(*INNO)), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER", "/PORTABLE=1", f"/DIR={exe.parent}"], check=True)
    return exe


def pacote_da_loja():
    ident = json.loads((AQUI / "loja" / "identidade.json").read_text(encoding="utf-8"))
    kits = sorted(Path(os.environ["ProgramFiles(x86)"], "Windows Kits", "10", "bin").glob("10.*/x64/makeappx.exe"))
    if not kits:
        raise SystemExit("Instale o Windows SDK (makeappx.exe).")
    sdk, csc = kits[-1].parent, Path(os.environ["WINDIR"], "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")

    def rodar(*cmd):
        r = subprocess.run([str(c) for c in cmd], capture_output=True)
        if r.returncode:
            raise SystemExit(f"{Path(cmd[0]).name} falhou:\n" + (r.stdout + r.stderr).decode("utf-8", "replace")[-3000:])

    rodar(csc, "/nologo", "/target:winexe", "/platform:x64", "/codepage:65001", f"/win32icon:{PROJETO / 'web' / 'icones' / 'dublae.ico'}",
          f"/out:{PACOTE / 'AIDubber.exe'}", AQUI / "loja" / "abrir.cs")
    texto = (AQUI / "loja" / "AppxManifest.xml").read_text(encoding="utf-8")
    for k, v in {**ident, "versao": lugares.VERSAO}.items():
        texto = texto.replace(f"@{k}@", escape(v, {'"': "&quot;"}))
    # os ícones são indexados à parte, para o índice não varrer o pacote inteiro
    indice = AQUI / "_indice"
    shutil.rmtree(indice, ignore_errors=True)
    logos = indice / "logos"
    logos.mkdir(parents=True)
    (indice / "AppxManifest.xml").write_text(texto, encoding="utf-8")
    desenho = PROJETO / "web" / "icones" / "microfone.png"
    tamanhos = {"loja": (50, 50, 50), "loja.scale-200": (100, 100, 100), "medio": (150, 150, 84), "medio.scale-200": (300, 300, 168),
                "largo": (310, 150, 84), "largo.scale-200": (620, 300, 168), "pequeno": (44, 44, 44), "pequeno.scale-200": (88, 88, 88)}
    for n in (16, 24, 32, 48, 256):
        tamanhos[f"pequeno.targetsize-{n}"] = tamanhos[f"pequeno.targetsize-{n}_altform-unplated"] = (n, n, n)
    for nome, (larg, alt, lado) in tamanhos.items():
        rodar(recursos.ffmpeg(), "-v", "error", "-y", "-i", desenho, "-vf",
              f"scale={lado}:{lado}:flags=lanczos,format=rgba,pad={larg}:{alt}:(ow-iw)/2:(oh-ih)/2:color=black@0", logos / f"{nome}.png")
    rodar(sdk / "makepri.exe", "createconfig", "/cf", indice / "config.xml", "/dq", "pt-BR", "/o")
    config = (indice / "config.xml").read_text(encoding="utf-8-sig")
    a, b = config.find("<packaging>"), config.find("</packaging>")
    if a >= 0:  # tudo num pacote só, sem separar por tamanho de ícone
        (indice / "config.xml").write_text(config[:a] + config[b + len("</packaging>"):], encoding="utf-8")
    rodar(sdk / "makepri.exe", "new", "/pr", indice, "/cf", indice / "config.xml", "/mn", indice / "AppxManifest.xml", "/of", PACOTE / "resources.pri", "/o")
    shutil.copytree(logos, PACOTE / "logos")
    shutil.copy(indice / "AppxManifest.xml", PACOTE)
    shutil.rmtree(indice)
    msix = SAIDA / f"AI-Dubber-{lugares.VERSAO}-loja.msix"
    rodar(sdk / "makeappx.exe", "pack", "/o", "/d", PACOTE, "/p", msix)
    mostrar(msix)
    if "PREENCHER" in json.dumps(ident):
        print("\nATENÇÃO: este pacote é só para teste. Preencha loja/identidade.json com os dados do Partner Center e monte de novo.")


def main():
    if sys.version_info[:2] != (3, 14) or sys.maxsize < 2 ** 32:
        raise SystemExit("Use o Python 3.14 de 64 bits, o mesmo que vai no instalador.")
    CACHE.mkdir(exist_ok=True)
    SAIDA.mkdir(exist_ok=True)
    shutil.rmtree(PACOTE, ignore_errors=True)
    PACOTE.mkdir()
    recursos.ffmpeg()
    for n in PROGRAMA:
        de = PROJETO / n
        shutil.copytree(de, PACOTE / n, ignore=shutil.ignore_patterns("__pycache__")) if de.is_dir() else shutil.copy(de, PACOTE / n)
    loja = "--loja" in sys.argv
    (PACOTE / ("loja.txt" if loja else "instalado.txt")).write_text("Este arquivo diz ao programa para guardar as dublagens fora desta pasta.\n", encoding="utf-8")
    python()
    licencas()
    # testa com o próprio Python do pacote antes de fechar o instalador
    subprocess.run([str(PACOTE / "python" / "python.exe"), "-B", "-c", "import servidor, onnxruntime, sherpa_onnx, ctranslate2, sentencepiece, yt_dlp"], check=True)
    if loja:
        return pacote_da_loja()
    subprocess.run([str(inno()), "/Qp", f"/DVersao={lugares.VERSAO}", str(AQUI / "dublae.iss")], check=True)
    exe = SAIDA / f"AI-Dubber-{lugares.VERSAO}-instalador.exe"
    mostrar(exe)
    lancamento(exe)


CHAVE = Path.home() / ".ai-dubber" / "chave-de-versoes.txt"  # nunca dentro do projeto: quem tiver este arquivo publica versões


def lancamento(exe):
    """Pasta com o que vai para o Releases do GitHub: o instalador e o versao.json assinado."""
    import ed25519
    import atualizador
    semente = bytes.fromhex(CHAVE.read_text(encoding="ascii").strip())
    if ed25519.chave_publica(semente) != atualizador.CHAVE:
        raise SystemExit(f"A chave em {CHAVE} não é a que o programa conhece (atualizador.CHAVE).")
    pasta = SAIDA / f"release-{lugares.VERSAO}"
    shutil.rmtree(pasta, ignore_errors=True)
    pasta.mkdir()
    shutil.copy(exe, pasta / exe.name)
    sha = hashlib.sha256(exe.read_bytes()).hexdigest()
    url = f"https://github.com/girakk15/ai-dubber/releases/download/v{lugares.VERSAO}/{exe.name}"
    assinatura = ed25519.assinar(semente, ed25519.mensagem(lugares.VERSAO, url, sha)).hex()
    (pasta / "versao.json").write_text(json.dumps({"versao": lugares.VERSAO, "url": url, "sha256": sha, "assinatura": assinatura}, indent=1), encoding="utf-8")
    print(f"Para o Releases: {pasta}")


def mostrar(exe):
    print(f"\nPronto: {exe} ({exe.stat().st_size / 1e6:.0f} MB)\nsha256: {hashlib.sha256(exe.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
