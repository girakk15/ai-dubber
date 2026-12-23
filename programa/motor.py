# -*- coding: utf-8 -*-
"""
Motor do Dublador (sem janela).

dublar(): traduz as falas que vieram da transcrição, grava a voz, encaixa no tempo e salva.
Nada do vídeo é baixado nem tocado aqui.
"""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np

import conversa
import recursos
import texto as tx
import tradutor
import voz_local as vl
import vozes as vz
from lugares import APP_DIR, DADOS, SAIDA_DIR

TEMP_DIR = DADOS / "_temp"
SR = vl.SR            # taxa do áudio dublado

NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # esconde janelas pretas do ffmpeg


# ---------------------------------------------------------------- utilidades
def run_ffmpeg(args, entrada=None):
    cmd = [str(recursos.ffmpeg()), "-hide_banner", "-loglevel", "error", "-y"] + args
    r = subprocess.run(cmd, input=entrada, capture_output=True, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falhou: " + r.stderr.decode(errors="ignore")[-500:])
    return r.stdout


def nome_seguro(txt):
    txt = re.sub(r'[\\/:*?"<>|#%&{}$!\'@`=+]+', "", txt)
    txt = re.sub(r"\s+", " ", txt).strip(" .")
    return (txt or "video")[:60]


def fmt_srt(s):
    h, rem = divmod(int(s), 3600)
    m, sec = divmod(rem, 60)
    ms = min(999, int(round((s - int(s)) * 1000)))
    return f"{h:02}:{m:02}:{sec:02},{ms:03}"


def fmt_dur(seg):
    seg = int(max(0, seg))
    if seg < 60:
        return f"{seg} s"
    m, s = divmod(seg, 60)
    if m < 60:
        return f"{m} min {s:02d} s"
    h, m = divmod(m, 60)
    return f"{h} h {m:02d} min"


class Cancelado(Exception):
    pass


class Revisar(Exception):
    """A IA da tradução achou gente nova falando: a pessoa escolhe as vozes delas antes de gravar. A tradução fica guardada."""


class Relator:
    """Conta o andamento para a tela e avisa o motor quando a pessoa cancela."""

    def __init__(self, avisar):
        self.avisar = avisar  # função(dict) que atualiza o estado mostrado na tela
        self.parar = threading.Event()
        self.apagar = False  # interrompido: não sobra nada, nem a tradução já feita
        self.inicio_etapa = time.time()

    def checar(self):
        if self.parar.is_set():
            raise Cancelado()

    def log(self, msg):
        self.avisar({"log": msg})

    def etapa(self, i, texto):
        self.inicio_etapa = time.time()
        self.avisar({"etapa": i})
        self.status(None, texto)
        self.log(texto)

    def status(self, frac, texto, eta=None):
        self.checar()
        if frac is not None:
            frac = max(0.0, min(1.0, frac))
            if eta is None:
                gasto = time.time() - self.inicio_etapa
                if frac > 0.03 and gasto > 4:
                    eta = gasto / frac - gasto
        self.avisar({"texto": texto, "frac": frac, "eta": fmt_dur(eta) if eta else None})


# ---------------------------------------------------------------- vozes
FOLGA = 0.08         # respiro mínimo entre duas falas (s)
RITMO_MAX = 0.35     # quanto a própria voz pode acelerar antes de o som precisar ser comprimido


def acabamento(a):
    """Tira o silêncio que a voz traz nas pontas e iguala o volume entre as vozes."""
    if a is None or a.size < SR // 20 or not np.isfinite(a).all():
        return None
    j = SR // 100
    e = np.sqrt((a[:len(a) // j * j].reshape(-1, j) ** 2).mean(1))
    som = np.where(e > 0.004)[0]
    if not len(som):
        return None
    a = a[max(0, (som[0] - 3) * j):(som[-1] + 9) * j].copy()  # margem: não come consoante no começo nem no fim
    n = min(len(a) // 2, SR // 80)
    a[:n] *= np.linspace(0, 1, n, dtype=np.float32)
    a[-n:] *= np.linspace(1, 0, n, dtype=np.float32)
    rms = float(np.sqrt((a[np.abs(a) > 0.01] ** 2).mean())) if (np.abs(a) > 0.01).any() else 0
    if rms:
        a *= min(0.13 / rms, 0.97 / float(np.abs(a).max()))
    return a


def _quem_fala(falas, proj):
    """A pessoa de cada fala vem do projeto na hora de gravar: assim vale a correção feita depois da tradução."""
    ids = {p["id"] for p in proj["pessoas"]}
    for s in falas:
        if s.get("pedaco") is not None and s.get("pessoa_ia") in ids:
            s["pessoa"] = s["pessoa_ia"]
        elif s.get("de") and s["de"] <= len(proj["falas"]):
            s["pessoa"] = proj["falas"][s["de"] - 1]["pessoa"]


def _vagas(falas, duracao):
    return [max(0.4, (falas[i + 1]["ini"] if i + 1 < len(falas) else max(duracao, s["fim"])) - s["ini"] - FOLGA)
            for i, s in enumerate(falas)]


def gravar_vozes(falas, elenco, idioma, duracao, nivel, rel):
    """Grava cada fala com a voz da pessoa, no próprio PC. O ritmo já sai ajustado ao tempo de cada fala."""
    vozes = {p: vz.voz_por_id(elenco.get(p), idioma) for p in {s["pessoa"] for s in falas}}
    motores = {v["motor"] for v in vozes.values()}
    if not all(vl.cabe(m) for m in motores):
        raise RuntimeError("Este PC não tem memória para as vozes pesadas. Escolha uma voz leve ou moderada.")
    faladores = {}
    for v in vozes.values():  # cada família baixa uma vez só, na primeira vez em que é usada
        faladores[vl.pacote(v)] = vl.carregar(v, lambda frac, texto: rel.status(frac, texto))
    rel.inicio_etapa = time.time()
    rel.status(0, "Gravando as vozes")
    vagas, passos, ditos = _vagas(falas, duracao), vl.NIVEIS[nivel]["passos"], [tx.para_voz(s["texto"]) for s in falas]
    fazer = [i for i, t in enumerate(ditos) if re.search(r"\w", t)]
    for s in falas:
        s["som"] = None
    falhas, t0 = [], time.time()

    def uma(i):
        voz = vozes[falas[i]["pessoa"]]
        falador = faladores[vl.pacote(voz)]
        for tent in range(2):  # sempre a mesma voz: outra pareceria outra pessoa
            rel.checar()
            try:
                a = acabamento(falador.falar(ditos[i], voz, idioma, passos, vagas[i], RITMO_MAX, i + tent * 100003, rel.checar))
                if a is not None and voz["motor"] == "qwen" and len(a) / SR * 0.95 > vagas[i]:
                    # a voz pesada não sabe falar mais rápido: o som é acelerado depois, sem mudar o tom
                    a = _acelerar(a, min(1 + RITMO_MAX, len(a) / SR * 0.95 / vagas[i]))
                if a is not None:
                    falas[i]["som"] = a
                    return
            except Cancelado:
                raise
            except Exception as ex:
                if tent:
                    falhas.append(f"Fala {i + 1} ficou sem voz: {type(ex).__name__}: {str(ex)[:120]}")

    with ThreadPoolExecutor(max_workers=vl.ao_mesmo_tempo(motores)) as ex:
        futuros = [ex.submit(uma, i) for i in fazer]
        try:
            for n, f in enumerate(as_completed(futuros), 1):
                f.result()
                rel.status(n / len(fazer), f"Gravando as vozes: {n} de {len(fazer)} falas")
        except BaseException:
            ex.shutdown(wait=False, cancel_futures=True)
            raise
    for f in falhas:
        rel.log(f)
    if len(motores) == 1:  # com famílias misturadas, a medida não diria a velocidade de nenhuma
        vl.anotar(vl.chave(next(iter(motores)), nivel), sum(len(s["som"]) for s in falas if s["som"] is not None) / SR, time.time() - t0)
    mudas = sum(falas[i]["som"] is None for i in fazer)
    if mudas > max(2, len(fazer) * 0.1):
        raise RuntimeError(f"Não deu para gravar {mudas} de {len(fazer)} falas. Tente outra voz ou outra qualidade.")
    if mudas:
        rel.avisar({"aviso": f"{'1 fala ficou' if mudas == 1 else f'{mudas} falas ficaram'} sem voz. “Trocar as vozes” grava de novo sem traduzir outra vez."})


# ---------------------------------------------------------------- montagem
def agendar(itens):
    """itens = [(início desejado, duração)]. Devolve [(início, aceleração)].

    Nenhuma fala é cortada: se uma passa do tempo, a próxima espera um pouco e o atraso
    é recuperado aos poucos nas pausas.
    """
    saida, livre_em = [], 0.0
    for i, (ini, dur) in enumerate(itens):
        comeca = max(ini, livre_em)
        atraso = comeca - ini
        teto = 1.1 if atraso < 1 else 1.2 if atraso < 2.5 else 1.35 if atraso < 5 else 1.6
        tempo = 1.0
        if i + 1 < len(itens):
            tempo = min(teto, max(1.0, dur / max(0.2, itens[i + 1][0] - comeca - FOLGA)))
        if tempo < 1.02:
            tempo = 1.0
        saida.append((comeca, tempo))
        livre_em = comeca + dur / tempo + FOLGA
    return saida


def _acelerar(a, tempo):
    if tempo == 1.0:
        return a
    b = run_ffmpeg(["-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"atempo={tempo:.4f}",
                    "-f", "f32le", "-"], a.tobytes())
    return np.frombuffer(b, dtype=np.float32)


def montar_audio(falas, duracao, saida_wav, rel):
    com_som = [s for s in falas if s.get("som") is not None]
    plano = agendar([(s["ini"], len(s["som"]) / SR) for s in com_som])
    with ThreadPoolExecutor(max_workers=4) as ex:
        sons = list(ex.map(lambda p: _acelerar(p[0]["som"], p[1][1]), zip(com_som, plano)))
    fim = max([duracao] + [p[0] + len(a) / SR for p, a in zip(plano, sons)]) + 0.5
    trilha = np.zeros(int(fim * SR) + 1, dtype=np.float32)
    for s, (ini, _), a in zip(com_som, plano, sons):
        k = int(ini * SR)
        trilha[k:k + len(a)] += a
        s["ini"], s["fim"] = ini, ini + len(a) / SR  # a legenda acompanha a voz
        s["som"] = None
    atraso = max([p[0] - s0 for p, s0 in zip(plano, [s["ini0"] for s in com_som])] or [0])
    rel.log(f"Maior atraso de uma fala: {atraso:.1f} s.")
    np.clip(trilha, -1, 1, out=trilha)
    with wave.open(str(saida_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((trilha * 32767).astype(np.int16).tobytes())


def texto_srt(falas, campo="texto"):
    return "".join(f"{i}\n{fmt_srt(s['ini'])} --> {fmt_srt(s['fim'])}\n{s[campo]}\n\n"
                   for i, s in enumerate(falas, 1))


def lista_dublados():
    itens = []
    if SAIDA_DIR.exists():
        for p in SAIDA_DIR.iterdir():
            try:
                tamanhos = [a.stat().st_size for a in p.rglob("*") if a.is_file()] if p.is_dir() else []
                if not tamanhos:
                    continue
                d = json.loads((p / "info.json").read_text(encoding="utf-8"))
                d["pasta"], d["bytes"] = p.name, sum(tamanhos)
                itens.append(d)
            except Exception:
                pass
    itens.sort(key=lambda d: d.get("criado", ""), reverse=True)
    return itens


def para_lixeira(pasta):
    """Manda a pasta para a Lixeira do Windows, de onde dá para restaurar."""
    if os.name != "nt":
        return shutil.rmtree(pasta)
    import ctypes
    from ctypes import wintypes

    class Op(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", wintypes.WORD), ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", wintypes.LPVOID),
                    ("lpszProgressTitle", wintypes.LPCWSTR)]
    # apagar (3), com volta (0x40), sem perguntas nem janelas (0x10 | 0x4 | 0x400)
    op = Op(None, 3, str(Path(pasta).resolve()) + "\0", None, 0x40 | 0x10 | 0x4 | 0x400, False, None, None)
    erro = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if erro or op.fAnyOperationsAborted or Path(pasta).exists():
        raise ValueError(f"Não consegui apagar “{Path(pasta).name}”. Feche o que estiver usando esse vídeo e tente de novo.")


# ---------------------------------------------------------------- dublar
def nome_do_idioma(codigo):
    return tx.IDIOMAS.get(codigo) or tx.IDIOMAS.get(codigo.split("-")[0]) or codigo


def pasta_do(proj, idioma):
    return SAIDA_DIR / (f"{nome_seguro(proj['titulo'])} - {proj['id']}" + ("" if idioma == "pt-BR" else f" - {idioma}"))


def dublar(proj, op, rel, pedir_traducao):
    """op: destino, tradutor, elenco {pessoa: voz}, nivel (qualidade da voz), ate (no plano grátis, dubla só até aí, em segundos)."""
    t0, idioma, ate = time.time(), op["destino"], op.get("ate")
    if proj["origem"].split("-")[0] == idioma.split("-")[0]:
        raise RuntimeError(f"O vídeo já está em {tx.IDIOMAS[idioma]}. Escolha outro idioma para a dublagem.")
    pasta = pasta_do(proj, idioma)
    tmp = TEMP_DIR / time.strftime("%Y%m%d_%H%M%S")
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        prontas = proj.setdefault("traducoes", {})
        chave = (idioma, op["tradutor"], ate)
        fonte = dict(proj, falas=[s for s in proj["falas"] if s["ini"] < ate]) if ate else proj
        if chave not in prontas:  # trocar só as vozes não traduz de novo
            rel.etapa(1, "Traduzindo")
            if op["tradutor"] == "claude":
                prontas[chave] = pedir_traducao(fonte, idioma, rel)
            else:
                textos = tradutor.traduzir(fonte["falas"], proj["origem"], idioma, rel)
                prontas[chave] = [dict(s, texto=t, de=n, ate=n) for n, (s, t) in enumerate(zip(fonte["falas"], textos), 1)]
        if op.get("varias") and chave not in proj.setdefault("quem_ia_feito", []):  # a IA disse quem fala: vale uma vez
            proj["quem_ia_feito"].append(chave)
            novas = conversa.aplicar_ia(proj, prontas[chave], proj.get("pessoas_ia"))
            if novas - set(op["elenco"]):
                n = len(proj["pessoas"])
                raise Revisar(f"A sua IA achou {n} pessoas falando. Confira quem fala e escolha a voz de cada uma: a tradução já está pronta.")
        falas = [dict(s, ini0=s["ini"]) for s in prontas[chave]]
        _quem_fala(falas, proj)

        supertonic = any(vz.voz_por_id(v, idioma)["motor"] == "supertonic" for v in op["elenco"].values())  # a qualidade só vale para elas
        rel.etapa(2, "Preparando as vozes" + (f" (qualidade {vl.NIVEIS[op['nivel']]['nome']})" if supertonic else ""))
        duracao = min(proj["duracao"], ate) if ate else proj["duracao"]  # a faixa grátis acaba com a última fala
        gravar_vozes(falas, op["elenco"], idioma, duracao, op["nivel"], rel)
        rel.etapa(3, "Encaixando cada fala no tempo")
        wav = tmp / "dublagem.wav"
        montar_audio(falas, duracao, wav, rel)

        # tudo é feito na pasta temporária e só vai para “Meus vídeos” completo: parar no meio não deixa restos
        # nem estraga uma dublagem anterior do mesmo vídeo
        pronta = tmp / "pronta"
        pronta.mkdir()
        (pronta / "legenda.srt").write_text(texto_srt(falas), encoding="utf-8")
        (pronta / "original.srt").write_text(texto_srt(proj["falas"], "orig"), encoding="utf-8")  # o roteiro mostra também o texto do vídeo
        rel.status(None, "Salvando a faixa dublada")
        run_ffmpeg(["-i", str(wav), "-c:a", "aac", "-b:a", "96k", str(pronta / "dublagem.m4a")])
        usadas = {s["pessoa"] for s in falas}
        (pronta / "info.json").write_text(json.dumps({
            "id": proj["id"], "titulo": proj["titulo"], "canal": proj["canal"], "url": proj["url"], "duracao": proj["duracao"], "ate": ate, "idioma": tx.IDIOMAS[idioma],
            "origem": nome_do_idioma(proj["origem"]),
            "vozes": list(dict.fromkeys(vz.voz_por_id(op["elenco"].get(p), idioma)["nome"] for p in sorted(usadas))),
            "criado": time.strftime("%Y-%m-%d %H:%M"),
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        rel.checar()
        pasta.mkdir(parents=True, exist_ok=True)
        for nome in ("legenda.srt", "original.srt", "dublagem.m4a", "info.json"):
            os.replace(pronta / nome, pasta / nome)
        res = {"pasta": str(pasta), "player": pasta.name}
        res["tempo"], res["ate"] = fmt_dur(time.time() - t0), ate
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
