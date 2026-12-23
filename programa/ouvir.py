# -*- coding: utf-8 -*-
"""Quem fala em cada momento, pelo som do vídeo: só com "uma voz para cada pessoa" ligada.

Baixa só o áudio original (não as dublagens automáticas do YouTube), na menor qualidade, que basta para reconhecer vozes,
e apaga depois. A legenda diz onde há fala; em cada pedaço de 1,5 s dali sai a "impressão digital" da voz (CAM++) e o tom
dela. As impressões parecidas viram uma pessoa (agrupamento espectral, que também acha quantas são), e cada palavra da
legenda fica com a pessoa das janelas que a cobrem, pelo caminho mais provável (Viterbi). Medido num corte do Joe Rogan
com três pessoas: as perguntas e as respostas saem com as vozes certas, linha a linha. Leva uns 20 s para 15 minutos.
"""
import math
import shutil
import time

import numpy as np

import atualizador
import motor
import recursos

TAXA = 16000
JANELA, PASSO, CURTA = 1.5, 0.75, 0.6  # segundos
JUNTA = 0.55   # duas pessoas com impressões médias mais parecidas que isto são a mesma
MAX = 6
AMOSTRA = 2000  # janelas agrupadas de verdade, no máximo (uns 25 minutos de fala)
_TROCA = math.log(0.03)        # o quanto custa mudar de pessoa entre duas palavras do mesmo trecho
_TROCA_ENTRE = math.log(0.6)   # e de um trecho para o outro (fim de frase, marca da legenda, pausa)
_FORCA = 6.0                   # o quanto pesa, por palavra, a voz parecer mais com uma pessoa que com outra


class SemSom(RuntimeError):
    pass


# ---------------------------------------------------------------- o áudio
def _escolher(ctx):
    """Só áudio, da faixa original (o YouTube oferece dublagens automáticas em outros idiomas), a menor."""
    fs = [f for f in ctx.get("formats") or [] if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")
          and str(f.get("protocol") or "").startswith("http")]
    if not fs:
        return
    yield min(fs, key=lambda f: (-(f.get("language_preference") or 0), f.get("abr") or f.get("tbr") or 999))


def baixar(url, pasta, rel, texto="Ouvindo quem fala: baixando o som do vídeo"):
    def progresso(d):
        rel.checar()
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        if d.get("status") == "downloading" and total:
            rel.status(min(1.0, d.get("downloaded_bytes", 0) / total), texto)
    op = {"quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True, "format": _escolher,
          "outtmpl": str(pasta / "som.%(ext)s"), "progress_hooks": [progresso], "overwrites": True}
    # o YouTube às vezes recusa o download (erro 403) e aceita logo depois com um endereço novo: até 3 vezes, a última
    # com o yt-dlp mais novo
    for vez in range(3):
        try:
            with atualizador.yt_dlp().YoutubeDL(op) as ydl:
                ydl.extract_info(url, download=True)
            arq = next((a for a in pasta.glob("som.*") if not a.name.endswith((".part", ".ytdl"))), None)
            if arq:
                return arq
        except Exception as ex:
            rel.checar()
            rel.log(f"Som do vídeo, tentativa {vez + 1}: {type(ex).__name__}: {str(ex)[:160]}")
        if vez == 1:
            rel.status(None, "Atualizando a leitura do YouTube")
            atualizador.socorro()
        time.sleep(1.5)
    raise SemSom("o YouTube não entregou o som do vídeo")


def _ler(arq):
    b = motor.run_ffmpeg(["-i", str(arq), "-vn", "-ac", "1", "-ar", str(TAXA), "-f", "f32le", "-"])
    return np.frombuffer(b, np.float32)


# ---------------------------------------------------------------- impressões e tom
def unidades(palavras, trocas):
    """Os trechos que quase sempre são de uma pessoa só: termina no fim de frase, numa marca de troca da legenda ou
    numa pausa. Devolve [(primeira palavra, última + 1)]. Uma janela nunca passa de um trecho para outro: assim o
    “No.” rápido de quem responde não se mistura com a pergunta."""
    marcas = sorted(t for t, _ in trocas or [])
    corte, k = set(), 0
    for i in range(1, len(palavras)):
        while k < len(marcas) and marcas[k] <= palavras[i][0] + 0.05:
            if marcas[k] > palavras[i - 1][0]:
                corte.add(i)
            k += 1
        w = palavras[i - 1][2].rstrip("\"'”’)")
        if w.endswith((".", "?", "!", "…")) or palavras[i][0] - palavras[i - 1][1] > 0.3:
            corte.add(i)
    pontos = [0] + sorted(corte) + [len(palavras)]
    return [(a, b) for a, b in zip(pontos, pontos[1:]) if b > a]


def _janelas(palavras, unis, fim_audio):
    """Janelas de 1,5 s que andam 0,75 s dentro de cada trecho. Devolve [(início, fim, trecho)]."""
    jan = []
    for u, (i0, i1) in enumerate(unis):
        a, b = max(0.0, palavras[i0][0]), min(fim_audio, max(palavras[i1 - 1][1], palavras[i1 - 1][0] + 0.1))
        if b - a < JANELA + 0.2:
            meio, d = (a + b) / 2, max(0.5, b - a) / 2
            jan.append((max(0.0, meio - d), min(fim_audio, meio + d), u))
            continue
        t = a
        while t + JANELA <= b + 0.2:
            jan.append((t, min(b, t + JANELA), u))
            t += PASSO
        if b - jan[-1][1] > 0.3:
            jan.append((max(a, b - JANELA), b, u))
    return jan


def _tom(x):
    """O tom da voz (Hz) num pedaço, pelo YIN em quadros de 25 ms; None se não há voz."""
    w, lo, hi, passo = 400, TAXA // 400, TAXA // 60, 320  # quadro de 25 ms; de 60 a 400 Hz
    q = w + hi
    if len(x) < q:
        return None
    n = 1 + (len(x) - q) // passo
    fr = np.lib.stride_tricks.as_strided(x, (n, q), (x.strides[0] * passo, x.strides[0])).astype(np.float64)
    energia = (fr[:, :w] ** 2).mean(1)
    fr = fr[energia > max(1e-6, np.median(energia) * 0.3)]
    if not len(fr):
        return None
    # diferença d(τ) = Σ (x[j] − x[j+τ])², j de 0 a w, pela correlação cruzada (FFT)
    tam = 1 << int(np.ceil(np.log2(q + w)))
    cruz = np.fft.irfft(np.fft.rfft(fr, tam) * np.conj(np.fft.rfft(fr[:, :w], tam)), tam)[:, :hi + 1]
    quad = np.cumsum(np.pad(fr ** 2, ((0, 0), (1, 0))), 1)
    e0 = quad[:, w][:, None]
    tau = np.arange(hi + 1)
    et = quad[:, tau + w] - quad[:, tau]
    d = np.maximum(e0 + et - 2 * cruz, 0)
    d[:, 0] = 0
    cmnd = d[:, 1:] * tau[1:] / np.maximum(np.cumsum(d[:, 1:], 1), 1e-12)  # cmnd[:, k] é τ = k + 1
    f0 = []
    for c in cmnd:
        abaixo = np.nonzero(c[lo - 1:] < 0.15)[0]
        if len(abaixo):
            k = lo - 1 + abaixo[0]
            while k + 1 < len(c) and c[k + 1] < c[k]:  # desce até o fundo do vale
                k += 1
        else:
            k = lo - 1 + int(np.argmin(c[lo - 1:]))
            if c[k] > 0.35:
                continue  # sem voz
        f0.append(TAXA / (k + 1))
    return float(np.median(f0)) if len(f0) >= 3 else None


def analisar(proj, pasta, rel):
    """Baixa o som e tira as impressões de cada janela. Guarda em proj["som"] (só na memória, nada vai para o disco)."""
    url = proj["url"]
    pasta.mkdir(parents=True, exist_ok=True)
    try:
        rel.status(None, "Ouvindo quem fala: baixando o som do vídeo")
        arq = baixar(url, pasta, rel)
        rel.checar()
        rel.status(None, "Ouvindo quem fala")
        audio = _ler(arq)
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    if len(audio) < TAXA * 2:
        raise SemSom("o som do vídeo veio vazio")
    import sherpa_onnx as so
    modelo = recursos.obter("falantes") / "model.onnx"
    ext = so.SpeakerEmbeddingExtractor(so.SpeakerEmbeddingExtractorConfig(
        model=str(modelo), num_threads=max(1, min(8, (__import__("os").cpu_count() or 2) - 1))))
    unis = unidades(proj["palavras"], proj.get("trocas"))
    jan = _janelas(proj["palavras"], unis, len(audio) / TAXA)
    emb, tons, t0 = [], [], time.time()
    for k, (a, b, _) in enumerate(jan):
        if k % 40 == 0:
            rel.checar()
            rel.status(k / len(jan), "Ouvindo quem fala")
        x = audio[int(a * TAXA):int(b * TAXA)]
        s = ext.create_stream()
        s.accept_waveform(TAXA, x)
        s.input_finished()
        emb.append(ext.compute(s))
        tons.append(_tom(x))
    e = np.array(emb, np.float32)
    e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
    proj["som"] = {"jan": np.array([j[:2] for j in jan], np.float32), "uni_jan": np.array([j[2] for j in jan]), "unis": unis, "emb": e,
                   "tom": np.array([t if t else np.nan for t in tons], np.float32)}
    rel.log(f"Som ouvido: {len(jan)} janelas em {time.time() - t0:.0f} s.")


# ---------------------------------------------------------------- quem é quem
def _kmedias(x, k):
    c = [x[np.argmax(np.linalg.norm(x - x.mean(0), axis=1))]]
    while len(c) < k:
        d = np.min([np.linalg.norm(x - ci, axis=1) for ci in c], axis=0)
        c.append(x[np.argmax(d)])
    c = np.array(c)
    r = np.zeros(len(x), int)
    for _ in range(60):
        r = np.argmin(((x[:, None] - c[None]) ** 2).sum(-1), 1)
        novo = np.array([x[r == j].mean(0) if (r == j).any() else c[j] for j in range(k)])
        if np.allclose(novo, c):
            break
        c = novo
    return r


def _centros(e, r, k):
    c = np.array([e[r == j].mean(0) if (r == j).any() else np.zeros(e.shape[1]) for j in range(k)])
    return c / np.maximum(np.linalg.norm(c, axis=1, keepdims=True), 1e-9)


def agrupar(som, n=None, conhecidas=None, janela=0.62, mesma=0.6):
    """O número da pessoa de cada janela e quantas são. n: quantas, quando quem usa disse; None = acha pelo som.
    conhecidas: impressões de vozes já ouvidas em outros vídeos (conhecidas.py). Quem fala pouco some dentro da voz de
    outra pessoa no agrupamento; se as janelas dela batem com alguém conhecido, ela volta a ser uma pessoa."""
    todas = som["emb"]
    if len(todas) < 4:
        return np.zeros(len(todas), int), 1
    # vídeo longo: agrupa uma amostra espalhada pelo vídeo (a conta cresce com o cubo do número de janelas) e as outras
    # janelas ficam com a pessoa de voz mais parecida
    amostra = np.unique(np.linspace(0, len(todas) - 1, min(len(todas), AMOSTRA)).round().astype(int))
    r, k = _agrupar(todas[amostra], n)
    if len(amostra) < len(todas):
        r = np.argmax(todas @ _centros(todas[amostra], r, k).T, 1)
    if not n and conhecidas is not None and len(conhecidas):
        for voz in conhecidas:
            if k >= MAX or (_centros(todas, r, k) @ voz).max() >= mesma:
                continue  # já tem uma pessoa com essa voz
            perto = (todas @ voz) >= janela
            if perto.sum() >= 4:
                r = np.where(perto, k, r)
                k += 1
        usados = sorted(set(r.tolist()))
        r = np.array([usados.index(q) for q in r])
        k = len(usados)
    return r, k


def _agrupar(e, n):
    total = len(e)
    s = e @ e.T
    viz = max(2, min(total - 1, int(0.15 * total)))  # cada janela liga só às mais parecidas com ela
    a = np.zeros_like(s)
    ordem = np.argsort(-s, 1)[:, :viz]
    a[np.arange(total)[:, None], ordem] = 1
    a = (a + a.T) / 2
    d = a.sum(1)
    lap = np.eye(total) - a / np.sqrt(np.outer(d, d))
    w, v = np.linalg.eigh(lap)
    if n:
        k = max(1, min(MAX, n, total))
    else:
        k = int(np.argmax(np.diff(w[:MAX + 1])[1:]) + 2)  # o maior salto entre os autovalores
    if k == 1:
        return np.zeros(total, int), 1
    x = v[:, :k] / np.maximum(np.linalg.norm(v[:, :k], axis=1, keepdims=True), 1e-9)
    r = _kmedias(x, k)
    if not n:
        # pessoas com vozes muito parecidas são a mesma; e quem tem quase nenhuma janela é ruído (riso, música)
        while k > 1:
            c = _centros(e, r, k)
            sim = c @ c.T - 2 * np.eye(k)
            i, j = np.unravel_index(np.argmax(sim), sim.shape)
            conta = np.bincount(r, minlength=k)
            pouca = np.argmin(conta)
            if sim[i, j] > JUNTA:
                r[r == j] = i
            elif conta[pouca] < max(4, 0.02 * total):
                outro = max((q for q in range(k) if q != pouca), key=lambda q: c[pouca] @ c[q])
                r[r == pouca] = outro
            else:
                break
            usados = sorted(set(r))
            r = np.array([usados.index(q) for q in r])
            k = len(usados)
    return r, k


def por_palavra(palavras, som, r, k):
    """A pessoa de cada palavra: a das janelas que cobrem o meio dela, com custo para trocar de pessoa (Viterbi)."""
    jan, uj = som["jan"], som["uni_jan"]
    meios = jan.mean(1)
    # o quanto cada janela parece com a voz de cada pessoa: um "No." de 0,4 s já diz de quem é
    sim = som["emb"] @ _centros(som["emb"], r, k).T
    pontos = np.full((len(palavras), k), 0.0)
    comeca = np.zeros(len(palavras), bool)
    for u, (i0, i1) in enumerate(som["unis"]):
        comeca[i0] = True
        suas = np.nonzero(uj == u)[0]
        for i in range(i0, i1):
            m = (palavras[i][0] + palavras[i][1]) / 2
            cobre = [j for j in suas if jan[j, 0] <= m <= jan[j, 1]] or \
                    ([min(suas, key=lambda j: abs(meios[j] - m))] if len(suas) else [])
            if cobre:  # a janela vale mais quanto mais perto do centro dela estiver a palavra
                peso = np.array([1.0 / (1.0 + abs(meios[j] - m)) for j in cobre])
                pontos[i] = _FORCA * (peso @ sim[cobre]) / peso.sum()
    melhor, volta = pontos[0].copy(), []
    dentro = np.where(np.eye(k, dtype=bool), 0.0, _TROCA)
    entre = np.where(np.eye(k, dtype=bool), 0.0, _TROCA_ENTRE)
    for i in range(1, len(palavras)):
        cand = melhor[:, None] + (entre if comeca[i] else dentro)
        de = np.argmax(cand, 0)
        melhor = cand[de, np.arange(k)] + pontos[i]
        volta.append(de)
    s = int(np.argmax(melhor))
    caminho = [s]
    for de in reversed(volta):
        s = int(de[s])
        caminho.append(s)
    return caminho[::-1]


def tons(som, r, k):
    """O tom típico de cada pessoa (Hz), ou None."""
    saida = {}
    for j in range(k):
        t = som["tom"][(r == j) & ~np.isnan(som["tom"])]
        saida[j] = float(np.median(t)) if len(t) >= 3 else None
    return saida
