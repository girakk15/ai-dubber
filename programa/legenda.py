# -*- coding: utf-8 -*-
"""Pega a transcrição do vídeo pelo link. Baixa só o texto, nunca o vídeo. O som, só com uma voz para cada pessoa (ouvir.py).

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


# marca de que outra pessoa começou a falar, no começo da linha: ">>" (a automática e a de TV), "- " (a de filme) e
# "NOME:" (a feita por pessoa). O nome só vale se aparecer mais de uma vez: "Note:" e "Step 1:" aparecem uma
_MARCA = re.compile(r"^\s*(?:>>+|[-–—](?=\s))\s*")
_ROTULO = re.compile(r"^\s*(?:>>+\s*)?([A-ZÀ-Ý][\wÀ-ÿ'.-]*(?:\s[A-ZÀ-Ý][\wÀ-ÿ'.-]*){0,2})\s*:\s+(?=\S)")


def _linhas(txt):
    """Divide o texto de um trecho da legenda nas linhas que começam outra pessoa. Devolve [(texto, troca?, nome)]."""
    saida = []
    for linha in txt.split("\n"):
        linha = linha.strip()
        if not linha:
            continue
        nome, troca = None, False
        m = _ROTULO.match(linha)
        if m and len(m[1]) <= 30 and not re.search(r"\d", m[1]):
            nome, troca, linha = m[1].strip(), True, linha[m.end():]
            nome = nome if len(nome) <= 3 else nome.title()  # "TK" é sigla; "JOHN SMITH" vira John Smith
        else:
            m = _MARCA.match(linha)
            if m:
                troca, linha = True, linha[m.end():]
        if troca or not saida:
            saida.append([linha, troca, nome])
        else:
            saida[-1][0] += " " + linha
    return [(re.sub(r"\s+", " ", t).strip(), tr, n) for t, tr, n in saida if t.strip()]


def ler_json3(dados, automatica):
    """Transforma a legenda do YouTube em palavras com tempo. Devolve (palavras, trocas), em que trocas são os
    momentos em que outra pessoa começa a falar: [(segundos, nome ou None)]."""
    eventos = dados.get("events") or []
    trocas = []
    if not automatica:
        trechos = []
        for e in eventos:
            txt = "".join(s.get("utf8", "") for s in e.get("segs") or [])
            if not txt.strip() or re.fullmatch(r"[\[\(♪].*[\]\)♪]", re.sub(r"\s+", " ", txt).strip()):
                continue
            ini = e.get("tStartMs", 0) / 1000
            dur = e.get("dDurationMs", 0) / 1000
            partes = _linhas(txt)
            total = sum(len(t) for t, _, _ in partes) or 1
            t = ini
            for texto, troca, nome in partes:  # duas pessoas no mesmo trecho dividem o tempo dele
                d = dur * len(texto) / total
                if troca:
                    trocas.append((t, nome))
                trechos.append([t, t + d, texto])
                t += d
        for a, b in zip(trechos, trechos[1:]):
            a[1] = max(a[0] + 0.05, min(a[1], b[0]))
        nomes = [n for _, n in trocas if n]
        trocas = [(t, n if n and nomes.count(n) > 1 else None) for t, n in trocas]
        return tx.palavras_de_trechos(trechos), trocas

    ws = []
    for e in eventos:
        if not e.get("segs") or e.get("aAppend"):
            continue
        marca = False
        for s in e["segs"]:
            w = s.get("utf8", "").strip()
            if ">>" in w:
                marca = True
                w = w.replace(">>", " ").strip()
            if w and not re.fullmatch(r"\[.*\]", w):
                t = (e.get("tStartMs", 0) + s.get("tOffsetMs", 0)) / 1000
                if marca:  # a troca vale na primeira palavra depois do ">>"
                    trocas.append((t, None))
                    marca = False
                ws.append((t, w))
    ws.sort(key=lambda p: p[0])
    saida = []
    for i, (t, w) in enumerate(ws):
        fim = t + 0.25 + 0.05 * len(w)
        saida.append((t, min(fim, ws[i + 1][0]) if i + 1 < len(ws) else fim, w))
    return saida, trocas


def pegar(url, destino, rel, de_novo=True):
    """Devolve (palavras com tempo, idioma, dados do vídeo, trocas de pessoa)."""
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
            palavras, trocas = ler_json3(json.loads(ydl.urlopen(endereco).read().decode("utf-8")), auto)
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
    return palavras, idioma, info, trocas
