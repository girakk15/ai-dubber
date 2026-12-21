# -*- coding: utf-8 -*-
"""Vozes que rodam no próprio PC, sem internet depois do primeiro download e com licença que permite uso comercial.

Supertonic 3 (Supertone Inc., OpenRAIL-M): a mesma voz em mais ou menos passos, que é a troca entre tempo e qualidade.
Detalhes e condições em LICENCAS-VOZES.txt.

Partes do preparo de texto e da geração do Supertonic vêm do exemplo oficial, licença MIT, Copyright (c) 2025 Supertone Inc.
"""
import json
import os
import re
import threading
import time
from unicodedata import normalize

import numpy as np

from recursos import PASTA, baixar_voz

SR = 44100
NIVEIS = {  # passos: quantas vezes o Supertonic refina o som
    "rapida": {"nome": "Rápida", "desc": "Voz natural com menos refinamento.", "passos": 4},
    "boa": {"nome": "Boa", "desc": "Equilíbrio entre naturalidade e tempo.", "passos": 8},
    "maxima": {"nome": "Máxima", "desc": "O maior refinamento. Leva cerca do dobro do tempo da Boa.", "passos": 16},
}
_FALA = {"pt-BR": "pt", "en": "en", "es": "es", "fr": "fr", "de": "de", "it": "it", "ja": "ja", "ko": "ko", "ru": "ru", "hi": "hi"}
_MEDIDAS = PASTA / "velocidade.json"


# ---------------------------------------------------------------- o que este PC aguenta
def nucleos():
    n = os.cpu_count() or 2
    return max(1, n // 2) if n > 2 else n


def _memoria_gb():
    if os.name != "nt":
        return 8.0
    import ctypes

    class M(ctypes.Structure):
        _fields_ = [("tam", ctypes.c_ulong), ("uso", ctypes.c_ulong)] + [(c, ctypes.c_ulonglong) for c in "abcdefg"]
    m = M()
    m.tam = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.a / 2 ** 30


def ao_mesmo_tempo():
    """Falas gravadas em paralelo, uma por núcleo. Deixa um livre para o resto do PC continuar usável."""
    n = nucleos()
    return max(1, min(8, n - 1 if n > 2 else n, int((_memoria_gb() - 2) / 0.8)))


_ESTE_PC = f"{os.environ.get('PROCESSOR_IDENTIFIER', '')}/{os.cpu_count()}"  # a pasta pode ser copiada para outro PC


def _ler_medidas():
    try:
        d = json.loads(_MEDIDAS.read_text(encoding="utf-8"))
        return {k: float(v) for k, v in d["medidas"].items() if float(v) > 0} if d["pc"] == _ESTE_PC else {}
    except Exception:
        return {}


_trava_conta = threading.Lock()


def _potencia():
    """Teste de 0,3 s: quantas contas por segundo este processador faz (bilhões). Só enquanto não há medida de verdade."""
    with _trava_conta:
        d = _ler_medidas()
        if "conta" not in d:
            a = np.random.rand(900, 900).astype(np.float32)
            a @ a
            t, n = time.perf_counter(), 0
            while time.perf_counter() - t < 0.3:
                a @ a
                n += 1
            d["conta"] = 2 * 900 ** 3 * n / (time.perf_counter() - t) / 1e9
            _gravar_medidas(d)
        return d["conta"]


def _gravar_medidas(d):
    try:
        _MEDIDAS.parent.mkdir(parents=True, exist_ok=True)
        _MEDIDAS.write_text(json.dumps({"pc": _ESTE_PC, "medidas": d}), encoding="utf-8")
    except OSError:
        pass


def velocidade(nivel):
    """Segundos de voz gerados por segundo. Vale a última medida real; sem ela, estima pelo processador."""
    d = _ler_medidas()
    if nivel in d:
        return d[nivel]
    custo = lambda n: 2.2 + NIVEIS[n]["passos"]  # texto e som final custam perto de 2 passos
    for outro in ("boa", "rapida", "maxima"):
        if outro in d:
            return d[outro] * custo(outro) / custo(nivel)
    base = _potencia() / 325 * 8.5  # medido num Ryzen 5 5600G: 325 bilhões de contas e 8,5x no nível "boa"
    return base * custo("boa") / custo(nivel)


def recomendado():
    """O melhor nível que não faz a pessoa esperar demais neste PC."""
    if _memoria_gb() < 3.5 or velocidade("boa") < 3:
        return "rapida"
    return "maxima" if velocidade("maxima") >= 8 else "boa"


def escolher_nivel(pedido):
    return pedido if pedido in NIVEIS else recomendado()


def anotar(nivel, segundos_de_voz, gasto):
    if segundos_de_voz > 60 and gasto > 0:  # vídeo curtinho não serve de medida
        d = _ler_medidas()
        d[nivel] = round(segundos_de_voz / gasto, 2)
        _gravar_medidas(d)


def lista_niveis():
    rec = recomendado()
    return {"recomendada": rec, "itens": [
        {"id": k, "nome": v["nome"], "desc": v["desc"], "min10": round(10 / velocidade(k), 1)} for k, v in NIVEIS.items()]}


# ---------------------------------------------------------------- Supertonic
def _sessao(arq, threads):
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = threads
    o.inter_op_num_threads = 1
    o.log_severity_level = 3
    return ort.InferenceSession(str(arq), o, providers=["CPUExecutionProvider"])


class Supertonic:
    def __init__(self, pasta, threads):
        self.pasta = pasta
        self.indice = json.loads((pasta / "unicode_indexer.json").read_text(encoding="utf-8"))
        self.dur, self.txt, self.vet, self.som = (_sessao(pasta / f"{n}.onnx", threads) for n in (
            "duration_predictor", "text_encoder", "vector_estimator", "vocoder"))
        self.estilos, self.trava = {}, threading.Lock()

    def estilo(self, arq):
        with self.trava:
            if arq not in self.estilos:
                d = json.loads((self.pasta / f"{arq}.json").read_text(encoding="utf-8"))
                self.estilos[arq] = [np.array(d[k]["data"], np.float32).reshape(d[k]["dims"]) for k in ("style_ttl", "style_dp")]
            return self.estilos[arq]

    def ids(self, texto, idioma):
        t = re.sub(r"[–‑—]", "-", normalize("NFKD", texto))
        t = re.sub(r"[“”]", '"', re.sub(r"[‘’´`]", "'", t))
        t = re.sub(r"\s+", " ", re.sub(r"[_\[\]|/#→←<>\\]", " ", t)).strip()
        t = "".join(c for c in t if ord(c) < len(self.indice) and self.indice[ord(c)] >= 0)
        if not re.search(r"\w", t):
            return None
        if not re.search(r"[.!?;:,'\")…。]$", t):
            t += "."
        return np.array([[self.indice[ord(c)] for c in f"<{idioma}>{t}</{idioma}>"]], np.int64)

    def falar(self, texto, voz, idioma, passos, vaga=None, acelera=0.0, semente=0, checar=lambda: None):
        """Já sabe quanto a fala vai durar antes de gerar: ajusta o ritmo para caber na vaga, sem precisar regravar."""
        ttl, dp = self.estilo(voz["arquivo"])
        partes = []
        for p in _pedacos(texto):
            ids = self.ids(p, _FALA[idioma])
            if ids is not None:
                masc = np.ones((1, 1, ids.shape[1]), np.float32)
                partes.append((ids, masc, float(self.dur.run(None, {"text_ids": ids, "style_dp": dp, "text_mask": masc})[0][0]) / 1.05))
        if not partes:
            return None
        ritmo = 1.0
        if vaga:
            ritmo = min(1 + acelera, max(1.0, sum(d for *_, d in partes) * 0.95 / vaga))  # 5% são silêncio nas pontas
        sorte, sons = np.random.default_rng(semente), []
        for ids, masc, d in partes:
            d /= ritmo
            n = int((d * SR + 3071) // 3072)
            x = sorte.standard_normal((1, 144, n)).astype(np.float32)
            mx = np.ones((1, 1, n), np.float32)
            emb = self.txt.run(None, {"text_ids": ids, "style_ttl": ttl, "text_mask": masc})[0]
            for k in range(passos):
                checar()  # cancelar vale no meio da fala
                x = self.vet.run(None, {"noisy_latent": x, "text_emb": emb, "style_ttl": ttl, "text_mask": masc, "latent_mask": mx,
                                        "current_step": np.array([k], np.float32), "total_step": np.array([passos], np.float32)})[0]
            sons += [self.som.run(None, {"latent": x})[0].ravel()[:int(d * SR)], np.zeros(int(SR * 0.12), np.float32)]
        return np.concatenate(sons[:-1])


def _pedacos(texto, limite=280):
    saida = [""]
    for f in re.split(r"(?<=[.!?…。])\s+", texto):
        if saida[-1] and len(saida[-1]) + len(f) > limite:
            saida.append("")
        saida[-1] = (saida[-1] + " " + f).strip()
    return saida


# ---------------------------------------------------------------- uso pelo programa
_carregado, _trava = {}, threading.RLock()


def carregar(avisar=None):
    """avisar(fração, texto) acompanha o download, que só acontece na primeira vez."""
    with _trava:
        if "motor" not in _carregado:
            _carregado["motor"] = Supertonic(baixar_voz("supertonic", avisar), 1)
        return _carregado["motor"]

