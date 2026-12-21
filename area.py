# -*- coding: utf-8 -*-
"""Lê o texto copiado (Ctrl+C) no Windows, para a resposta da IA entrar sozinha."""
import ctypes
import os
import time
from ctypes import wintypes

if os.name == "nt":
    _u, _k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    _u.OpenClipboard.argtypes = [wintypes.HWND]
    _u.GetClipboardData.argtypes, _u.GetClipboardData.restype = [wintypes.UINT], wintypes.HANDLE
    _u.GetClipboardSequenceNumber.restype = wintypes.DWORD
    _k.GlobalLock.argtypes, _k.GlobalLock.restype = [wintypes.HGLOBAL], wintypes.LPVOID
    _k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]


def vez():
    """Número que o Windows aumenta a cada cópia: diz se algo novo foi copiado, sem ler o conteúdo."""
    return _u.GetClipboardSequenceNumber()


def texto():
    for _ in range(10):  # outro programa pode estar usando a área de transferência neste instante
        if _u.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        return ""
    try:
        h = _u.GetClipboardData(13)  # 13 = texto Unicode; None se foi copiada uma imagem ou arquivo
        p = _k.GlobalLock(h) if h else None
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)
        finally:
            _k.GlobalUnlock(h)
    finally:
        _u.CloseClipboard()
