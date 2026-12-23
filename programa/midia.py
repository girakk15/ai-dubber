# -*- coding: utf-8 -*-
"""Acompanha o vídeo que está tocando no navegador e entrega a dublagem em pedaços.

Quem diz o que está tocando é o Windows (midia.ps1), com qualquer navegador. Ele não enxerga vídeo mudo: por isso, para
quem quer ouvir só a voz, quem cala o navegador é o silencio.py, pelo volume do Windows. A extensão (pasta extensao), obrigatória, conta o que a página aberta pelo botão está fazendo, e vale mais.
"""
import json
import os
import subprocess
import threading
import time
from pathlib import Path

import motor

PEDACO = 20          # segundos de vídeo em cada pedaço de áudio
TAXA = motor.SR
VELHA = 1.5          # segundos sem leitura nova: daí em diante não dá para saber se o vídeo continua tocando
CALADA = 3           # segundos sem notícia da aba com o vídeo tocando: ela travou
FUNDO_VOLUME = 0.8   # a música e os efeitos do vídeo, sem a voz original, um pouco abaixo do volume deles
TRAVOU = 6           # segundos sem leitura nova: o leitor travou e é ligado de novo


class Ouvinte:
    """Um só leitor do Windows para todas as telas; liga quando alguém olha e desliga sozinho."""

    def __init__(self):
        self.cond = threading.Condition()
        self.telas = 0
        self.dados, self.hora, self.versao, self.erro = [], 0.0, 0, None
        self.proc, self.ligado = None, 0.0
        self.aba, self.antiga, self.extensao = None, None, False  # o que a extensão contou
        self.pulo = None  # (aba, ponto, quando): a tela pediu para o vídeo ir a este ponto; vai na resposta ao próximo aviso da extensão

    def _ler(self, proc):
        for linha in proc.stdout:
            try:
                lista = json.loads(linha.decode("utf-8"))["sessoes"]
            except (ValueError, KeyError):
                continue
            with self.cond:
                self.dados, self.hora, self.erro = lista or [], time.monotonic(), None
                self.versao += 1
                self.cond.notify_all()
        with self.cond:
            if self.proc is proc:
                self.proc = None
                self.erro = "O Windows não informou o que está tocando."
                self.versao += 1
                self.cond.notify_all()

    def _ligar(self):
        ps = Path(__file__).resolve().with_name("midia.ps1")
        self.proc = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(ps),
                                      "-Pai", str(os.getpid())],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     creationflags=motor.NO_WINDOW)
        self.ligado = time.monotonic()
        threading.Thread(target=self._ler, args=(self.proc,), daemon=True).start()

    def entrar(self):
        with self.cond:
            self.telas += 1
            if not self.proc:
                self._ligar()

    def sair(self):
        with self.cond:
            self.telas -= 1
            if not self.telas and self.proc:
                proc, self.proc = self.proc, None
                proc.kill()

    def pausar(self, dur):
        """Pausa, como a tecla de mídia do teclado, o vídeo desta duração que ficou tocando em outra aba."""
        with self.cond:
            if self.proc and dur > 0:
                try:
                    self.proc.stdin.write(f"{dur:.3f}\n".encode())
                    self.proc.stdin.flush()
                except OSError:
                    pass  # o leitor acabou de fechar

    def nova_aba(self):
        """Uma página nova vai abrir: o que a anterior ainda disser não vale mais."""
        with self.cond:
            if self.aba:
                self.antiga = self.aba["aba"]
            self.aba = None
            self.extensao = False  # se ela ainda existe, vai falar da página nova; se foi removida, a tela percebe
            self.versao += 1
            self.cond.notify_all()

    def receber(self, d):
        """Aviso da extensão. Os avisos podem chegar fora de ordem: vale o mais novo. Devolve o ponto para onde o vídeo deve ir, se a tela pediu."""
        with self.cond:
            self.extensao = True
            pulo = None
            if not d.get("ola"):
                a = {"aba": int(d["aba"]), "t": float(d["t"]), "video": str(d.get("video") or "")[:20], "fechada": bool(d.get("fechada")),
                     "pos": float(d.get("pos") or 0), "dur": float(d.get("dur") or 0), "vel": float(d.get("vel") or 1),
                     "tocando": bool(d.get("tocando")), "pausado": bool(d.get("pausado")), "anuncio": bool(d.get("anuncio")),
                     "versao": str(d.get("versao") or "")[:12]}  # a extensão de antes da 1.2 não conta a versão e não sabe pular
                if a["aba"] == self.antiga or (self.aba and self.aba["aba"] == a["aba"] and a["t"] < self.aba["t"]):
                    return None
                self.aba = a
                # num anúncio, mudar o ponto mudaria o anúncio: o pedido espera ele acabar
                if self.pulo and self.pulo[0] == a["aba"] and not a["fechada"] and not a["anuncio"]:
                    _, pulo, quando = self.pulo
                    self.pulo = None
                    if time.monotonic() - quando > 30:
                        pulo = None
            self.versao += 1
            self.cond.notify_all()
            return pulo

    def pular(self, pos):
        """Pede para o vídeo da página aberta pelo botão ir a este ponto. Falso se não há página aberta pelo botão."""
        with self.cond:
            if not self.aba or self.aba["fechada"]:
                return False
            self.pulo = (self.aba["aba"], pos, time.monotonic())
            return True

    def _aba_agora(self, hora):
        if not self.aba:
            return None
        a = dict(self.aba)
        passou = max(0.0, hora - a.pop("t")) / 1000
        if a["tocando"]:
            if passou > CALADA:
                a["tocando"] = False
            else:
                a["pos"] = round(a["pos"] + passou * a["vel"], 3)
        return a

    def foto(self, vista):
        """Espera a próxima leitura e devolve (versão, estado) com a posição já corrigida para agora."""
        with self.cond:
            self.cond.wait_for(lambda: self.versao != vista, timeout=3)
            if self.versao == vista and not self.proc:
                self._ligar()
            agora, hora = time.monotonic(), time.time() * 1000
            comum = {"hora": hora, "extensao": self.extensao, "aba": self._aba_agora(hora)}
            passou = agora - self.hora
            if self.proc and agora - max(self.hora, self.ligado) > TRAVOU:
                self.proc.kill()  # _ler percebe o fim, e a próxima foto liga outro
            if passou > VELHA:  # sem notícia do Windows, seguir contando faria a voz andar com o vídeo pausado
                return self.versao, {**comum, "sessoes": [], "erro": self.erro or "Esperando o Windows informar o que está tocando."}
            saida = []
            for s in self.dados:
                if "127.0.0.1" in (s.get("app") or ""):  # janela do próprio Dublador (ou da V1), não o YouTube
                    continue
                pos = s["pos"]
                if s["tocando"]:
                    pos += max(0.0, s["idade"] + passou) * s["vel"]
                saida.append({"titulo": s["titulo"] or "", "canal": s["canal"] or "", "tocando": bool(s["tocando"]), "vel": s["vel"],
                              "pos": round(min(pos, s["dur"]) if s["dur"] else pos, 3), "dur": s["dur"]})
            return self.versao, {**comum, "sessoes": saida, "erro": self.erro}


OUVINTE = Ouvinte()


def pedaco(pasta, n, vel, fundo=False):
    """PCM 16 bits mono do pedaço n, já na velocidade do vídeo e sem mudar o tom da voz. fundo: com o som do navegador
    desligado, a música e os efeitos do vídeo (fundo.m4a) tocam por baixo e baixam sozinhos quando a voz fala."""
    if not (0 <= n < 5000 and 0.25 <= vel <= 4):
        raise ValueError("Pedaço inválido.")
    corte = ["-ss", str(n * PEDACO), "-t", str(PEDACO)]
    args = corte + ["-i", str(pasta / "dublagem.m4a")]
    filtros, v = [], vel
    while v < 0.5:
        filtros.append("atempo=0.5")
        v /= 0.5
    if vel != 1:
        filtros.append(f"atempo={v:.4f}")
    if fundo and (pasta / "fundo.m4a").is_file():
        args += corte + ["-i", str(pasta / "fundo.m4a")]
        rede = (f"[0:a]asplit=2[voz][sc];[1:a]volume={FUNDO_VOLUME}[f];"
                "[f][sc]sidechaincompress=threshold=0.02:ratio=3:attack=20:release=400[fb];"
                "[voz][fb]amix=inputs=2:duration=first:normalize=0")
        args += ["-filter_complex", ",".join([rede] + filtros)]
    elif filtros:
        args += ["-af", ",".join(filtros)]
    return motor.run_ffmpeg(args + ["-f", "s16le", "-ac", "1", "-ar", str(TAXA), "-"])
