# -*- coding: utf-8 -*-
"""Dublar a partir da transcrição, buscada pelo link (legenda.py). Não baixa o vídeo; o som, só com uma voz para cada pessoa.

O título e o canal vêm do oEmbed, o serviço público do YouTube para mostrar o cartão de um link.
"""
import json
import re
import urllib.parse
import urllib.request

import conversa
import legenda
import quem
import texto as tx

def id_do_link(link):
    m = re.search(r"(?:youtu\.be/|[?&]v=|/(?:shorts|embed|live)/)([\w-]{11})(?![\w-])", link)
    return m[1] if m else None


def cartao(vid):
    """Título e canal pelo serviço público de incorporação. Se não vier, o vídeo segue sem título."""
    url = "https://www.youtube.com/oembed?" + urllib.parse.urlencode(
        {"format": "json", "url": f"https://www.youtube.com/watch?v={vid}"})
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            d = json.loads(r.read(200_000))
        return str(d.get("title") or ""), str(d.get("author_name") or "")
    except Exception:
        return "", ""


def preparar(link, destino, rel, mostrar):
    """Monta o projeto (dict) com o link."""
    rel.etapa(0, "Lendo a transcrição")
    vid = id_do_link(link)
    url = f"https://www.youtube.com/watch?v={vid}"
    titulo, canal = cartao(vid)
    proj = {"id": vid, "titulo": titulo or f"Vídeo {vid}", "url": url, "midia": None, "duracao": 0, "canal": canal, "categoria": None}
    mostrar(proj)
    palavras, idioma, info, trocas = legenda.pegar(url, destino, rel)
    rel.checar()
    proj.update(titulo=titulo or info.get("title") or proj["titulo"], canal=canal or info.get("channel") or "",
                duracao=float(info.get("duration") or 0), categoria=(info.get("categories") or [None])[0])
    proj["duracao"] = proj["duracao"] or palavras[-1][1] + 1
    proj["origem"] = idioma
    if idioma == "en":
        palavras = tx.sem_muletas(palavras)
        if not tx.tem_pontuacao(palavras):
            rel.status(None, "Colocando a pontuação na transcrição")
            try:
                palavras = tx.pontuar_ingles(palavras)
            except Exception as ex:
                rel.log(f"Segue sem pontuar ({type(ex).__name__}: {str(ex)[:80]}).")
    # as palavras e as marcas ficam guardadas: com o som (ouvir.py), as vezes de falar são refeitas por ele
    proj["palavras"], proj["trocas"] = palavras, trocas
    palavras, turnos, proj["vezes"] = conversa.separar(palavras, trocas)
    proj["falas"] = tx.montar_falas(palavras, turnos, sem_espaco=idioma in tx.SEM_ESPACO)
    conversa.dividir(proj, idioma)
    # o canal, a memória e a apresentação do começo são de quem fala primeiro: quase sempre o dono do canal
    primeira = [p for p, t in zip(palavras, turnos) if proj["vezes"][t]["pessoa"] == 0]
    genero, pista = quem.descobrir(proj["canal"], primeira, idioma)
    proj["tom0"] = genero
    if not proj["pessoas"][0]["tom"]:
        proj["pessoas"][0]["tom"] = genero
    rel.log(f"Voz {'feminina' if genero == 'f' else 'masculina'}. Pista: {pista}." if genero else "Sem pista de quem fala.")
    if len(proj["pessoas"]) > 1:
        rel.log(f"{len(proj['pessoas'])} pessoas falando, em {len(trocas)} trocas marcadas na legenda.")
    rel.log(f"{len(proj['falas'])} falas em frases inteiras.")
    return proj
