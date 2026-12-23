# -*- coding: utf-8 -*-
"""Descobre se a voz do vídeo é feminina ou masculina pelo texto (com o som, ouvir.py mede o tom da voz).

Só usa texto: a escolha que a pessoa já fez para o canal, a apresentação no começo do vídeo ("I'm Nicole") e o nome do
canal ("Move With Nicole"). Sem pista, ou com pistas que se contradizem, devolve None: aí o programa pergunta, não chuta.
"""
import json
import os
import re
import threading
from pathlib import Path

from lugares import DADOS

MEMORIA = DADOS / "canais.json"
VOZES_CANAL = DADOS / "canais-vozes.json"  # a voz de quem fala primeiro em cada canal, por idioma: {canal: {idioma: voz}}
_trava = threading.Lock()
_nomes = None

# apresentação, com o nome logo depois. Vale só para o começo do vídeo
_SOU = {
    "en": r"my name is|my name's|i'm|i am|this is|it's|it is", "es": r"me llamo|mi nombre es|soy", "fr": r"je m'appelle|je suis|moi c'est",
    "de": r"ich heiße|ich bin|mein name ist", "it": r"mi chiamo|sono|il mio nome è", "pt": r"meu nome é|me chamo|eu sou|aqui é",
}
_NOME_CERTO = re.compile(r"name|llamo|nombre|appelle|heiße|chiamo|nome|chamo")
# o que a pessoa diz de si mesma, em qualquer ponto do vídeo
_DIZ = {
    "f": r"as a (?:woman|mom|mother|girl|wife)|i'm a (?:woman|mom|mother|girl|wife)|when i was pregnant|when i was a (?:little )?girl|"
         r"como (?:mujer|madre)|soy una (?:mujer|madre|mamá)|en tant que (?:femme|mère)|als (?:frau|mutter)|como (?:mulher|mãe)",
    "m": r"as a (?:man|dad|father|husband)|i'm a (?:man|dad|father|guy|husband)|when i was a (?:little )?boy|"
         r"como (?:hombre|padre)|soy un (?:hombre|padre|papá)|en tant que (?:homme|père)|als (?:mann|vater)|como (?:homem|pai)",
}


def _lista():
    global _nomes
    if _nomes is None:
        _nomes = {}
        for linha in (Path(__file__).with_name("nomes.txt")).read_text(encoding="utf-8").splitlines():
            if linha[:2] in ("f ", "m "):
                _nomes.update(dict.fromkeys(linha[2:].split(), linha[0]))
    return _nomes


def _um_so(generos):
    achados = set(generos) - {None}
    return achados.pop() if len(achados) == 1 else None


def _do_canal(canal):
    canal = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", canal)  # MoveWithNicole
    return _um_so(_lista().get(w.lower()) for w in re.findall(r"[^\W\d_]+", canal) if w[0].isupper() and w[1:].islower())  # TED é sigla, não o Ted


def _da_apresentacao(palavras, idioma):
    comeco = " ".join(w for a, _, w in palavras if a < 90).replace("’", "'")
    certos, fracos = [], []
    for m in re.finditer(rf"(?<!\w)({_SOU.get(idioma, _SOU['en'])})\s+([^\W\d_]+)", comeco, re.I):
        g = _lista().get(m[2].lower())
        if _NOME_CERTO.search(m[1].lower()):
            certos.append(g)
        elif m[2][0].isupper():  # “this is Mark”, e não “this is mark”
            fracos.append(g)
    return _um_so(certos), _um_so(fracos)


def _do_que_diz(palavras):
    texto = " ".join(w for _, _, w in palavras).replace("’", "'")
    return _um_so(g for g, r in _DIZ.items() if re.search(rf"(?<!\w)(?:{r})(?!\w)", texto, re.I))


# ---- nomes numa conversa (conversa.py): quem se apresenta e quem é chamado pelo nome
_EU_SOU = {
    "en": r"my name is|my name's|i'm|i am", "es": r"me llamo|mi nombre es|soy", "fr": r"je m'appelle|je suis|moi c'est",
    "de": r"ich heiße|ich bin|mein name ist", "it": r"mi chiamo|sono|il mio nome è", "pt": r"meu nome é|me chamo|eu sou",
}
_N = r"([A-ZÀ-Ý][a-zà-ÿ]+)"
_CHAMA = [
    re.compile(rf"^(?:(?:so|well|hey|hi|okay|ok|oh|and|now|yeah|bueno|pues|alors|então|olha)[,]?\s+)?{_N},"),
    re.compile(rf",\s+{_N}\s*[?.!]"),
    re.compile(rf"(?i:\b(?:thanks|thank you|welcome|hey|hi|hello|obrigad[oa]|valeu|gracias|merci|danke|grazie))"
               rf"(?:,?\s+(?i:so much|very much|muito|mucho))?,?\s+{_N}\b"),
]


def genero_do_nome(nome):
    return _lista().get((nome or "").split()[0].lower()) if nome else None


def _e_nome(w):
    return w[0].isupper() and w[1:].islower() and w.lower() in _lista()


def apresentacao(texto, idioma):
    """O nome de quem diz “I'm Nicole” nesta fala, ou None."""
    texto = texto.replace("’", "'")
    for m in re.finditer(rf"(?<!\w)(?:{_EU_SOU.get(idioma, _EU_SOU['en'])})\s+([^\W\d_]+)", texto, re.I):
        if _e_nome(m[1]):
            return m[1]
    return None


def chamados(texto):
    """Os nomes de quem é chamado nesta fala (“Thanks, John”, “John, what do you think?”)."""
    return {m[1] for r in _CHAMA for m in r.finditer(texto.replace("’", "'")) if _e_nome(m[1])}


def _ler():
    try:
        d = json.loads(MEMORIA.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def lembrar(canal, genero):
    """A pessoa escolheu a voz: os próximos vídeos do canal já saem com uma do mesmo tipo."""
    if not canal or genero not in ("f", "m"):
        return
    with _trava:
        d = _ler()
        d[canal] = genero if d.get(canal) in (None, genero) else "varia"  # canal com várias pessoas: volta a perguntar
        _gravar(MEMORIA, d)


def _gravar(arq, d):
    tmp = arq.with_suffix(".parte")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, arq)


def voz_do_canal(canal, idioma):
    """A voz com que o canal foi dublado da última vez neste idioma, ou None."""
    try:
        d = json.loads(VOZES_CANAL.read_text(encoding="utf-8"))
        return (d.get(canal) or {}).get(idioma) if canal and isinstance(d, dict) else None
    except (OSError, ValueError, AttributeError):
        return None


def lembrar_voz(canal, idioma, voz):
    """O próximo vídeo do canal sai com a mesma voz: quem assiste reconhece o apresentador."""
    if not canal or not voz:
        return
    with _trava:
        try:
            d = json.loads(VOZES_CANAL.read_text(encoding="utf-8"))
            d = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            d = {}
        d.setdefault(canal, {})[idioma] = voz
        _gravar(VOZES_CANAL, d)


def descobrir(canal, palavras, idioma):
    """Devolve ("f", "m" ou None, de onde veio a pista)."""
    certo, fraco = _da_apresentacao(palavras, idioma)
    if certo:
        return certo, "a apresentação no vídeo"
    ja = _ler().get(canal)
    if ja:
        return (ja, "a sua escolha anterior para este canal") if ja in ("f", "m") else (None, "")
    for g, pista in ((_do_canal(canal), "o nome do canal"),
                     (_do_que_diz(palavras), "o que a pessoa diz de si"), (fraco, "a apresentação no vídeo")):
        if g:
            return g, pista
    return None, ""
