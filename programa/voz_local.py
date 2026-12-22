# -*- coding: utf-8 -*-
"""Vozes que rodam no próprio PC, sem internet depois do primeiro download e com licença que permite uso comercial.

Quatro famílias de vozes, do processamento mais leve ao mais pesado:
- Piper (leve): uma voz por modelo, pequeno e rápido. Só português do Brasil.
- Supertonic 3 (moderado; Supertone Inc., OpenRAIL-M): a mesma voz em mais ou menos passos, que é a troca entre tempo e qualidade.
- Kokoro (moderado; Apache 2.0): um modelo e um "estilo" por voz. Só português do Brasil, aqui.
- Qwen3-TTS (pesado; Apache 2.0): fala gerada aos poucos, como um texto de IA. Precisa de mais memória e tempo.
Kokoro e Piper leem fonemas, que o eSpeak NG escreve em outro processo (fonemas.py, GPL). Detalhes em LICENCAS-VOZES.txt.

Partes do preparo de texto e da geração do Supertonic vêm do exemplo oficial, licença MIT, Copyright (c) 2025 Supertone Inc.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from unicodedata import normalize

import numpy as np

from recursos import PASTA, baixar_voz, tamanho_voz, tem_voz

SR = 44100
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
MOTORES = {  # peso: o quanto a família exige do PC
    "piper": {"nome": "Piper", "peso": "leve"},
    "supertonic": {"nome": "Supertonic", "peso": "moderado"},
    "kokoro": {"nome": "Kokoro", "peso": "moderado"},
    "qwen": {"nome": "Qwen3", "peso": "pesado"},
}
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


def ao_mesmo_tempo(motores=()):
    """Falas gravadas em paralelo, uma por núcleo. Deixa um livre para o resto do PC continuar usável.
    As vozes pesadas ocupam uns 3 GB de memória de uma vez, que deixam de valer para as outras falas."""
    n, livre = nucleos(), _memoria_gb() - 2 - (3.2 if "qwen" in motores else 0)
    return max(1, min(8, n - 1 if n > 2 else n, int(livre / 0.8)))


def cabe(motor):
    """Se a memória do PC dá para essa família (as pesadas pedem uns 8 GB no total)."""
    return motor != "qwen" or _memoria_gb() >= 7.5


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


# vazão das outras famílias em relação ao Supertonic "boa", com várias falas ao mesmo tempo (medido num Ryzen de 12 threads)
_FATOR = {"piper": 4.8, "kokoro": 0.61, "qwen": 0.065}


def chave(motor, nivel=None):
    """Como a velocidade é guardada: o Supertonic por nível, as outras famílias pelo nome."""
    return escolher_nivel(nivel) if motor == "supertonic" else motor


def velocidade(nivel):
    """Segundos de voz gerados por segundo (nivel: um nível do Supertonic ou o nome de outra família).
    Vale a última medida real; sem ela, estima pelo processador."""
    d = _ler_medidas()
    if nivel in d:
        return d[nivel]
    if nivel in _FATOR:
        return velocidade("boa") * _FATOR[nivel]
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
    """Junta frases até o limite de caracteres: cada pedaço é gerado de uma vez."""
    saida = [""]
    for f in re.split(r"(?<=[.!?…。])\s+", texto):
        if saida[-1] and len(saida[-1]) + len(f) > limite:
            saida.append("")
        saida[-1] = (saida[-1] + " " + f).strip()
    return saida


def _reamostrar(a, de):
    """Leva o som para a taxa do programa sem perder agudos: o espectro é estendido com zeros."""
    if de == SR or not len(a):
        return a.astype(np.float32)
    n = int(round(len(a) * SR / de))
    return (np.fft.irfft(np.fft.rfft(a), n) * (n / len(a))).astype(np.float32)


def _ritmo(dur, vaga, acelera):
    """Quanto acelerar para a fala caber na vaga (5% são silêncio nas pontas)."""
    return min(1 + acelera, max(1.0, dur * 0.95 / vaga)) if vaga else 1.0


def _juntar(sons, sr):
    pausa = np.zeros(int(sr * 0.12), np.float32)
    return np.concatenate([p for s in sons for p in (s, pausa)][:-1]) if sons else None


# ---------------------------------------------------------------- fonemas (eSpeak NG, em outro processo)
class _Fonemas:
    def __init__(self):
        self.proc, self.trava = None, threading.Lock()

    def __call__(self, texto, liga=""):
        with self.trava:
            for tent in range(2):
                try:
                    if not self.proc or self.proc.poll() is not None:
                        self.proc = subprocess.Popen([sys.executable, str(Path(__file__).with_name("fonemas.py"))],
                                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                     text=True, encoding="utf-8", creationflags=NO_WINDOW)
                    self.proc.stdin.write(json.dumps({"texto": texto, "liga": liga}, ensure_ascii=False) + "\n")
                    self.proc.stdin.flush()
                    r = json.loads(self.proc.stdout.readline())
                    break
                except (OSError, ValueError) as ex:
                    if self.proc:
                        self.proc.kill()
                    self.proc = None
                    if tent:
                        raise RuntimeError("O leitor de fonemas (eSpeak NG) não respondeu.") from ex
        if "erro" in r:
            raise RuntimeError(r["erro"])
        return r["fonemas"]


fonemas = _Fonemas()


def _texto_limpo(texto):
    t = re.sub(r"[“”«»]", '"', re.sub(r"[‘’´`]", "'", texto))
    t = re.sub(r"\s+", " ", re.sub(r"[_\[\]|/#→←<>\\*]", " ", t)).strip()
    if not re.search(r"\w", t):
        return None
    return t if re.search(r"[.!?;:,…]$", t) else t + "."


# ---------------------------------------------------------------- Kokoro
class Kokoro:
    TAXA = 24000
    # o eSpeak escreve em pares (t^ʃ) o que o Kokoro aprendeu como um símbolo só (ʧ). Tabela do misaki (MIT, hexgrad)
    TROCAS = sorted({"a^ɪ": "I", "a^ʊ": "W", "d^z": "ʣ", "d^ʒ": "ʤ", "e^ɪ": "A", "o^ʊ": "O", "ə^ʊ": "Q",
                     "s^s": "S", "t^s": "ʦ", "t^ʃ": "ʧ", "ɔ^ɪ": "Y"}.items())

    def __init__(self, pasta, threads):
        self.pasta = pasta
        self.vocab = json.loads((pasta / "config.json").read_text(encoding="utf-8"))["vocab"]
        self.sessao = _sessao(pasta / "model.onnx", threads)
        self.estilos, self.trava = {}, threading.Lock()

    def estilo(self, arq):
        with self.trava:
            if arq not in self.estilos:
                self.estilos[arq] = np.fromfile(self.pasta / f"{arq}.bin", dtype=np.float32).reshape(-1, 1, 256)
            return self.estilos[arq]

    def ids(self, texto):
        t = _texto_limpo(texto)
        if t is None:
            return None
        ps = fonemas(t, "^")
        for de, para in self.TROCAS:
            ps = ps.replace(de, para)
        ids = [self.vocab[c] for c in ps.replace("^", "").replace("-", "") if c in self.vocab][:500]
        return ids or None

    def _gerar(self, ids, estilo, ritmo):
        return self.sessao.run(None, {"input_ids": np.array([[0, *ids, 0]], np.int64), "style": estilo[min(len(ids), len(estilo) - 1)],
                                      "speed": np.array([ritmo], np.float32)})[0].ravel()

    def falar(self, texto, voz, idioma, passos=None, vaga=None, acelera=0.0, semente=0, checar=lambda: None):
        """O Kokoro não diz antes quanto a fala vai durar: se passar da vaga, grava de novo, mais rápido."""
        estilo = self.estilo(voz["arquivo"])
        partes = [i for i in (self.ids(p) for p in _pedacos(texto, 200)) if i]
        sons = []
        for ids in partes:
            checar()
            sons.append(self._gerar(ids, estilo, 1.0))
        if not sons:
            return None
        ritmo = _ritmo((sum(map(len, sons)) + len(sons) * 0.12 * self.TAXA) / self.TAXA, vaga, acelera)
        if ritmo > 1.03:
            sons = []
            for ids in partes:
                checar()
                sons.append(self._gerar(ids, estilo, ritmo))
        return _reamostrar(_juntar(sons, self.TAXA), self.TAXA)


# ---------------------------------------------------------------- Piper
class Piper:
    def __init__(self, pasta, arq, threads):
        cfg = json.loads((pasta / f"{arq}.json").read_text(encoding="utf-8"))
        self.mapa, self.taxa, self.ajuste = cfg["phoneme_id_map"], cfg["audio"]["sample_rate"], cfg["inference"]
        self.sessao = _sessao(pasta / f"{arq}.onnx", threads)

    def ids(self, texto):
        t = _texto_limpo(texto)
        if t is None:
            return None
        ids = self.mapa["^"] + self.mapa["_"]
        for c in fonemas(t):
            if c in self.mapa:
                ids += self.mapa[c] + self.mapa["_"]
        return ids + self.mapa["$"]

    def _gerar(self, ids, ritmo):
        a = self.ajuste
        return self.sessao.run(None, {"input": np.array([ids], np.int64), "input_lengths": np.array([len(ids)], np.int64),
                                      "scales": np.array([a["noise_scale"], a["length_scale"] / ritmo, a["noise_w"]], np.float32)})[0].ravel()

    def falar(self, texto, voz, idioma, passos=None, vaga=None, acelera=0.0, semente=0, checar=lambda: None):
        partes = [i for i in (self.ids(p) for p in _pedacos(texto)) if i]
        if not partes:
            return None
        sons = [self._gerar(ids, 1.0) for ids in partes]
        ritmo = _ritmo((sum(map(len, sons)) + len(sons) * 0.12 * self.taxa) / self.taxa, vaga, acelera)
        if ritmo > 1.03:  # gravar de novo custa pouco: é a voz mais leve
            checar()
            sons = [self._gerar(ids, ritmo) for ids in partes]
        return _reamostrar(_juntar(sons, self.taxa), self.taxa)


# ---------------------------------------------------------------- uso pelo programa
_carregado, _trava = {}, threading.RLock()


def pacote(voz):
    """O download de que a voz precisa (as do Piper vêm uma por uma)."""
    return f"piper-{voz['arquivo']}" if voz["motor"] == "piper" else voz["motor"]


def baixada(voz):
    return tem_voz(pacote(voz))


def falta_baixar(voz):
    """Bytes que essa voz ainda precisa baixar (0 se já está no PC)."""
    return tamanho_voz(pacote(voz))


def carregar(voz=None, avisar=None):
    """O motor que fala com essa voz (sem voz, o Supertonic). avisar(fração, texto) acompanha o download da primeira vez."""
    motor = (voz or {}).get("motor", "supertonic")
    chave = pacote(voz) if voz else "supertonic"
    with _trava:
        if chave not in _carregado:
            pasta = baixar_voz(chave, avisar, f"a voz {voz['nome']}" if motor == "piper" else f"as vozes {MOTORES[motor]['nome']}")
            if motor == "supertonic":
                _carregado[chave] = Supertonic(pasta, 1)
            elif motor == "kokoro":
                _carregado[chave] = Kokoro(pasta, 1)
            elif motor == "piper":
                _carregado[chave] = Piper(pasta, voz["arquivo"], 1)
            else:
                from voz_qwen import Qwen  # só carrega se alguém escolher uma voz pesada
                _carregado[chave] = Qwen(pasta, 1)
        return _carregado[chave]

