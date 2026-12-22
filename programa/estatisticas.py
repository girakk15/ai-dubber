# -*- coding: utf-8 -*-
"""Estatísticas de uso, para saber quantas pessoas usam o programa e onde ele falha. A pessoa desliga em Configurações.

Vai para o Supabase (tabela em supabase/estatisticas.sql) só isto: um número sorteado neste PC, que não tem ligação com a conta,
o que aconteceu (abriu, terminou uma dublagem, deu erro, bateu no limite do plano grátis), a versão, o plano e poucos detalhes
técnicos. Nunca o e-mail, o vídeo, o título, o texto ou caminhos de arquivo.
Rodando direto da pasta, que é o jeito de quem desenvolve, nada é mandado.
"""
import json
import os
import sys
import threading
import time
import urllib.request
import uuid

import conta
from lugares import DADOS, INSTALADO, LOJA, VERSAO

EVENTOS = {"abriu", "dublou", "erro", "limite"}
ENVIA = INSTALADO or LOJA
_ARQ = DADOS / "estatisticas.json"
_trava = threading.Lock()


def _ler():
    try:
        d = json.loads(_ARQ.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar(d):
    _ARQ.parent.mkdir(parents=True, exist_ok=True)
    tmp = _ARQ.with_suffix(".parte")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    os.replace(tmp, _ARQ)


def ligado():
    return _ler().get("ligado", True) is not False


def situacao():
    return {"ligado": ligado()}


def ligar(sim):
    with _trava:
        d = _ler()
        d["ligado"] = bool(sim)
        if not sim:
            d.pop("aparelho", None)  # desligar esquece o número: se ligar de novo, conta como outro aparelho
        _gravar(d)


def _plano():
    import plano  # aqui dentro: plano importa conta, e servidor importa os dois
    return "assinante" if conta.assinante() else "gratis" if plano.limitado() else "teste"


def _windows():
    try:
        return sys.getwindowsversion().build
    except AttributeError:
        return None


def registrar(evento, **extra):
    """Não espera nem reclama: sem internet, o aviso se perde e o programa segue igual."""
    if ENVIA and evento in EVENTOS:
        threading.Thread(target=_enviar, args=(evento, extra), daemon=True).start()


def _enviar(evento, extra):
    hoje = time.strftime("%Y-%m-%d")
    with _trava:
        d = _ler()
        if d.get("ligado", True) is False or (evento == "abriu" and d.get("abriu") == hoje):  # abrir conta uma vez por dia
            return
        if not d.get("aparelho"):
            d["aparelho"] = str(uuid.uuid4())
            _gravar(d)
        aparelho = d["aparelho"]
    try:
        corpo = {"aparelho": aparelho, "evento": evento, "versao": VERSAO, "origem": "loja" if LOJA else "instalador",
                 "plano": _plano(), "windows": _windows(), **{k: v for k, v in extra.items() if v is not None}}
        r = urllib.request.Request(conta.URL + "/rest/v1/estatisticas", json.dumps(corpo).encode("utf-8"),
                                   {"apikey": conta.CHAVE, "Content-Type": "application/json", "Prefer": "return=minimal"})
        with urllib.request.urlopen(r, timeout=15):
            pass
    except Exception:
        return
    if evento == "abriu":
        with _trava:
            d = _ler()
            if d.get("aparelho") == aparelho:
                d["abriu"] = hoje
                _gravar(d)
