# -*- coding: utf-8 -*-
# Copyright (c) 2026 girakk15
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Este arquivo, e só ele, é software livre sob a GNU GPL versão 3 ou posterior
# (https://www.gnu.org/licenses/gpl-3.0.html), porque usa o eSpeak NG, que tem essa licença.
# Ele roda como um programa separado: o AI Dubber só conversa com ele por texto (entrada e saída padrão),
# como faz com o FFmpeg. Código do eSpeak NG: https://github.com/espeak-ng/espeak-ng
"""Transforma texto em fonemas (IPA) com o eSpeak NG. Usado pelas vozes Kokoro e Piper.

Protocolo: uma linha JSON por pedido na entrada, {"texto": ..., "voz": "pt-br", "liga": "^" ou ""},
e uma linha JSON por resposta na saída, {"fonemas": ...} ou {"erro": ...}.
"""
import ctypes
import json
import re
import sys

import espeakng_loader

_PONTUACAO = re.compile(r"(\s*[.,;:!?¡¿…—–\-\"«»“”()]+\s*)")


class Espeak:
    def __init__(self):
        self.lib = ctypes.cdll.LoadLibrary(espeakng_loader.get_library_path())
        self.lib.espeak_TextToPhonemes.restype = ctypes.c_char_p
        self.lib.espeak_TextToPhonemes.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int, ctypes.c_int]
        # saída síncrona (sem tocar som), sem opções; a pasta de dados vem junto com a biblioteca
        if self.lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0) <= 0:
            raise RuntimeError("eSpeak NG não iniciou")
        self.voz = None

    def _trecho(self, texto, liga):
        # bit 1: IPA. Com ligadura, bit 7 e o caractere nos bits 8-23 unem fonemas de duas letras (tʃ vira t^ʃ)
        modo = 0x02 | ((0x80 | ord(liga) << 8) if liga else 0)
        buf = ctypes.create_string_buffer(texto.encode("utf-8"))
        ptr = ctypes.c_void_p(ctypes.addressof(buf))
        partes = []
        while ptr.value:
            r = self.lib.espeak_TextToPhonemes(ctypes.byref(ptr), 1, modo)  # 1: texto em UTF-8
            if r:  # sem as marcas de troca de idioma, como "(en)" numa palavra estrangeira
                partes.append(re.sub(r"\([a-z]{2,3}(-[a-z0-9]+)?\)", "", r.decode("utf-8", "replace")).strip())
        return " ".join(p for p in partes if p)

    def fonemas(self, texto, voz="pt-br", liga=""):
        if voz != self.voz:
            if self.lib.espeak_SetVoiceByName(voz.encode()) != 0:
                raise ValueError(f"voz do eSpeak desconhecida: {voz}")
            self.voz = voz
        # o eSpeak descarta a pontuação, que as vozes usam para pausar e entoar: ela volta no lugar dela
        saida = []
        for pedaco in _PONTUACAO.split(texto):
            if not pedaco:
                continue
            if _PONTUACAO.fullmatch(pedaco):
                p = re.sub(r"\s+", " ", pedaco)
                saida.append(p.replace("—", ",").replace("–", ","))
            elif pedaco.strip():
                saida.append(self._trecho(pedaco, liga))
        return re.sub(r"\s+", " ", "".join(saida)).strip()


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    es = Espeak()
    for linha in sys.stdin:
        try:
            d = json.loads(linha)
            r = {"fonemas": es.fonemas(d["texto"], d.get("voz", "pt-br"), d.get("liga", ""))}
        except Exception as ex:
            r = {"erro": f"{type(ex).__name__}: {ex}"}
        sys.stdout.write(json.dumps(r, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
