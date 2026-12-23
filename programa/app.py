# -*- coding: utf-8 -*-
"""Abre o AI Dubber numa janela própria (Edge, Chrome, Brave, Vivaldi ou Chromium em modo aplicativo)."""
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor

import lugares

# pythonw (sem console) não tem stdout/stderr: barras de progresso quebrariam
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def ja_aberto(assinatura, versao):
    """Se o programa já está rodando, devolve a porta dele. Um de antes da atualização só serve se estiver no meio de um vídeo."""
    def serve(porta):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/ola", timeout=0.4) as r:
                d = json.loads(r.read())
                return d.get("app") == assinatura and (d.get("versao") == versao or d.get("ocupado"))
        except Exception:
            return False
    # todas ao mesmo tempo: no Windows, cada porta fechada leva 0,4 s para responder
    portas = range(8865, 8900)  # as mesmas de servidor.iniciar
    with ThreadPoolExecutor(len(portas)) as ex:
        return next((p for p, ok in zip(portas, ex.map(serve, portas)) if ok), None)


def _janelas():
    """Janelas do programa abertas agora. Antes de a página carregar, o título ainda é o endereço dela."""
    import ctypes
    from ctypes import wintypes
    u, achadas = ctypes.windll.user32, set()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def ver(h, _):
        b = ctypes.create_unicode_buffer(200)
        u.GetWindowTextW(h, b, 200)
        if (b.value == "AI Dubber" or b.value.startswith(("127.0.0.1:", "127.0.0.1_"))) and u.IsWindowVisible(h):
            achadas.add(h)
        return True
    u.EnumWindows(ver, 0)
    return achadas


def _maximizar(antes):
    """O navegador ignora --start-maximized se já estava aberto: aí maximiza a janela nova por fora, assim que ela aparece."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    for _ in range(500):
        time.sleep(0.02)
        novas = _janelas() - antes
        if novas:
            break
    else:
        return
    for h in novas:
        if not u.IsZoomed(wintypes.HWND(h)):
            u.ShowWindowAsync(wintypes.HWND(h), 3)  # 3 = maximizar


def abrir_janela(url):
    import janela
    for nome, exe in (janela.instalados() if os.name == "nt" else {}).items():
        extra = []
        if lugares.LOJA or nome == janela.navegador():
            # o vídeo vai abrir neste mesmo navegador, que pode ficar sem som: separada, esta janela continua com a voz
            extra = [f"--user-data-dir={lugares.JANELA}",
                     "--no-first-run", "--no-default-browser-check",
                     "--autoplay-policy=no-user-gesture-required"]  # a voz entra sozinha, sem esperar um clique
        antes = _janelas()
        try:
            # sem --window-size: com ele, o navegador ignora o --start-maximized e a janela abre pequena antes de crescer
            subprocess.Popen([exe, f"--app={url}", "--start-maximized", *extra])
        except OSError:
            continue
        try:
            _maximizar(antes)
        except Exception:
            pass  # sem maximizar, o programa funciona igual
        return
    webbrowser.open(url)


def _aberto():
    """Marca que o instalador procura, para não trocar arquivos com o programa aberto."""
    if os.name == "nt":
        import ctypes
        return ctypes.windll.kernel32.CreateMutexW(None, False, "DublaeAberto")


def main():
    import atualizador
    import conta
    import estatisticas
    import servidor
    import silencio
    marca = _aberto()  # noqa: F841 - guardada enquanto o programa roda
    porta = ja_aberto(servidor.ASSINATURA, servidor.VERSAO)
    if porta:
        try:
            d = json.loads(servidor.SESSAO_ARQ.read_text(encoding="utf-8"))
            chave = d["chave"] if d.get("porta") == porta else ""
        except (OSError, ValueError, KeyError):
            chave = ""
        return abrir_janela(servidor.endereco(porta, chave) if chave else f"http://127.0.0.1:{porta}/")
    porta = servidor.iniciar()
    atualizador.ao_abrir()
    conta.ao_abrir()
    estatisticas.registrar("abriu")
    silencio.devolver_pendente()
    if not porta:
        raise SystemExit("Nenhuma porta livre para abrir o programa.")
    import janela
    janela.cuidar_do_icone(servidor.WEB_DIR / "icones")
    if "--sem-janela" not in sys.argv:
        abrir_janela(servidor.endereco(porta, servidor.CHAVE))
    s = servidor.SESSAO
    s.ultima_tela = time.time() + 40  # tempo para a janela abrir
    # fecha sozinho quando a janela é fechada, mas termina a dublagem que estiver no meio
    while True:
        time.sleep(2)
        espera = 900 if s.estado["fase"] == "traducao" else 20
        if s.telas == 0 and not s.trabalhando() and time.time() - s.ultima_tela > espera:
            return


if __name__ == "__main__":
    main()
