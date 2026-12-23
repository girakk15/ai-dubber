# -*- coding: utf-8 -*-
"""O que cada plano pode fazer.

Grátis: até 3 vídeos por dia, com uma voz; de vídeo mais longo que 10 minutos, dubla os 10 primeiros.
Assinante: sem limite de vídeos, vídeo inteiro e todas as vozes.
Teste: nos primeiros 7 dias depois da primeira dublagem, quem não assina usa tudo, como assinante.
O vídeo só conta quando a dublagem termina, e refazer o mesmo vídeo no mesmo dia não gasta outro.
O começo do teste e os vídeos do dia ficam também no registro do Windows: apagar um arquivo não recomeça nenhum dos dois.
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
DIAS_TESTE = 7

_ARQ = DADOS / "uso.json"
_TESTE = DADOS / "teste.json"
_trava = threading.Lock()


class Limite(ValueError):
    """O plano grátis não deixa: a tela oferece a assinatura."""


_REG = r"Software\AI Dubber"


def _registro(nome, valor=None):
    """Lê (valor None) ou grava uma cópia no registro do Windows, do usuário. Sem registro, vale só o arquivo."""
    try:
        import winreg
        if valor is None:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG) as k:
                return json.loads(winreg.QueryValueEx(k, nome)[0])
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _REG) as k:
            winreg.SetValueEx(k, nome, 0, winreg.REG_SZ, json.dumps(valor))
    except (OSError, ValueError, ImportError):
        return None


def _gravar(arq, dados):
    tmp = arq.with_suffix(".parte")
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(dados), encoding="utf-8")
    os.replace(tmp, arq)
    _registro(arq.stem, dados)


def _ler(arq):
    """O que ficou no arquivo e o que ficou no registro: [arquivo, registro], cada um dict ou None."""
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = None
    r = _registro(arq.stem)
    return [x if isinstance(x, dict) else None for x in (d, r)]


def _inicio_teste():
    """Quando o teste começou, ou None se ainda não começou. Vale o começo mais antigo dos dois lugares."""
    lidos, inicios = _ler(_TESTE), []
    for d in lidos:
        try:
            inicios.append(float(d["inicio"]))
        except (TypeError, KeyError, ValueError):
            pass
    if inicios and lidos[1] is None:  # o teste começou antes desta versão: guarda a cópia agora
        _registro(_TESTE.stem, {"inicio": min(inicios)})
    return min(inicios) if inicios else None


def _teste_restante():
    """Segundos de teste que faltam; antes da primeira dublagem, o teste inteiro."""
    ini = _inicio_teste()
    total = DIAS_TESTE * 86400
    return total if ini is None else max(0.0, min(total, ini + total - time.time()))


def em_teste():
    return _teste_restante() > 0


def limitado():
    return LIMITES and not conta.assinante() and not em_teste()


def _hoje():
    """Vídeos já dublados hoje, pelo relógio do PC, somando os dois lugares."""
    feitos, dia = [], time.strftime("%Y-%m-%d")
    for d in _ler(_ARQ):
        try:
            if d["dia"] == dia:
                feitos += [str(v) for v in d["videos"] if str(v) not in feitos]
        except (TypeError, KeyError):
            pass
    return feitos


def conferir(vid):
    """Dá erro, com o motivo, se o plano grátis não deixa dublar este vídeo agora."""
    if not limitado():
        return
    feitos = _hoje()
    if vid not in feitos and len(feitos) >= POR_DIA:
        raise Limite(f"Você já dublou {POR_DIA} vídeos hoje, o limite do plano grátis. Volte amanhã ou assine para dublar sem limite.")


def corte(duracao):
    """Até onde o plano grátis dubla este vídeo, em segundos; None, o vídeo inteiro."""
    return MINUTOS * 60 if limitado() and duracao > MINUTOS * 60 else None


def contar(vid):
    """Conta também para quem assina: se a assinatura acabar no meio do dia, o limite vale a partir do que já foi feito.
    A primeira dublagem começa o teste."""
    with _trava:
        if LIMITES and _inicio_teste() is None and not conta.assinante():
            _gravar(_TESTE, {"inicio": time.time()})
        feitos = _hoje()
        if vid not in feitos:
            _gravar(_ARQ, {"dia": time.strftime("%Y-%m-%d"), "videos": feitos + [vid]})


def situacao():
    resta = _teste_restante() if LIMITES and not conta.assinante() else 0
    ini = _inicio_teste()
    return {"limitado": limitado(), "usados": min(len(_hoje()), POR_DIA), "por_dia": POR_DIA, "minutos": MINUTOS, "voz": VOZ,
            "teste": {"dias": DIAS_TESTE, "resta_dias": -(-int(resta) // 86400) if resta else 0, "comecou": ini is not None,
                      "acabou_ha": int((time.time() - ini - DIAS_TESTE * 86400) // 86400) if ini is not None and not resta else None}}
