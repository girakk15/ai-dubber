# -*- coding: utf-8 -*-
"""Versão do programa e onde ficam os arquivos.

Rodando direto da pasta, tudo fica nela, como sempre foi. Instalado (instalado.txt) ou vindo da Microsoft Store (loja.txt), o que é da
pessoa fica fora da pasta do programa: atualizar não apaga nada.
"""
import os
from pathlib import Path

VERSAO = "1.2.2"
# endereço https de um arquivo {"versao": "1.0.1", "url": "https://.../instalador.exe", "sha256": "..."}. Vazio = não procura versão nova.
# Só vale para o instalador: na Microsoft Store, quem atualiza o programa é ela
ENDERECO = "https://github.com/girakk15/ai-dubber/releases/latest/download/versao.json"

APP_DIR = Path(__file__).resolve().parent.parent  # a pasta do programa; o código fica em programa/
LOJA = (APP_DIR / "loja.txt").is_file()
INSTALADO = (APP_DIR / "instalado.txt").is_file()
_LOCAL = Path(os.environ.get("LOCALAPPDATA") or Path.home())


def _pacote():
    """Nome da família do pacote da loja, ou None fora dela."""
    import ctypes
    n = ctypes.c_uint32(256)
    b = ctypes.create_unicode_buffer(256)
    return None if ctypes.windll.kernel32.GetCurrentPackageFamilyName(ctypes.byref(n), b) else b.value


def _documentos():
    import ctypes
    b = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, b)  # 5 = Documentos, mesmo se a pessoa mudou de lugar
    return Path(b.value) if b.value else Path.home() / "Documents"


if LOJA:
    # o Windows esconde dos outros programas o que um programa da loja grava em AppData, menos nesta pasta. O navegador precisa enxergar
    _familia = _pacote()
    DADOS = _LOCAL / "Packages" / _familia / "LocalState" if _familia else _LOCAL / "AI Dubber"
    SAIDA_DIR = _documentos() / "AI Dubber"  # desinstalar pela loja apaga DADOS; as dublagens ficam
else:
    DADOS = _LOCAL / "AI Dubber" if INSTALADO else APP_DIR
    SAIDA_DIR = DADOS / "dublados"
JANELA = DADOS / "janela" if LOJA else _LOCAL / "Dublador PT-BR" / "janela"  # perfil do navegador que mostra o programa
SOM = DADOS if LOJA else _LOCAL / "Dublador PT-BR"
