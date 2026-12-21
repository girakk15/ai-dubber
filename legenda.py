# -*- coding: utf-8 -*-
"""Pega a transcrição do vídeo pelo link. Baixa só o texto: nunca o vídeo nem o áudio.

ATENÇÃO: não é uma API oficial. O YouTube só entrega a transcrição oficialmente ao dono do vídeo, então isto pode
parar de funcionar e precisa ser avaliado antes de vender. Está isolado aqui.
"""
import json
import re

import atualizador
import texto as tx


def _ydl():
    return atualizador.yt_dlp().YoutubeDL({"quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True,
                             "skip_download": True, "ignore_no_formats_error": True})


def _base(k):
    return k.split("-")[0].lower()


def escolher_legenda(info, destino="pt-BR"):
    """Devolve (endereço, automática?, idioma). Prefere a feita por pessoa; depois a automática original."""
    subs, autos = info.get("subtitles") or {}, info.get("automatic_captions") or {}

    def json3(lista):
        return next((f["url"] for f in lista or [] if f.get("ext") == "json3" and f.get("url")), None)

    # "-orig" é a legenda do áudio de verdade; vídeos com dublagem automática têm várias
    originais = [k for k in autos if k.endswith("-orig")]
    achados = [_base(k) for k in subs if json3(subs[k])] + [_base(k) for k in originais]
    falado = _base(info.get("language") or "")  # o idioma do áudio, quando o YouTube diz
    idiomas = list(dict.fromkeys(([falado] if falado in achados else []) + (["en"] if "en" in achados else []) +
                                 [_base(k) for k in originais] + ([_base(k) for k in subs] if not originais else [])))
    for idi in idiomas:
        if idi == _base(destino):
            continue
        for k in sorted((k for k in subs if _base(k) == idi), key=len):
            u = json3(subs[k])
            if u:
                return u, False, idi
        for k in [k for k in originais if _base(k) == idi] + [k for k in autos if k == idi and idi == "en"]:
            u = json3(autos[k])
            if u:
                return u, True, idi
    return None, None, None


def ler_json3(dados, automatica):
    """Transforma a legenda do YouTube em palavras com tempo."""
    eventos = dados.get("events") or []
    if not automatica:
        trechos = []
        for e in eventos:
            txt = re.sub(r"\s+", " ", "".join(s.get("utf8", "") for s in e.get("segs") or [])).strip()
            if not txt or re.fullmatch(r"[\[\(♪].*[\]\)♪]", txt):
                continue
            ini = e.get("tStartMs", 0) / 1000
            trechos.append([ini, ini + e.get("dDurationMs", 0) / 1000, txt])
        for a, b in zip(trechos, trechos[1:]):
            a[1] = max(a[0] + 0.05, min(a[1], b[0]))
        return tx.palavras_de_trechos(trechos)

    ws = []
    for e in eventos:
        if not e.get("segs") or e.get("aAppend"):
            continue
        for s in e["segs"]:
            w = re.sub(r"^>>\s*", "", s.get("utf8", "").strip())
            if w and not re.fullmatch(r"\[.*\]", w):
                ws.append(((e.get("tStartMs", 0) + s.get("tOffsetMs", 0)) / 1000, w))
    ws.sort(key=lambda p: p[0])
    saida = []
    for i, (t, w) in enumerate(ws):
        fim = t + 0.25 + 0.05 * len(w)
        saida.append((t, min(fim, ws[i + 1][0]) if i + 1 < len(ws) else fim, w))
    return saida


def pegar(url, destino, rel, de_novo=True):
    """Devolve (palavras com tempo, idioma, dados do vídeo)."""
    try:
        with _ydl() as ydl:
            info = ydl.extract_info(url, download=False)
            endereco, auto, idioma = escolher_legenda(info, destino)
            if not endereco:
                tem = {_base(k) for k in info.get("subtitles") or {}} | \
                      {_base(k) for k in info.get("automatic_captions") or {} if k.endswith("-orig")}
                if _base(destino) in tem:
                    raise RuntimeError(f"Este vídeo já está em {tx.IDIOMAS[destino]}. Escolha outro idioma em “Dublar para”.")
                raise RuntimeError("Este vídeo não tem transcrição no YouTube, ou não está disponível.")
            palavras = ler_json3(json.loads(ydl.urlopen(endereco).read().decode("utf-8")), auto)
    except RuntimeError:
        raise
    except Exception as ex:
        rel.log(f"{type(ex).__name__}: {str(ex)[:300]}")
        if de_novo:
            rel.status(None, "Atualizando a leitura do YouTube")
            if atualizador.socorro():
                return pegar(url, destino, rel, False)
        raise RuntimeError("O YouTube não entregou a transcrição. Espere um minuto e tente de novo.") from None
    if not palavras:
        raise RuntimeError("A transcrição deste vídeo está vazia.")
    rel.log(f"Transcrição {'automática' if auto else 'feita por pessoa'} em {idioma}: {len(palavras)} palavras.")
    return palavras, idioma, info
