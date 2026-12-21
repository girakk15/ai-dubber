# -*- coding: utf-8 -*-
"""O que cada plano pode fazer.

Grátis: até 3 vídeos por dia, de até 10 minutos cada, com uma voz. Assinante: sem limite de vídeos e com todas as vozes.
O vídeo só conta quando a dublagem termina, e refazer o mesmo vídeo no mesmo dia não gasta outro.
"""
import json
import os
import threading
import time

import conta
from lugares import DADOS

LIMITES = True  # desligado, todo mundo usa tudo
POR_DIA = 3
MINUTOS = 10
VOZ = "helena"  # a voz do plano grátis, uma das que estão em vozes.py

_ARQ = DADOS / "uso.json"
_trava = threading.Lock()


class Limite(ValueError):
    """O plano grátis não deixa: a tela oferece a assinatura."""


def limitado():
    return LIMITES and not conta.assinante()


def _hoje():
    """Vídeos já dublados hoje, pelo relógio do PC."""
    try:
        d = json.loads(_ARQ.read_text(encoding="utf-8"))
        return [str(v) for v in d["videos"]] if d["dia"] == time.strftime("%Y-%m-%d") else []
    except (OSError, ValueError, KeyError, TypeError):
        return []


def conferir(vid, duracao=0):
    """Dá erro, com o motivo, se o plano grátis não deixa dublar este vídeo agora."""
    if not limitado():
        return
    if duracao > MINUTOS * 60:
        raise Limite(f"No plano grátis, o vídeo pode ter até {MINUTOS} minutos. Com a assinatura, não há limite.")
    feitos = _hoje()
    if vid not in feitos and len(feitos) >= POR_DIA:
        raise Limite(f"Você já dublou {POR_DIA} vídeos hoje, o limite do plano grátis. Volte amanhã ou assine para dublar sem limite.")


def contar(vid):
    """Conta também para quem assina: se a assinatura acabar no meio do dia, o limite vale a partir do que já foi feito."""
    with _trava:
        feitos = _hoje()
        if vid in feitos:
            return
        tmp = _ARQ.with_suffix(".parte")
        _ARQ.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"dia": time.strftime("%Y-%m-%d"), "videos": feitos + [vid]}), encoding="utf-8")
        os.replace(tmp, _ARQ)


def situacao():
    return {"limitado": limitado(), "usados": min(len(_hoje()), POR_DIA), "por_dia": POR_DIA, "minutos": MINUTOS, "voz": VOZ}
