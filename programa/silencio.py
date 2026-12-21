# -*- coding: utf-8 -*-
"""Silencia o navegador pelo volume do Windows, sem mexer nele: para o YouTube o vídeo não está mudo, e assim o Windows
continua informando se ele toca, pausa ou pula. Serve para qualquer navegador, sem instalar nada."""
import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import time
from ctypes import POINTER, byref, c_int, c_void_p, wintypes
from pathlib import Path

from lugares import LOJA, SOM

_ole = ctypes.OleDLL("ole32") if os.name == "nt" else None


class _GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ubyte * 16)]


def _guid(t):
    g = _GUID()
    _ole.CLSIDFromString(ctypes.c_wchar_p(t), byref(g))
    return g


def _chamar(p, n, *args, tipos=()):
    """Método n da interface COM p."""
    f = ctypes.cast(ctypes.cast(p, POINTER(c_void_p))[0], POINTER(c_void_p))[n]
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *tipos)(f)(p, *args)


def _soltar(p):
    if p:
        f = ctypes.cast(ctypes.cast(p, POINTER(c_void_p))[0], POINTER(c_void_p))[2]
        ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(f)(p)


def _pegar(p, n, *args, tipos=()):
    """Método cujo último parâmetro devolve outra interface."""
    s = c_void_p()
    _chamar(p, n, *args, byref(s), tipos=(*tipos, POINTER(c_void_p)))
    return s


def _sessoes():
    """(processo, controle de volume) de cada programa com som aberto, em todas as saídas de áudio."""
    _ole.CoInitializeEx(None, 0)
    enum = c_void_p()
    _ole.CoCreateInstance(byref(_guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")), None, 23, byref(_guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")), byref(enum))
    G = POINTER(_GUID)
    saidas = _pegar(enum, 3, 0, 1, tipos=(c_int, wintypes.DWORD))  # tocadores ativos
    q = wintypes.UINT()
    _chamar(saidas, 3, byref(q), tipos=(POINTER(wintypes.UINT),))
    for i in range(q.value):
        soltar = []
        try:
            d = _pegar(saidas, 4, i, tipos=(wintypes.UINT,))
            soltar.append(d)
            g = _pegar(d, 3, byref(_guid("{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}")), 23, None, tipos=(G, wintypes.DWORD, c_void_p))
            soltar.append(g)
            l = _pegar(g, 5)
            soltar.append(l)
            n = c_int()
            _chamar(l, 3, byref(n), tipos=(POINTER(c_int),))
            for j in range(n.value):
                s = _pegar(l, 4, j, tipos=(c_int,))
                soltar.append(s)
                c = _pegar(s, 0, byref(_guid("{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")), tipos=(G,))
                soltar.append(c)
                pid = wintypes.DWORD()
                _chamar(c, 14, byref(pid), tipos=(POINTER(wintypes.DWORD),))
                v = _pegar(s, 0, byref(_guid("{87CE5498-68D6-44E5-9215-6DA47EF883D8}")), tipos=(G,))
                soltar.append(v)
                yield pid.value, v
        except OSError:
            pass  # a saída foi desligada no meio
        finally:
            for p in reversed(soltar):
                _soltar(p)
    _soltar(saidas)
    _soltar(enum)


class _Processo(ctypes.Structure):
    _fields_ = [("tam", wintypes.DWORD), ("uso", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", c_void_p), ("modulo", wintypes.DWORD),
                ("linhas", wintypes.DWORD), ("pai", wintypes.DWORD), ("prioridade", wintypes.LONG), ("opcoes", wintypes.DWORD),
                ("nome", wintypes.WCHAR * 260)]


def _processos():
    """{processo: (nome, pai)}"""
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wintypes.HANDLE, POINTER(_Processo)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    foto, p, achados = k.CreateToolhelp32Snapshot(2, 0), _Processo(), {}
    p.tam = ctypes.sizeof(p)
    tem = k.Process32FirstW(foto, byref(p))
    while tem:
        achados[p.pid] = (p.nome.lower(), p.pai)
        tem = k.Process32NextW(foto, byref(p))
    k.CloseHandle(foto)
    return achados


def mudar(quais, mudo):
    """Cala (ou devolve) o som dos processos em que quais(pid) é verdade. Devolve quantos achou."""
    n = 0
    for pid, v in _sessoes():
        if quais(pid):
            m = wintypes.BOOL()
            _chamar(v, 6, byref(m), tipos=(POINTER(wintypes.BOOL),))
            if bool(m.value) != mudo:
                _chamar(v, 5, mudo, None, tipos=(wintypes.BOOL, c_void_p))
            n += 1
    return n


# ---- o guardião: um processo à parte, para devolver o som mesmo se o Dublador travar ou for encerrado
_CHAVE, _NOME = r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "Dublador PT-BR (devolver o som)"
_DONO, _PENDENTE = SOM / "silencio.txt", SOM / "mudo.txt"


def _lembrete(exe):
    """O Windows guarda o mudo. Se o PC desligar no meio, isto devolve o som na próxima vez que ele ligar; exe=None apaga.
    O Windows não vê o que um programa da loja anota no registro: ali fica num arquivo, e o som volta ao abrir o AI Dubber."""
    if LOJA:
        if exe:
            _PENDENTE.parent.mkdir(parents=True, exist_ok=True)
            return _PENDENTE.write_text(exe, encoding="utf-8")
        return _PENDENTE.unlink(missing_ok=True)
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _CHAVE) as k:
        if exe:
            py = Path(sys.executable).with_name("pythonw.exe")
            winreg.SetValueEx(k, _NOME, 0, winreg.REG_SZ, f'"{py}" "{Path(__file__).resolve()}" {exe}')
            return
        try:
            winreg.DeleteValue(k, _NOME)
        except FileNotFoundError:
            pass


def _guardar(exe=None):
    """Lê ordens na entrada: {"exe", "menos"} cala, null devolve. Entrada fechada = o Dublador acabou."""
    ordens, desde = queue.Queue(), time.monotonic()
    pendente, calando, menos, vivo = bool(exe), False, 0, not exe
    if vivo:
        def ler():
            for linha in sys.stdin:
                ordens.put(json.loads(linha))
            ordens.put("fim")
        threading.Thread(target=ler, daemon=True).start()
    else:
        _lembrete(exe)  # o Windows apaga o lembrete ao usar
    _DONO.parent.mkdir(parents=True, exist_ok=True)
    _DONO.write_text(str(os.getpid()))
    while vivo or pendente:
        try:
            # logo depois de abrir o vídeo, olha mais vezes: o som dele pode aparecer a qualquer momento
            o = ordens.get(timeout=(0.1 if time.monotonic() - desde < 20 else 0.4) if calando else 1 if pendente else None)
        except queue.Empty:
            o = ""
        if isinstance(o, dict):
            exe, menos, calando, pendente, desde = o["exe"], o["menos"], True, True, time.monotonic()
            _lembrete(exe)
        elif o is None:
            calando = False
        elif o == "fim":
            vivo = calando = False
        if not pendente:
            continue
        try:
            if not vivo and _DONO.read_text() != str(os.getpid()):
                return  # o Dublador foi aberto de novo, e o guardião dele assumiu
            # menos: o navegador que mostra o Dublador, de onde sai a voz
            todos = _processos()
            vistos = mudar(lambda p: p in todos and todos[p][0] == exe and not (menos and menos in (p, todos[p][1])), calando)
            if not calando and vistos:
                pendente = False
                _lembrete(None)
        except OSError:
            pass  # o som do Windows está reiniciando


def devolver_pendente():
    """O PC desligou com o navegador sem som: devolve agora (só na versão da loja)."""
    if LOJA and _PENDENTE.is_file():
        exe = _PENDENTE.read_text(encoding="utf-8").strip()
        if exe:
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), exe], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)


class Guarda:
    """O lado do programa: manda calar ou devolver."""

    def __init__(self):
        self.trava, self.proc, self.calado, self.menos = threading.Lock(), None, False, 0

    def _mandar(self, ordem):
        for _ in range(2):
            if not self.proc or self.proc.poll() is not None:
                self.proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve())], stdin=subprocess.PIPE,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
            try:
                self.proc.stdin.write(json.dumps(ordem).encode() + b"\n")
                return self.proc.stdin.flush()
            except OSError:
                self.proc = None

    def calar(self, exe, menos=None):
        """menos: processo da janela do Dublador, que continua com som; sem ele, vale o da vez anterior."""
        with self.trava:
            self.menos = menos or self.menos
            if os.name == "nt" and exe:
                self._mandar({"exe": exe, "menos": self.menos})
                self.calado = True

    def soltar(self):
        with self.trava:
            if self.calado:
                self._mandar(None)
                self.calado = False


if __name__ == "__main__":
    _guardar(*sys.argv[1:2])
