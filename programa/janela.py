# -*- coding: utf-8 -*-
"""Abre um endereço no navegador padrão da pessoa e traz a janela dele para a frente."""
import ctypes
import os
import threading
import time
from ctypes import wintypes
from pathlib import Path

_LUGARES = {"msedge.exe": r"Microsoft\Edge\Application", "chrome.exe": r"Google\Chrome\Application",
            "brave.exe": r"BraveSoftware\Brave-Browser\Application", "vivaldi.exe": r"Vivaldi\Application",
            "chromium.exe": r"Chromium\Application"}

if os.name == "nt":
    _u, _k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    _u.GetForegroundWindow.restype = wintypes.HWND
    for _f in (_u.SetForegroundWindow, _u.IsIconic, _u.IsWindowVisible, _u.GetWindowTextLengthW):
        _f.argtypes = [wintypes.HWND]
    _u.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    _u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _k.OpenProcess.restype, _k.OpenProcess.argtypes = wintypes.HANDLE, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k.CloseHandle.argtypes = [wintypes.HANDLE]
    _k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    _VER = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _u.IsWindow.argtypes = _u.GetDpiForWindow.argtypes = [wintypes.HWND]
    _u.GetWindowTextW.argtypes = _u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _u.LoadImageW.restype = wintypes.HANDLE
    _u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    _u.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t, wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]


def caminho_do_navegador():
    """Caminho completo do programa que abre links neste PC."""
    b, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
    erro = ctypes.WinDLL("shlwapi").AssocQueryStringW(0, 2, "https", "open", b, ctypes.byref(n))  # 2 = executável
    return "" if erro else b.value


def navegador():
    """Nome do programa que abre links neste PC, como brave.exe."""
    c = caminho_do_navegador()
    nome = os.path.basename(c).lower()
    if nome == "launcher.exe" and "opera" in c.lower():  # o Opera se registra pelo lançador, mas a janela é do opera.exe
        return "opera.exe"
    return nome


def instalados():
    """{programa: caminho} dos navegadores que sabem abrir o Dublador como janela própria."""
    pastas, achados = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")], {}
    for nome, lugar in _LUGARES.items():
        p = next((str(a) for b in pastas if b and (a := Path(b) / lugar / nome).is_file()), None)
        if p:
            achados[nome] = p
    return achados


def da_frente():
    """Processo dono da janela que a pessoa está usando."""
    pid = wintypes.DWORD()
    _u.GetWindowThreadProcessId(_u.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value


def _programa(h):
    pid = wintypes.DWORD()
    _u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    p = _k.OpenProcess(0x1000, False, pid.value)  # só consulta o nome
    if not p:
        return ""
    try:
        b, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return os.path.basename(b.value).lower() if _k.QueryFullProcessImageNameW(p, 0, b, ctypes.byref(n)) else ""
    finally:
        _k.CloseHandle(p)


def _do(exe, menos):
    """Janelas desse programa, da mais da frente para a mais de trás (as recém-usadas vêm primeiro)."""
    achadas = []

    @_VER
    def ver(h, _):
        if h != menos and _u.IsWindowVisible(h) and _u.GetWindowTextLengthW(h) and _programa(h) == exe:
            achadas.append(h)
        return True
    _u.EnumWindows(ver, 0)
    return achadas


def _liberar():
    """O Windows só deixa trocar a janela da frente quem acabou de mexer no teclado: F24 não existe nos teclados e não faz nada."""
    _u.keybd_event(0x87, 0, 0, 0)
    _u.keybd_event(0x87, 0, 2, 0)


def trazer(exe, dublador, limite=5.0):
    """Espera o navegador e põe a janela dele na frente. Desiste se a pessoa foi para outro programa."""
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        time.sleep(0.25)
        atual = _u.GetForegroundWindow()
        if atual and atual != dublador:
            return _programa(atual) == exe
        for h in _do(exe, dublador)[:1]:
            if _u.IsIconic(h):
                _u.ShowWindowAsync(h, 9)  # 9 = restaurar
            _liberar()
            _u.SetForegroundWindow(h)
    return False


def abrir(url):
    if os.name != "nt":
        import webbrowser
        return webbrowser.open(url)
    dublador, exe = _u.GetForegroundWindow(), navegador()
    _liberar()
    os.startfile(url)
    if exe:
        threading.Thread(target=trazer, args=(exe, dublador), daemon=True).start()


def _mensagem(h, msg, tipo, valor=0):
    r = ctypes.c_size_t()
    _u.SendMessageTimeoutW(h, msg, tipo, valor, 2, 500, ctypes.byref(r))  # 2 = desiste se a janela travou
    return r.value


def _barra_clara():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return bool(winreg.QueryValueEx(k, "SystemUsesLightTheme")[0])
    except OSError:
        return False


def _icone_nitido(pasta):
    """O navegador só dá um ícone de 16 pontos à janela, que fica borrado na barra de tarefas. Troca pelo do tamanho exato,
    branco na barra escura e preto na clara, e de novo sempre que o navegador desfaz (ao mudar de tela)."""
    nossas, prontos = set(), {}
    texto = ctypes.create_unicode_buffer(200)

    @_VER
    def ver(h, _):
        if h not in nossas and _u.IsWindowVisible(h):
            _u.GetWindowTextW(h, texto, 200)
            if texto.value == "AI Dubber":  # toda janela do programa começa na tela inicial; depois o título muda
                _u.GetClassNameW(h, texto, 200)
                if texto.value.startswith("Chrome_WidgetWin"):
                    nossas.add(h)
        return True

    while True:
        _u.EnumWindows(ver, 0)
        cor = "preto" if _barra_clara() else "branco"
        for h in list(nossas):
            if not _u.IsWindow(h):
                nossas.discard(h)
                continue
            escala = (_u.GetDpiForWindow(h) or 96) / 96
            for tipo, base in ((0, 16), (1, 24)):  # 0 = título da janela, 1 = barra de tarefas
                lado = round(base * escala)
                qual = (cor, lado)
                if qual not in prontos:
                    prontos[qual] = _u.LoadImageW(None, str(pasta / f"barra-{cor}.ico"), 1, lado, lado, 0x10)  # 1 = ícone, 0x10 = de arquivo
                if prontos[qual] and _mensagem(h, 0x7F, tipo) != prontos[qual]:  # 0x7F = ler, 0x80 = trocar
                    _mensagem(h, 0x80, tipo, prontos[qual])
        time.sleep(0.5)


def cuidar_do_icone(pasta):
    if os.name == "nt":
        threading.Thread(target=_icone_nitido, args=(pasta,), daemon=True).start()
