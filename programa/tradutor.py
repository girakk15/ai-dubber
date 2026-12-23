# -*- coding: utf-8 -*-
"""Tradutor automático, grátis e sem conta: tudo acontece no PC da pessoa.

Quem traduz é o tradutor embutido do navegador (Edge 148+ ou Chrome 138+), chamado pela própria tela do programa
(veja “tradutor do navegador” em web/comum.js). Se ele não existir, falhar ou parar de responder, o Opus-MT termina
o que faltou. O Opus-MT só traduz do inglês para o português.
"""
import os
import re
import threading
import time

import recursos
import texto as tx

LOTE = 8              # falas por vez para a tela
SEM_TELA = 12         # segundos esperando alguma tela aparecer
SEM_RESPOSTA = 75     # a tela começou e sumiu (o navegador atrasa janelas escondidas)
PREPARO_PARADO = 240  # o download do navegador não anda
_RESERVA = {"pt-BR": ">>pob<<", "pt-PT": ">>por<<"}


class Mesa:
    """Onde o motor deixa as falas e a tela do programa devolve as traduções. Só uma tela traduz por vez."""

    def __init__(self):
        self.trava = threading.Lock()
        self.p, self.conta = None, 0

    def abrir(self, textos, reserva):
        with self.trava:
            self.conta += 1
            agora = time.time()
            self.p = {"id": f"{int(agora)}-{self.conta}", "textos": textos, "prontas": {}, "reserva": reserva, "tela": None, "visto": agora,
                      "preparo": 0.0, "andou": agora, "traduzindo": False, "clique": False, "erro": None}
            return self.p

    def fechar(self):
        with self.trava:
            self.p = None

    def falas(self, d):
        """A tela entrega o que traduziu (ou conta como vai) e recebe as próximas falas."""
        with self.trava:
            p, agora = self.p, time.time()
            if not p or p["id"] != d.get("id") or p["erro"]:
                return {"fim": True}
            outra = p["tela"] not in (None, d.get("tela"))
            if outra and agora - p["visto"] < (25 if p["traduzindo"] else 8):  # a outra tela ainda pode estar no meio
                return {"espera": True}
            if d.get("solta"):  # a pessoa mudou de tela: a próxima continua na hora
                if not outra:
                    p["tela"], p["visto"] = None, agora
                return {"fim": True}
            p["tela"], p["visto"] = d.get("tela"), agora
            if d.get("erro"):
                p["erro"] = str(d["erro"])[:200]
                return {"fim": True}
            clique = bool(d.get("clique"))
            preparo = d.get("preparo")
            if clique or p["clique"] or isinstance(preparo, (int, float)) and preparo != p["preparo"]:
                p["andou"] = agora
            p["clique"] = clique
            if isinstance(preparo, (int, float)):
                p["preparo"] = float(preparo)
            prontas = d.get("prontas")
            if isinstance(prontas, dict):
                p["traduzindo"] = True
                for n, t in prontas.items():
                    if str(n).isdigit() and int(n) < len(p["textos"]) and isinstance(t, str) and t.strip():
                        p["prontas"][int(n)] = re.sub(r"\s+", " ", t).strip()
            faltam = [n for n in range(len(p["textos"])) if n not in p["prontas"]]
            return {"falas": [[n, p["textos"][n]] for n in faltam[:LOTE]], "fim": not faltam}


MESA = Mesa()


def _pelo_navegador(textos, de, para, reserva, rel):
    """Devolve ({número: tradução}, motivo). Com motivo, o navegador não terminou."""
    p = MESA.abrir(textos, reserva)
    rel.avisar({"nav": {"id": p["id"], "de": de, "para": para, "reserva": reserva}})
    rel.log("Tradutor: o do navegador, neste dispositivo")
    total, antes = len(textos), None
    try:
        while len(p["prontas"]) < total:
            rel.checar()
            agora, calado = time.time(), time.time() - p["visto"]
            if p["erro"]:
                return p["prontas"], p["erro"]
            if p["tela"] is None and calado > SEM_TELA:
                return p["prontas"], "nenhuma janela do programa respondeu"
            if calado > SEM_RESPOSTA:
                return p["prontas"], "a janela parou de responder"
            if not p["traduzindo"] and agora - p["andou"] > PREPARO_PARADO:
                return p["prontas"], "o navegador não terminou de se preparar"
            if p["traduzindo"]:
                if antes is None:
                    rel.inicio_etapa = agora  # o preparo não entra na conta do tempo que falta
                mostra = (len(p["prontas"]) / total, f"Traduzindo: {len(p['prontas'])} de {total} falas")
            elif p["clique"]:
                mostra = (None, "Traduzindo: falta o seu clique em “Preparar”")
            elif p["preparo"]:
                mostra = (None, f"Traduzindo: preparando o tradutor, só na primeira vez ({p['preparo'] * 100:.0f}%)")
            else:
                mostra = (None, "Traduzindo: abrindo o tradutor")
            if p["traduzindo"]:
                antes = True
            rel.status(*mostra)
            time.sleep(0.3)
        return p["prontas"], None
    finally:
        MESA.fechar()
        rel.avisar({"nav": None})


# ---------------------------------------------------------------- reserva: Opus-MT
def _frases(t):
    """O Opus-MT traduz uma frase por vez: com duas juntas, ele às vezes esquece a segunda."""
    return [f for f in re.split(r"(?<=[.!?…])[\"”’)]*\s+", t) if re.search(r"\w", f)]


def _pela_reserva(textos, para, rel):
    pasta = recursos.baixar_voz("opus", lambda f, t: rel.status(f, "Traduzindo: " + t[0].lower() + t[1:]), "o tradutor reserva")
    rel.status(None, "Traduzindo: abrindo o tradutor reserva")
    import ctranslate2
    import sentencepiece
    # pelo conteúdo, e não pelo caminho: o sentencepiece não abre pastas com acento (C:\Users\João)
    ler = sentencepiece.SentencePieceProcessor(model_proto=(pasta / "source.spm").read_bytes())
    escrever = sentencepiece.SentencePieceProcessor(model_proto=(pasta / "target.spm").read_bytes())
    motor = ctranslate2.Translator(str(pasta), device="cpu", compute_type="int8", inter_threads=1,
                                   intra_threads=max(1, min(6, (os.cpu_count() or 2) // 2)))
    frases = [(i, f) for i, t in enumerate(textos) for f in _frases(t)]
    partes = [[] for _ in textos]
    rel.inicio_etapa = time.time()
    for k in range(0, len(frases), 24):
        rel.status(k / len(frases), f"Traduzindo: {frases[k][0]} de {len(textos)} falas")
        lote = frases[k:k + 24]
        res = motor.translate_batch([[_RESERVA[para], *ler.encode(f, out_type=str), "</s>"] for _, f in lote], beam_size=4)
        for (i, _), r in zip(lote, res):
            partes[i].append(escrever.decode(r.hypotheses[0]).strip())
    return [" ".join(p) or t for p, t in zip(partes, textos)]


# ---------------------------------------------------------------- os dois juntos
def _igual(a, b):
    return len(a) > 12 and a.strip().lower() == b.strip().lower()


def traduzir(falas, origem, destino, rel):
    """Devolve a lista de textos traduzidos, na ordem das falas."""
    # sem gaguejos, começos abandonados e gírias ("cuz", "gonna"): o tradutor traduz ao pé da letra (tx.para_tradutor)
    textos = [tx.para_tradutor(s["orig"], origem) for s in falas]
    tem = [i for i, t in enumerate(textos) if re.search(r"\w", t)]  # só música ou símbolo: não há o que traduzir
    reserva = origem.split("-")[0] == "en" and destino in _RESERVA
    saida, limite = list(textos), max(3, len(tem) * 0.2)
    prontas, motivo = _pelo_navegador([textos[i] for i in tem], origem, destino, reserva, rel) if tem else ({}, None)
    if not motivo and sum(_igual(textos[tem[n]], t) for n, t in prontas.items()) > limite:
        prontas, motivo = {}, "o navegador devolveu o texto sem traduzir"
    for n, t in prontas.items():
        saida[tem[n]] = t
    if motivo:
        rel.log(f"O tradutor do navegador parou: {motivo}")
        if not reserva:
            raise RuntimeError(f"O tradutor automático não conseguiu traduzir de {tx.IDIOMAS.get(origem, origem)} para {tx.IDIOMAS[destino]} "
                               "neste dispositivo. Escolha outra opção em “Tradução”.")
        faltam = [i for n, i in enumerate(tem) if n not in prontas]
        rel.log(f"Tradutor reserva: Opus-MT, neste dispositivo, para {len(faltam)} falas")
        for i, t in zip(faltam, _pela_reserva([textos[i] for i in faltam], destino, rel)):
            saida[i] = t
    if sum(_igual(textos[i], saida[i]) for i in tem) > limite:  # não grava dublagem no idioma original
        raise RuntimeError("A tradução automática falhou em muitas falas. Escolha outra opção em “Tradução”.")
    return [tx.numeros_por_extenso(t, destino) for t in saida]  # "52,000" vira "cinquenta e dois mil", como a voz fala
