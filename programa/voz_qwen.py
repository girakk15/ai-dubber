# -*- coding: utf-8 -*-
"""Vozes pesadas: Qwen3-TTS 0.6B CustomVoice (Qwen/Alibaba, Apache 2.0), em ONNX para o processador.

A fala sai aos poucos, 12,5 pedaços de som por segundo, cada um decidido olhando para os anteriores, como um texto de IA.
Por isso é a voz mais lenta e a que mais usa memória. A montagem da entrada e o sorteio seguem o código oficial
(qwen-tts 0.1.1, Apache 2.0); os modelos em ONNX são a exportação de NeuralCodecs (Apache 2.0).
"""
import json
import re
import threading
import unicodedata
from functools import lru_cache

import numpy as np

TAXA = 24000
_IDIOMA = {"pt-BR": "portuguese", "en": "english", "es": "spanish", "fr": "french", "de": "german", "it": "italian",
           "ja": "japanese", "ko": "korean", "ru": "russian", "zh": "chinese"}
IDIOMAS = set(_IDIOMA)
TEMPERATURA = 0.5  # o original sorteia com 0,9; com 0,5 o português sai bem mais limpo (erro medido de 18% para 6%)


# ---------------------------------------------------------------- texto em números (BPE de bytes, o do Qwen2)
def _bytes_para_letras():
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, map(chr, cs)))


_L, _NLN = r"[^\W\d_]", r"(?:[^\w\r\n]|_)"  # letra; nem letra nem número
_PRE = re.compile(rf"(?i:'s|'t|'re|'ve|'m|'ll|'d)|{_NLN}?{_L}+|\d| ?(?:[^\s\w]|_)+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+")


class Tokenizador:
    def __init__(self, pasta):
        self.vocab = json.loads((pasta / "vocab.json").read_text(encoding="utf-8"))
        linhas = (pasta / "merges.txt").read_text(encoding="utf-8").splitlines()
        self.ordem = {tuple(l.split(" ")): i for i, l in enumerate(x for x in linhas if x and not x.startswith("#version"))}
        self.letra = _bytes_para_letras()
        self._bpe = lru_cache(maxsize=20000)(self._bpe_sem_cache)

    def _bpe_sem_cache(self, palavra):
        partes = list(palavra)
        while len(partes) > 1:
            pares = [(self.ordem.get(p, 1 << 30), i) for i, p in enumerate(zip(partes, partes[1:]))]
            r, i = min(pares)
            if r == 1 << 30:
                break
            a, b = partes[i], partes[i + 1]
            novo, k = [], 0
            while k < len(partes):  # junta todas as ocorrências do par, da esquerda para a direita
                if k < len(partes) - 1 and partes[k] == a and partes[k + 1] == b:
                    novo.append(a + b)
                    k += 2
                else:
                    novo.append(partes[k])
                    k += 1
            partes = novo
        return tuple(partes)

    def __call__(self, texto):
        ids = []
        for p in _PRE.findall(unicodedata.normalize("NFC", texto)):
            for t in self._bpe("".join(self.letra[b] for b in p.encode("utf-8"))):
                ids.append(self.vocab[t])
        return ids


# ---------------------------------------------------------------- geração
def _sessao(arq, threads):
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = threads
    o.inter_op_num_threads = 1
    o.log_severity_level = 3
    return ort.InferenceSession(str(arq), o, providers=["CPUExecutionProvider"])


def _sortear(logits, sorte, temperatura, top_k=50):
    logits = logits / temperatura
    corte = np.partition(logits, -top_k)[-top_k]
    logits = np.where(logits < corte, -np.inf, logits)
    p = np.exp(logits - logits.max())
    p /= p.sum()
    return int(sorte.choice(len(p), p=p))


class Qwen:
    def __init__(self, pasta, threads):
        self.cfg = json.loads((pasta / "config.json").read_text(encoding="utf-8"))
        self.t = self.cfg["talker_config"]
        self.tok = Tokenizador(pasta)
        self.txt, self.cod, self.pred, self.fala, self.som = (_sessao(pasta / f"{n}.onnx", threads) for n in (
            "text_embed", "codec_embed", "code_predictor", "talker", "vocoder"))
        self.camadas = self.t["num_hidden_layers"]
        self.kv = (self.t["num_key_value_heads"], self.t["head_dim"])
        c = self.cfg
        self.bos, self.eos, self.pad = np.split(self._texto([c["tts_bos_token_id"], c["tts_eos_token_id"], c["tts_pad_token_id"]]), 3, axis=1)
        self.temperatura = TEMPERATURA
        self.trava = threading.Lock()

    def _texto(self, ids):
        return self.txt.run(None, {"text_ids": np.array([ids], np.int64)})[0]

    def _codec(self, ids):
        return self.cod.run(None, {"codec_ids": np.array([ids], np.int64)})[0]

    def _entrada(self, texto, falante, idioma):
        """A entrada montada como no qwen-tts: papel, prefixo de som (idioma e falante), a primeira palavra; o resto vem a cada passo."""
        c, t = self.cfg, self.t
        ids = [c["im_start_token_id"], *self.tok("assistant\n" + texto), c["im_end_token_id"], *self.tok("\n"),
               c["im_start_token_id"], *self.tok("assistant\n")]
        lingua = t["codec_language_id"][_IDIOMA[idioma]]
        prefixo = self._codec([t["codec_think_id"], t["codec_think_bos_id"], lingua, t["codec_think_eos_id"],
                               t["spk_id"][falante], t["codec_pad_id"], t["codec_bos_id"]])
        n = prefixo.shape[1]
        meio = np.concatenate([np.repeat(self.pad, n - 2, axis=1), self.bos], axis=1) + prefixo[:, :-1]
        inicio = np.concatenate([self._texto(ids[:3]), meio, self._texto(ids[3:4]) + prefixo[:, -1:]], axis=1)
        resto = np.concatenate([self._texto(ids[4:-5]), self.eos], axis=1) if len(ids) > 9 else self.eos
        return inicio.astype(np.float32), resto[0].astype(np.float32)

    def _passo(self, emb, cache, usado):
        n = emb.shape[1]
        ent = {"inputs_embeds": emb, "seqlens_k": np.array([usado + n - 1], np.int32), "total_sequence_length": np.array(usado + n, np.int32)}
        for i in range(self.camadas):
            ent[f"past_key_values.{i}.key"], ent[f"past_key_values.{i}.value"] = cache[i]
        r = self.fala.run(None, ent)
        return r[0][0, -1], r[1][0, -1], [(r[2 + 2 * i], r[3 + 2 * i]) for i in range(self.camadas)]

    def gerar(self, texto, falante, idioma, sorte, checar=lambda: None):
        t = self.t
        inicio, resto = self._entrada(texto, falante, idioma)
        maximo = int(12.5 * max(4.0, len(texto) / 5))  # trava de segurança: ninguém fala mais devagar que 5 letras por segundo
        vazio = np.zeros((1, *self.kv[:1], 0, self.kv[1]), np.float32)
        cache = [(vazio, vazio)] * self.camadas
        logits, oculto, cache = self._passo(inicio, cache, 0)
        usado = inicio.shape[1]
        proibidos = [i for i in range(t["vocab_size"] - 1024, t["vocab_size"]) if i != t["codec_eos_token_id"]]
        ditos, quadros = [], []
        for passo in range(maximo):
            checar()
            l = logits.astype(np.float64)
            if ditos:  # penalidade de repetição 1,05, como no original
                u = np.array(sorted(set(ditos)))
                l[u] = np.where(l[u] > 0, l[u] / 1.05, l[u] * 1.05)
            l[proibidos] = -np.inf
            if passo < 2:
                l[t["codec_eos_token_id"]] = -np.inf
            primeiro = _sortear(l, sorte, self.temperatura)
            if primeiro == t["codec_eos_token_id"]:
                break
            ditos.append(primeiro)
            r = self.pred.run(None, {
                "talker_hidden": oculto[None].astype(np.float32), "first_code": np.array([[primeiro]], np.int64),
                "text_embed": (resto[passo] if passo < len(resto) else self.pad[0, 0])[None],
                "do_sample": np.array([True]), "temperature": np.array([self.temperatura], np.float32), "top_k": np.array([50], np.int64),
                "top_p": np.array([1.0], np.float32), "uniforms": sorte.random((1, 15)).astype(np.float32)})
            quadros.append(r[0][0])
            logits, oculto, cache = self._passo(r[1].astype(np.float32), cache, usado)
            usado += 1
        if not quadros:
            return None
        return self.som.run(None, {"audio_codes": np.array([quadros], np.int64)})[0].ravel()

    def falar(self, texto, voz, idioma, passos=None, vaga=None, acelera=0.0, semente=0, checar=lambda: None):
        from voz_local import _juntar, _pedacos, _reamostrar
        sorte, sons = np.random.default_rng(semente), []
        for p in _pedacos(texto, 220):
            if re.search(r"\w", p):
                a = self.gerar(p, voz["arquivo"], idioma, sorte, checar)
                if a is not None:
                    sons.append(a)
        return _reamostrar(_juntar(sons, TAXA), TAXA) if sons else None
