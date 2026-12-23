# -*- coding: utf-8 -*-
"""As vozes que o programa já ouviu: a mesma pessoa, em outro vídeo ou em outro canal, sai com a mesma voz de dublagem.

Para cada pessoa de um vídeo dublado com o som ouvido (ouvir.py), guarda a impressão da voz (a média das janelas
dela), o nome e o gênero que se sabe, e a voz de dublagem escolhida em cada idioma. Fica só neste PC, em
vozes-conhecidas.json; nada vai para a internet. Medido em 8 vídeos: a mesma pessoa em vídeos diferentes dá 0,74 a 0,91
(Joe Rogan em dois cortes; Mel Robbins num estúdio de TV e num palco do TEDx); pessoas diferentes, no máximo 0,45.
"""
import json
import secrets
import threading
import time

import numpy as np

from lugares import DADOS

ARQ = DADOS / "vozes-conhecidas.json"
MESMA = 0.6        # impressão média parecida assim: é a mesma pessoa
JANELA = 0.62      # uma janela parecida assim com alguém conhecido: é ele falando (para achar quem fala pouco)
MAX = 500          # pessoas lembradas; passando disso, esquece quem não aparece há mais tempo
_trava = threading.Lock()


def _ler():
    try:
        d = json.loads(ARQ.read_text(encoding="utf-8"))
        return [p for p in d.get("pessoas", []) if isinstance(p, dict) and p.get("imp")]
    except (OSError, ValueError, AttributeError):
        return []


def _gravar(pessoas):
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    tmp = ARQ.with_suffix(".parte")
    tmp.write_text(json.dumps({"versao": 1, "pessoas": pessoas}, ensure_ascii=False), encoding="utf-8")
    tmp.replace(ARQ)


def impressoes():
    """As impressões de quem o programa conhece, uma por linha (para achar quem fala pouco num vídeo)."""
    ps = _ler()
    if not ps:
        return None
    m = np.array([p["imp"] for p in ps], np.float32)
    return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


def reconhecer(proj):
    """Marca as pessoas do projeto que o programa já ouviu antes: o nome, o gênero e a voz de dublagem de sempre."""
    centros = (proj.get("som") or {}).get("centros") or {}
    conhecidas = _ler()
    if not centros or not conhecidas:
        return
    m = np.array([p["imp"] for p in conhecidas], np.float32)
    m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
    pares = []
    for pid, c in centros.items():
        sim = m @ c
        for j in np.argsort(-sim)[:3]:
            if sim[j] >= MESMA:
                pares.append((float(sim[j]), pid, int(j)))
    usadas, feitas = set(), set()
    for sim, pid, j in sorted(pares, reverse=True):  # cada conhecida vale para uma pessoa só, a mais parecida
        if j in usadas or pid in feitas:
            continue
        usadas.add(j)
        feitas.add(pid)
        k = conhecidas[j]
        p = next((x for x in proj["pessoas"] if x["id"] == pid), None)
        if not p:
            continue
        p["conhecida"] = k["id"]
        p["vezes_vista"] = k.get("vistos", 1)
        p["sempre"] = dict(k.get("vozes") or {})
        if k.get("nome") and not p.get("nome"):
            p["nome"] = k["nome"]
        if k.get("tom") in ("m", "f"):
            p["tom"] = k["tom"]  # quem usa já disse (ou a voz era clara): vale mais que o tom medido agora


def lembrar(proj, idioma, elenco):
    """Depois de dublar: guarda a voz de cada pessoa e a voz de dublagem que ela ganhou."""
    som = proj.get("som") or {}
    centros, contas = som.get("centros") or {}, som.get("janelas") or {}
    # com uma voz para todas num vídeo de várias pessoas, a média mistura vozes: não serve para reconhecer ninguém
    if not centros or (not proj.get("varias") and proj.get("quantas_som", 1) != 1):
        return
    with _trava:
        conhecidas = _ler()
        por_id = {k["id"]: k for k in conhecidas}
        hoje = time.strftime("%Y-%m-%d")
        for p in proj["pessoas"]:
            c, n = centros.get(p["id"]), contas.get(p["id"], 0)
            if c is None or n < 8:  # pouca fala: a impressão sai fraca
                continue
            k = por_id.get(p.get("conhecida"))
            if k:
                velho = np.array(k["imp"], np.float32) * min(k.get("janelas", n), 2000)
                novo = velho + c * n
                k["imp"] = [round(float(x), 4) for x in novo / max(np.linalg.norm(novo), 1e-9)]
                k["janelas"] = min(k.get("janelas", 0) + n, 2000)
                k["vistos"] = k.get("vistos", 1) + 1
            else:
                k = {"id": secrets.token_hex(6), "imp": [round(float(x), 4) for x in c], "janelas": n, "vistos": 1}
                conhecidas.append(k)
                por_id[k["id"]] = k
                p["conhecida"] = k["id"]
            if elenco.get(p["id"]):
                k.setdefault("vozes", {})[idioma] = elenco[p["id"]]
            k["nome"] = p.get("nome") or k.get("nome")
            k["tom"] = p.get("tom") or k.get("tom")
            if p.get("hz"):
                k["hz"] = p["hz"]
            canais = k.setdefault("canais", [])
            if proj.get("canal") and proj["canal"] not in canais:
                canais.append(proj["canal"])
                del canais[:-5]
            k["visto"] = hoje
        conhecidas.sort(key=lambda k: k.get("visto", ""), reverse=True)
        _gravar(conhecidas[:MAX])


def quantas():
    return len(_ler())


def esquecer():
    """Apaga todas as vozes lembradas."""
    with _trava:
        ARQ.unlink(missing_ok=True)
