# -*- coding: utf-8 -*-
"""Servidor local (só neste PC): mostra a tela do programa e o player, e comanda o motor."""
import hashlib
import hmac
import http.cookies
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import traceback
import urllib.parse
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import area
import atualizador
import conhecidas
import conta
import conversa
import estatisticas
import janela
import lugares
import midia
import motor
import ouvir
import plano
import quem
import silencio
import texto as tx
import tradutor
import transcricao
import voz_local as vl
import vozes as vz
from motor import APP_DIR, SAIDA_DIR, TEMP_DIR, Cancelado, Relator

WEB_DIR = APP_DIR / "web"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".srt": "text/plain; charset=utf-8",
         ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2"}
ASSINATURA = "dublador-v2"


def versao_dos_arquivos():
    """Muda quando o programa é atualizado: assim não se reaproveita um programa antigo que ficou aberto."""
    return str(max(a.stat().st_mtime_ns for a in Path(__file__).resolve().parent.glob("*.py")))


VERSAO = versao_dos_arquivos()


class Repetida(ValueError):
    """A resposta é de falas que já entraram."""


class Sessao:
    """O trabalho atual. A tela recebe uma cópia do estado sempre que algo muda."""

    def __init__(self):
        self.cond = threading.Condition()
        self.versao = 0
        self.telas = 0
        self.ultima_tela = time.time()
        self.proj = None
        self.rel = None
        self.trad = None
        self.trava_copia = threading.Lock()
        self.estado = self._vazio()

    @staticmethod
    def _vazio():
        return {"fase": "inicio", "etapa": 0, "texto": "", "frac": None, "eta": None, "log": [], "video": None,
                "pessoas": [], "quantas_achou": 1, "marcas": False, "som": False, "varias": False, "quem_ia": False, "rodada": 0, "faixa": [], "aviso": None, "idioma": "pt-BR", "origem": None, "resultado": None, "erro": None,
                "trad": None, "nav": None, "interrompendo": False, "limite": False}

    def mudar(self, **k):
        with self.cond:
            self.estado.update(k)
            self.versao += 1
            self.cond.notify_all()

    def _avisar(self, d):
        with self.cond:
            if "log" in d:
                self.estado["log"] = (self.estado["log"] + [d.pop("log")])[-200:]
            self.estado.update(d)
            self.versao += 1
            self.cond.notify_all()

    def trabalhando(self):
        return self.estado["fase"] in ("preparando", "dublando")

    def _rodar(self, f):
        rel = self.rel = Relator(lambda d: self._avisar(d) if self.rel is rel else None)

        def alvo():
            try:
                f(rel)
            except Cancelado:
                if self.rel is rel and rel.apagar:
                    self._limpar()
                elif self.rel is rel:
                    self.mudar(fase="elenco" if self.proj else "inicio", trad=None)
            except Exception as ex:
                if self.rel is rel and rel.apagar:
                    self._limpar()
                elif self.rel is rel:
                    if isinstance(ex, plano.Limite):
                        estatisticas.registrar("limite")
                    else:  # só o tipo do erro e onde: a mensagem pode ter nomes de arquivo
                        estatisticas.registrar("erro", fase=self.estado["fase"], etapa=self.estado["etapa"], erro=type(ex).__name__)
                    self._avisar({"log": traceback.format_exc()})
                    self.mudar(fase="erro", erro=str(ex)[:400] or type(ex).__name__, trad=None, limite=isinstance(ex, plano.Limite))
        threading.Thread(target=alvo, daemon=True).start()

    # ---- comandos da tela
    def preparar(self, d):
        if self.trabalhando() or self.estado["fase"] == "traducao":
            raise ValueError("Já tem um vídeo sendo feito.")
        link = str(d.get("entrada") or "").strip()
        if not transcricao.id_do_link(link):
            raise ValueError("Cole o link do vídeo no YouTube.")
        plano.conferir(transcricao.id_do_link(link))
        destino = self._destino(d.get("destino"))
        self.proj = None
        self.estado = self._vazio()
        self.mudar(fase="preparando", idioma=destino, texto="Lendo a transcrição")

        def f(rel):
            def mostrar(p):
                rel.checar()
                self.mudar(video={k: p.get(k) for k in ("id", "titulo", "canal", "duracao", "categoria")})
            proj = transcricao.preparar(link, destino, rel, mostrar)
            rel.checar()
            plano.conferir(proj["id"])
            # uma voz para cada pessoa é opção de quem usa, desligada no começo. No plano grátis, todas saem com a mesma
            proj["varias"] = bool(d.get("varias")) and not plano.limitado()
            if not proj["varias"] and len(proj["pessoas"]) > 1:
                conversa.dividir(proj, proj["origem"], 1)
            # com uma voz para cada pessoa, quem fala sai do som do vídeo. Com uma voz só, o som também entra quando não se sabe
            # se é homem ou mulher: o tom da voz diz, e quem já foi ouvido em outro vídeo é reconhecido (antes, o programa perguntava)
            if proj["varias"] or (not plano.limitado() and not proj["pessoas"][0]["tom"]):
                self._ouvir(proj, rel)
            self.proj = proj
            varias = len(proj["pessoas"]) > 1
            # com uma voz só (plano grátis), não há o que perguntar. Com várias pessoas, a divisão é um palpite: a pessoa confere
            sabe = plano.limitado() or (not varias and bool(proj["pessoas"][0]["tom"]))
            if varias and not plano.limitado():
                proj["aviso"] = (f"Pelo som, {len(proj['pessoas'])} pessoas falam neste vídeo. Confira e escolha uma voz para cada uma."
                                 if proj.get("som") is not None else
                                 f"Parece que {len(proj['pessoas'])} pessoas falam neste vídeo. Confira quem fala e escolha uma voz para cada uma.")
            elif not sabe:
                proj["aviso"] = "Não deu para saber se quem fala é homem ou mulher. Escolha uma voz: o AI Dubber lembra para este canal."
            self.mudar(fase="elenco", aviso=proj.get("aviso"), **self._quem(), rodada=self.estado["rodada"] + 1, faixa=self._faixa(proj["falas"]), origem=proj["origem"],
                       video={k: proj.get(k) for k in ("id", "titulo", "canal", "duracao", "categoria")})
            if d.get("direto") and sabe:
                self.dublar(dict(d, idioma=destino))
        self._rodar(f)

    def _ouvir(self, proj, rel):
        """Separa quem fala pelo som (ouvir.py). Se o som não vier, segue com o que a legenda diz e avisa no registro."""
        try:
            ouvir.analisar(proj, TEMP_DIR / f"som-{proj['id']}", rel)
        except Cancelado:
            raise
        except Exception as ex:
            proj["som_erro"] = str(ex)[:200] or type(ex).__name__
            rel.log(f"Sem o som do vídeo ({type(ex).__name__}: {str(ex)[:200]}). Quem fala sai só da legenda.")
            return
        conversa.dividir(proj, proj["origem"], None if proj.get("varias") else 1)
        rel.log(f"Pelo som: {len(proj['pessoas'])} pessoa(s), " +
                ", ".join(f"{chr(65 + p['id'])} {p['hz']} Hz" for p in proj["pessoas"] if p.get("hz")) + ".")

    def _quem(self):
        """O que a tela mostra sobre quem fala. marcas: dá para separar as pessoas sem a IA (pelo som ou pela legenda)."""
        p = self.proj
        som = p.get("som") is not None
        return {"pessoas": p["pessoas"], "quantas_achou": p.get("quantas_som") if som else p.get("quantas_achou", 1),
                "marcas": som or not p.get("som_erro") or conversa.tem_marcas(p), "som": som,
                "varias": p.get("varias", False), "quem_ia": p.get("quem_ia", False)}

    @staticmethod
    def _faixa(falas):
        faixa = []
        for s in falas:
            # em vídeo longo, junta falas vizinhas: a tela recebe isto várias vezes por segundo
            if len(falas) > 400 and faixa[-1:] and faixa[-1][3] == s["pessoa"] and s["ini"] - faixa[-1][1] < 1:
                faixa[-1][1] = round(s["fim"], 1)
                faixa[-1][2] += len(s["orig"])
            else:  # o terceiro número é o tamanho do texto: a altura das colunas na tira
                faixa.append([round(s["ini"], 1), round(s["fim"], 1), len(s["orig"]), s["pessoa"]])
        return faixa

    @staticmethod
    def _destino(idioma):
        return idioma if idioma in tx.IDIOMAS and idioma not in vz.SEM_VOZ else "pt-BR"

    def vozes(self, idioma, qualidade=None):
        idioma = self._destino(idioma)
        p = self.proj or {"pessoas": [{"id": 0, "hz": None, "parte": 1}], "categoria": None}
        grupos = {"pesos": vz.PESOS, "indicado": vz.peso_indicado(qualidade)}  # leves, moderadas, pesadas, e a que este PC aguenta bem
        if plano.limitado():
            listas = {str(q["id"]): sorted((dict(v, trancada=v["id"] != plano.VOZ) for v in vz.recomendar(idioma, q, p["categoria"], qualidade)),
                                           key=lambda v: v["trancada"]) for q in p["pessoas"]}
            return {"pessoas": listas, "elenco": {k: plano.VOZ for k in listas}, **grupos}
        sempre = quem.voz_do_canal(p.get("canal"), idioma)
        return {"pessoas": {str(q["id"]): vz.recomendar(idioma, q, p["categoria"], qualidade, sempre if q["id"] == 0 else None) for q in p["pessoas"]},
                "elenco": {str(k): v for k, v in vz.escolher_elenco(idioma, p["pessoas"], p["categoria"], qualidade, sempre).items()}, **grupos}

    def dublar(self, d):
        if not self.proj or self.trabalhando() or self.estado["fase"] == "traducao":
            raise ValueError("Prepare um vídeo primeiro.")
        plano.conferir(self.proj["id"])
        idioma = self._destino(d.get("idioma"))
        nivel = vl.escolher_nivel(d.get("qualidade"))
        validas = {v["id"]: v["genero"] for v in vz.catalogo(idioma) if vl.cabe(v["motor"])}  # pesada sem memória não vale
        elenco = vz.escolher_elenco(idioma, self.proj["pessoas"], self.proj["categoria"], nivel, quem.voz_do_canal(self.proj["canal"], idioma))
        if plano.limitado():
            if any(v != plano.VOZ for v in (d.get("elenco") or {}).values()):
                raise ValueError("Essa voz é só para assinantes.")
            elenco = {k: plano.VOZ for k in elenco}
        for k, v in ({} if plano.limitado() else d.get("elenco") or {}).items():
            if str(k).isdigit() and int(k) in elenco and v in validas:
                elenco[int(k)] = v
                self.proj["pessoas"][int(k)]["tom"] = validas[v]  # escolha da pessoa: vale mais que a pista
                self.proj["aviso"] = None
                if int(k) == 0:  # o canal lembra de quem fala primeiro: o dono dele, não os convidados
                    quem.lembrar(self.proj["canal"], validas[v])
        op = {"destino": idioma, "tradutor": "claude" if d.get("tradutor") == "claude" else "auto", "varias": self.proj.get("varias", False),
              "fundo": d.get("fundo") is not False, "elenco": elenco, "nivel": nivel, "ate": plano.corte(self.proj["duracao"])}
        proj = self.proj
        self.mudar(fase="dublando", etapa=1, aviso=proj.get("aviso"), texto="Começando", frac=None, eta=None, idioma=idioma, resultado=None, erro=None, interrompendo=False)

        def f(rel):
            try:
                res = motor.dublar(proj, op, rel, self._pedir_traducao)
            except motor.Revisar as ex:  # gente nova pela IA: volta às vozes, com a tradução guardada
                proj["aviso"] = str(ex)
                self.mudar(fase="elenco", aviso=proj["aviso"], **self._quem(), faixa=self._faixa(proj["falas"]),
                           rodada=self.estado["rodada"] + 1, trad=None)
                return
            if not plano.limitado():  # no plano grátis a voz é sempre a mesma: não é uma escolha para lembrar
                quem.lembrar_voz(proj["canal"], idioma, op["elenco"].get(0))
                try:  # cada voz ouvida, com a voz de dublagem que ganhou: a mesma pessoa em outro vídeo sai igual
                    conhecidas.lembrar(proj, idioma, op["elenco"])
                except Exception as ex:
                    rel.log(f"Não deu para lembrar as vozes ({type(ex).__name__}).")
            plano.contar(proj["id"])
            estatisticas.registrar("dublou", minutos=round(proj["duracao"] / 60) if proj.get("duracao") else None, idioma=idioma,
                                   qualidade=nivel, tradutor=op["tradutor"], pessoas=len(proj["pessoas"]))
            self.mudar(fase="pronto", resultado=res)
        self._rodar(f)

    # ---- tradução pelo chat
    def _pedir_traducao(self, proj, idioma, rel):
        falas = proj["falas"]
        t = self.trad = {"idioma": idioma, "prontas": {}, "ok": threading.Event(), "completar": False, "vez": None}
        self._mostrar_trad(list(range(1, len(falas) + 1)), "")
        while True:
            while not t["ok"].wait(0.3):
                rel.checar()
            if not t["completar"]:
                break
            self.mudar(fase="dublando", trad=None)
            tem = {n for a, b in t["prontas"] for n in range(a, b + 1)}
            faltam = [n for n in range(1, len(falas) + 1) if n not in tem]
            try:
                textos = tradutor.traduzir([falas[n - 1] for n in faltam], proj["origem"], idioma, rel)
            except RuntimeError as ex:  # o que a pessoa já trouxe da IA não se perde
                rel.log(str(ex))
                t["completar"] = False
                t["ok"].clear()
                self._mostrar_trad(faltam, "A Automática não conseguiu completar. Peça o que falta à sua IA.")
                continue
            t["prontas"].update({(n, n): x for n, x in zip(faltam, textos)})
            break
        self.mudar(fase="dublando", trad=None)
        return tx.aplicar_resposta(falas, t["prontas"])

    def _mostrar_trad(self, faltam, aviso):
        falas = self.proj["falas"]
        self.trad["faltam"] = faltam
        partes = [{"de": a, "ate": b, "faltam": sum(a <= n <= b for n in faltam)} for a, b in tx.partes(falas)]
        self.mudar(fase="traducao", trad={"partes": partes, "faltam": len(faltam), "total": len(falas), "aviso": aviso,
                                          "quais": faltam[:12]})

    def pedido(self, parte):
        if self.estado["fase"] != "traducao":
            raise ValueError("Nenhuma tradução esperando.")
        a, b = tx.partes(self.proj["falas"])[parte]
        so = [n for n in self.trad["faltam"] if a <= n <= b]
        quem_fala = None
        if self.proj.get("varias"):  # a IA confirma quem fala; nas partes seguintes, vê o que ela mesma já disse
            letras = {}
            for (x, y), valor in self.trad["prontas"].items():
                primeira = tx.pedacos(valor)[0][0]
                if primeira:
                    letras.update({n: primeira for n in range(x, y + 1)})
            quem_fala = {"marcas": conversa.tem_marcas(self.proj), "som": self.proj.get("som") is not None, "letras": letras,
                         "pessoas": {k: d for k, (_, d) in (self.proj.get("pessoas_ia") or {}).items()}}
        return tx.pedido_ia(self.proj["falas"], self.proj["titulo"], self.trad["idioma"], self.proj["pessoas"],
                            self.proj["canal"], parte, so if so and len(so) < b - a + 1 else None, quem_fala)

    def resposta(self, d):
        if self.estado["fase"] != "traducao":
            raise ValueError("Nenhuma tradução esperando.")
        novas = tx.ler_resposta(str(d.get("texto") or ""))
        if not novas:
            raise ValueError("Não reconheci as falas nesse texto. Copie a resposta inteira, com os números entre colchetes.")
        antes = len(self.trad["faltam"])
        faltam = tx.guardar_resposta(self.trad["prontas"], novas, len(self.proj["falas"]))
        if self.proj.get("varias"):
            self.proj.setdefault("pessoas_ia", {}).update(tx.ler_pessoas(str(d.get("texto") or "")))
        if len(faltam) == antes:
            partes = self.estado["trad"]["partes"]
            falta = next((i for i, p in enumerate(partes) if p["faltam"]), 0)
            if len(partes) > 1:
                raise Repetida(f"Essa resposta já entrou. Agora falta a parte {falta + 1} de {len(partes)}: abra no passo 1.")
            raise Repetida(f"Essa resposta já entrou, mas ainda faltam {antes} falas: peça no passo 1.")
        if not faltam:
            self.trad["ok"].set()
        else:
            self._mostrar_trad(faltam, f"Recebi {antes - len(faltam)} falas. Faltam {len(faltam)}.")

    def chat(self, d):
        """O pedido acabou de ser copiado (fica de reserva): marca esse ponto e abre o chat com ele já escrito."""
        if self.estado["fase"] != "traducao":
            raise ValueError("Nenhuma tradução esperando.")
        self.trad["vez"] = area.vez()
        if d.get("site") in CHATS:
            # o Windows não abre endereços enormes: abre um curto daqui, que leva ao chat (veja /ir)
            janela.abrir(f"http://127.0.0.1:{PORTA}/ir?site={d['site']}&parte={int(d.get('parte') or 0)}&u={uma_vez()}")

    def copiado(self, d):
        """Ao voltar para o programa: se algo foi copiado depois do pedido e for a resposta, usa."""
        with self.trava_copia:  # a janela pode avisar duas vezes seguidas que voltou
            t = self.trad
            if self.estado["fase"] != "traducao" or t["ok"].is_set() or t["vez"] is None or area.vez() == t["vez"]:
                return {"situacao": "nada"}
            for _ in range(5):  # o navegador pode ainda estar terminando de copiar
                vez, texto = area.vez(), area.texto()
                if texto.strip():
                    break
                time.sleep(0.3)
            else:
                return {"situacao": "vazia"}  # não conta como olhada: tenta de novo na próxima volta
            t["vez"] = vez  # cada cópia só é olhada uma vez
            if not tx.sem_pedido(texto).strip():
                return {"situacao": "nada"}  # voltou só com o pedido, ainda sem a resposta
            try:
                self.resposta({"texto": texto})
            except Repetida as ex:
                return {"situacao": "repetida", "recado": str(ex)}
            except ValueError:
                return {"situacao": "outra"}
            return {"situacao": "recebida"}

    def quem(self, d):
        """A pessoa liga ou desliga uma voz para cada pessoa ({varias}), diz quantas pessoas são ({quantas}) ou de quem é
        uma vez ({vez, pessoa})."""
        if not self.proj or self.trabalhando() or self.estado["fase"] != "elenco":
            raise ValueError("Agora não dá para mudar quem fala.")
        if "varias" in d:
            if d["varias"] and plano.limitado():
                raise plano.Limite("Uma voz para cada pessoa é para assinantes.")
            self.proj["varias"] = bool(d["varias"])
            self.proj["quem_ia"] = False
            if d["varias"] and self.proj.get("som") is None and not self.proj.get("som_erro"):
                return self._ouvir_depois()
            conversa.dividir(self.proj, self.proj["origem"], None if d["varias"] else 1)
        elif not self.proj.get("varias"):
            raise ValueError("Ligue “Uma voz para cada pessoa” primeiro.")
        elif "quantas" in d:
            n = int(d["quantas"])
            if not 1 <= n <= conversa.MAX_PESSOAS:
                raise ValueError(f"De 1 a {conversa.MAX_PESSOAS} pessoas.")
            conversa.dividir(self.proj, self.proj["origem"], n)
            self.proj["quem_ia"] = False  # dividido de novo pela legenda: o que a IA disse não vale mais
        else:
            p = d.get("pessoa")
            conversa.mudar_vez(self.proj, int(d.get("vez", -1)), None if p is None else int(p))
        self.proj["aviso"] = None
        self.mudar(**self._quem(), faixa=self._faixa(self.proj["falas"]), aviso=None, rodada=self.estado["rodada"] + 1)
        return {"pessoas": self.proj["pessoas"]}

    def _ouvir_depois(self):
        """A pessoa ligou uma voz para cada pessoa na tela das vozes: ouve o vídeo agora e volta para ela."""
        proj = self.proj
        self.mudar(fase="preparando", texto="Ouvindo quem fala", frac=None)

        def f(rel):
            rel.etapa(0, "Ouvindo quem fala")
            try:
                self._ouvir(proj, rel)
            except Cancelado:  # parou no meio: volta às vozes com uma voz só, como estava
                proj["varias"] = False
                conversa.dividir(proj, proj["origem"], 1)
                self.mudar(**self._quem(), faixa=self._faixa(proj["falas"]), rodada=self.estado["rodada"] + 1)
                raise
            if proj.get("som") is None:  # sem o som: como antes, pela legenda
                try:
                    conversa.dividir(proj, proj["origem"])
                    proj["aviso"] = "Não deu para ouvir o vídeo agora: quem fala saiu do texto da legenda. Confira."
                except ValueError as ex:
                    proj["varias"] = False
                    conversa.dividir(proj, proj["origem"], 1)
                    proj["aviso"] = f"Não deu para ouvir o vídeo agora. {ex}"
            else:
                n = len(proj["pessoas"])
                proj["aviso"] = f"Pelo som, {n} pessoas falam neste vídeo. Confira e escolha uma voz para cada uma." if n > 1 else None
            rel.checar()
            self.mudar(fase="elenco", aviso=proj.get("aviso"), **self._quem(), faixa=self._faixa(proj["falas"]),
                       rodada=self.estado["rodada"] + 1)
        self._rodar(f)
        return {"pessoas": proj["pessoas"]}

    def completar(self, d):
        if self.estado["fase"] != "traducao":
            raise ValueError("Nenhuma tradução esperando.")
        self.trad["completar"] = True
        self.trad["ok"].set()

    def cancelar(self, d):
        if self.rel:
            self.rel.parar.set()

    def _limpar(self):
        self.proj = self.trad = self.rel = None
        self.estado = self._vazio()
        self.mudar()

    def interromper(self, d):
        """Para tudo e apaga o que estava sendo feito, inclusive a transcrição e a tradução. Volta à tela inicial."""
        rel, fase = self.rel, self.estado["fase"]
        if not rel or not (self.trabalhando() or fase == "traducao"):
            return
        if fase == "preparando" and self.proj is not None:  # ouvindo o vídeo a partir das vozes: volta para elas
            rel.parar.set()
            return
        rel.apagar = True
        rel.parar.set()
        if fase == "preparando":
            self._limpar()  # nada foi para o disco: não precisa esperar a internet responder
        else:
            self.mudar(interrompendo=True)  # as vozes param em instantes e a pasta temporária é apagada

    def voltar(self, d):
        if not self.trabalhando() and self.estado["fase"] != "traducao":
            self.mudar(fase="elenco" if self.proj else "inicio", erro=None)

    def novo(self, d):
        if not self.trabalhando() and self.estado["fase"] != "traducao":
            self.proj, self.estado = None, self._vazio()
            self.mudar()

    @staticmethod
    def _pasta_da_lista(nome):
        """Só aceita pastas que estão em “Meus vídeos”: nada fora dali pode ser aberto ou apagado.

        Confere direto a pasta, sem ler a lista inteira: o player pede um pedaço de áudio a cada 20 segundos."""
        nome = nome if isinstance(nome, str) else ""
        p = SAIDA_DIR / nome
        if not nome or Path(nome).name != nome or nome in (".", "..") or p.resolve().parent != SAIDA_DIR.resolve() or not (p / "info.json").is_file():
            raise ValueError("Esse vídeo não está mais na lista.")
        return p

    def apagar(self, d):
        nomes = d.get("pastas")
        if not isinstance(nomes, list) or not nomes:
            raise ValueError("Escolha o que apagar.")
        alvos = [self._pasta_da_lista(n) for n in dict.fromkeys(map(str, nomes))]
        if self.proj and (self.trabalhando() or self.estado["fase"] == "traducao"):
            if motor.pasta_do(self.proj, self.estado["idioma"]) in alvos:
                raise ValueError("Esse vídeo está sendo dublado agora. Espere terminar ou interrompa.")
        for alvo in alvos:
            motor.para_lixeira(alvo)
            if self.estado["fase"] == "pronto" and (self.estado["resultado"] or {}).get("pasta") == str(alvo):
                self.novo({})  # o botão “Assistir” levaria a um vídeo que não existe mais

    def abrir(self, d):
        res = {"pasta": str(self._pasta_da_lista(d["pasta"]))} if d.get("pasta") else self.estado.get("resultado") or {}
        alvo = Path(res["pasta"]) if res.get("pasta") else SAIDA_DIR
        alvo.mkdir(parents=True, exist_ok=True)
        if os.name == "nt" and alvo.exists():
            os.startfile(alvo)

    def video(self, d):
        """Abre o vídeo no navegador padrão da pessoa, onde ela já tem a conta (esta janela é sempre Edge ou Chrome)."""
        vid = str(d.get("id") or "")
        if not re.fullmatch(r"[\w-]{11}", vid, re.A):
            raise ValueError("Vídeo desconhecido.")
        self.abriu = (vid, time.time())
        midia.OUVINTE.nova_aba()
        midia.OUVINTE.pausar(float(d.get("dur") or 0))
        if d.get("mudo"):
            SOM.calar(janela.navegador(), janela.da_frente())  # antes de abrir, para o som original não escapar
        else:
            SOM.menos = janela.da_frente() or SOM.menos  # se a pessoa pedir só a voz no meio, esta janela continua com som
            SOM.soltar()
        # sem o tempo, o YouTube voltaria para onde a pessoa parou; a marca no fim é para a extensão reconhecer a página
        try:
            t = max(0, min(86400, int(float(d.get("t") or 0))))  # clicou numa fala antes de abrir o vídeo: começa nela
        except (TypeError, ValueError):
            t = 0
        janela.abrir(f"https://www.youtube.com/watch?v={vid}&t={t}s#dublador={PORTA}")

    def som(self, d):
        """A tela avisa quando o navegador deve ficar sem som e quando pode voltar."""
        if d.get("mudo"):
            SOM.calar(janela.navegador())
        else:
            SOM.soltar()

    def janela(self, d):
        """A tela da voz está na frente: é a janela que nunca pode ficar sem som."""
        SOM.menos = janela.da_frente() or SOM.menos

    def falas(self, d):
        """A tela está traduzindo com o tradutor do navegador: entrega umas falas e pega as próximas."""
        return tradutor.MESA.falas(d)

    def atualizar(self, d):
        """Baixa a versão nova, abre o instalador dela e fecha o programa."""
        if self.trabalhando() or self.estado["fase"] == "traducao":
            raise ValueError("Espere a dublagem terminar para atualizar.")
        atualizador.instalar_nova()
        threading.Timer(1, os._exit, (0,)).start()  # dá tempo de responder à tela

    # ---- conta
    def codigo(self, d):
        conta.pedir_codigo(d.get("email"))

    def entrar(self, d):
        conta.entrar(d.get("email"), d.get("codigo"))
        return conta.situacao()

    def sair(self, d):
        conta.sair()

    def assinar(self, d):
        """Abre a página do Mercado Pago no navegador da pessoa. O cartão nunca passa por aqui."""
        janela.abrir(conta.assinar(d.get("plano"), d.get("email")))

    def conferir(self, d):
        conta.conferir()
        return conta.situacao()

    def desassinar(self, d):
        conta.cancelar()
        return conta.situacao()

    def estatisticas(self, d):
        estatisticas.ligar(bool(d.get("ligado")))
        return estatisticas.situacao()

    def esquecer_vozes(self, d):
        """Apaga as vozes reconhecidas de vídeos anteriores (conhecidas.py)."""
        conhecidas.esquecer()
        return {"vozes": 0}

    def aba(self, d):
        """A extensão conta o que a aba do vídeo está fazendo."""
        marcar_extensao(True)
        if "confirmar" in d:  # é mesmo a aba que o botão “Assistir” acabou de abrir?
            vid, quando = getattr(self, "abriu", ("", 0))
            return {"ok": bool(vid) and d["confirmar"] == vid and time.time() - quando < 60}
        try:
            pulo = midia.OUVINTE.receber(d)
        except (KeyError, TypeError):
            raise ValueError("Aviso inválido.")
        return {"ok": True, "pular": pulo} if pulo is not None else None

    def pular(self, d):
        """A tela pede para o vídeo ir a um ponto: clique no roteiro ou na faixa. Quem muda o vídeo é a extensão."""
        try:
            pos = float(d.get("pos"))
        except (TypeError, ValueError):
            raise ValueError("Ponto inválido.")
        if not 0 <= pos < 86400:
            raise ValueError("Ponto inválido.")
        if not midia.OUVINTE.pular(pos):
            raise ValueError("Abra o vídeo pelo botão “Assistir no YouTube” para pular pelo roteiro.")


    def extensao(self, d):
        """A tela conta o que sabe da extensão: sumiu (o vídeo do botão tocou sem ela) ou já existia antes desta versão."""
        marcar_extensao(bool(d.get("vista")))

    def conferir_extensao(self, d):
        """Abre no navegador da pessoa a página que a extensão, se estiver lá, responde."""
        janela.abrir(f"http://127.0.0.1:{PORTA}/conferir-extensao")

    def abrir_extensoes(self, d):
        """Abre a página de extensões no navegador da pessoa. Um site não pode abrir essa página, mas o próprio navegador,
        chamado com ela, abre (numa aba nova, se ele já estiver aberto)."""
        nome, pagina = EXTENSOES.get(janela.navegador(), (None, None))
        caminho = janela.caminho_do_navegador()
        if not pagina or not caminho:
            raise ValueError("Não achei o seu navegador. Copie o endereço e abra nele.")
        subprocess.Popen([caminho, pagina], creationflags=motor.NO_WINDOW)

    def padrao(self, d):
        """Abre a tela do Windows onde se escolhe o navegador padrão."""
        if os.name == "nt":
            os.startfile("ms-settings:defaultapps")


SESSAO = Sessao()
PORTA = 0  # preenchida ao iniciar
# a chave desta sessão: só a janela do programa a recebe (num cookie). Sem ela, nenhum comando e nenhum dado da pessoa
# saem daqui, nem para outro usuário do mesmo PC (o 127.0.0.1 é um só para todos), nem para um site aberto no navegador
CHAVE = secrets.token_urlsafe(32)
SESSAO_ARQ = lugares.DADOS / "sessao.json"  # para uma segunda abertura achar a janela; só o usuário do Windows lê esta pasta
_IDAS, _trava_idas = {}, threading.Lock()   # endereços de uso único abertos no navegador da pessoa (veja /ir)
LIVRES = {"/api/ola", "/api/aba"}  # o programa que abre de novo e a extensão, que não têm o cookie; não entregam nada da pessoa


def endereco(porta, chave):
    """O endereço que a janela abre: entrega a chave uma vez, e o servidor a troca por um cookie."""
    return f"http://127.0.0.1:{porta}/?k={chave}"


def uma_vez():
    """Senha de um uso só, que vale 2 minutos, para uma página aberta fora da janela do programa."""
    u, agora = secrets.token_urlsafe(16), time.monotonic()
    with _trava_idas:
        for k in [k for k, t in _IDAS.items() if t < agora]:
            del _IDAS[k]
        _IDAS[u] = agora + 120
    return u


def _gastar(u):
    with _trava_idas:
        return bool(u) and _IDAS.pop(u, 0) > time.monotonic()
COMANDOS = {"preparar", "dublar", "quem", "resposta", "completar", "cancelar", "interromper", "voltar", "novo", "abrir", "apagar", "chat", "copiado", "video", "aba", "pular", "extensao", "conferir_extensao", "abrir_extensoes", "padrao", "som", "janela", "falas", "atualizar", "codigo", "entrar", "sair", "assinar", "conferir", "desassinar", "estatisticas", "esquecer_vozes"}
# os navegadores que aceitam a extensão: nome e página de extensões. O Edge desenha a página do jeito dele (veja comum.js)
EXTENSOES = {"brave.exe": ("Brave", "brave://extensions"), "msedge.exe": ("Edge", "edge://extensions"), "chrome.exe": ("Chrome", "chrome://extensions"),
             "opera.exe": ("Opera", "opera://extensions"), "vivaldi.exe": ("Vivaldi", "vivaldi://extensions")}
CHATS = {"gpt": "https://chatgpt.com/?q=", "claude": "https://claude.ai/new?q="}
_trava_amostra = threading.Lock()


_copiada = False


def pasta_da_extensao():
    global _copiada
    if not lugares.LOJA:
        return APP_DIR / "extensao"
    copia = lugares.DADOS / "extensao"  # a pasta de um programa da loja é fechada para a pessoa
    if not _copiada:
        shutil.copytree(APP_DIR / "extensao", copia, dirs_exist_ok=True)
        _copiada = True
    return copia


_trava_original = threading.Lock()


def original(pasta):
    """O texto no idioma do vídeo, com os tempos, para o roteiro. As dublagens de antes da 1.2.3 não guardaram: busca a
    transcrição no YouTube uma vez, do mesmo jeito que ao dublar, e guarda na pasta."""
    arq, inf = pasta / "original.srt", pasta / "info.json"
    with _trava_original:
        info = json.loads(inf.read_text(encoding="utf-8"))
        if not arq.is_file():
            destino = next((k for k, v in tx.IDIOMAS.items() if v == info.get("idioma")), "pt-BR")
            try:
                proj = transcricao.preparar(info["url"], destino, Relator(lambda _: None), lambda _: None)
            except RuntimeError as ex:
                raise ValueError(str(ex))
            arq.write_text(motor.texto_srt(proj["falas"], "orig"), encoding="utf-8")
            info["origem"] = motor.nome_do_idioma(proj["origem"])
            inf.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"idioma": info.get("origem") or "", "srt": arq.read_text(encoding="utf-8")}


# A extensão é obrigatória: sem ela, as telas ficam fechadas. Fica guardado se ela já respondeu, porque ela só fala quando o
# navegador abre, é instalada ou abre um vídeo pelo botão. None = esta versão ainda não sabe (a tela pode saber de antes)
_EXT = lugares.DADOS / "extensao.json"
_trava_ext = threading.Lock()


def extensao_vista():
    try:
        return bool(json.loads(_EXT.read_text(encoding="utf-8"))["vista"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def marcar_extensao(vista):
    with _trava_ext:
        if extensao_vista() is vista:
            return
        try:
            _EXT.parent.mkdir(parents=True, exist_ok=True)
            _EXT.write_text(json.dumps({"vista": vista}), encoding="utf-8")
        except OSError:
            pass


def amostra(vid, idioma, qualidade):
    nivel = vl.escolher_nivel(qualidade)
    if idioma not in vz.FRASE or vid not in {v["id"] for v in vz.catalogo(idioma)}:
        raise ValueError("Voz desconhecida.")
    voz = vz.voz_por_id(vid, idioma)
    if voz["motor"] != "supertonic":
        nivel = None  # a qualidade só muda as vozes Supertonic
    nome = f"{vid}_{idioma}_{nivel}.wav" if nivel else f"{vid}_{idioma}.wav"
    pronta = APP_DIR / "amostras" / nome  # as em português já vêm gravadas: comparar vozes é na hora
    if pronta.exists():
        return pronta.read_bytes()
    falta = vl.falta_baixar(voz)
    if falta > 400e6:  # só para ouvir, não vale baixar as vozes pesadas inteiras
        raise ValueError(f"Para ouvir {voz['nome']} neste idioma, é preciso baixar {falta / 1e9:.1f} GB. "
                         "Ouça em português ou duble com ela: o download acontece uma vez só.")
    texto = vz.frase(vid, idioma)
    marca = hashlib.sha1(texto.encode("utf-8")).hexdigest()[:8]  # trocou a frase, a gravação guardada não vale mais
    arq = TEMP_DIR / "amostras" / f"{nome[:-4]}_{marca}.wav"
    with _trava_amostra:
        if not arq.exists():
            a = motor.acabamento(vl.carregar(voz).falar(texto, voz, idioma, vl.NIVEIS[nivel or "boa"]["passos"]))
            arq.parent.mkdir(parents=True, exist_ok=True)
            tmp = arq.with_suffix(".parte")
            with wave.open(str(tmp), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(motor.SR)
                w.writeframes((a * 32767).astype("<i2").tobytes())
            os.replace(tmp, arq)
    return arq.read_bytes()


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # silencioso
        pass

    def end_headers(self):
        # nenhum site pode mostrar a tela do programa dentro dele (e enganar a pessoa para clicar) nem usar as respostas
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def _enviar(self, corpo, tipo, codigo=200, extra=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, obj, codigo=200):
        self._enviar(json.dumps(obj, ensure_ascii=False).encode("utf-8"), TIPOS[".json"], codigo)

    def _daqui(self):
        """Só atende a própria tela: impede que um site aberto no navegador mande comandos."""
        porta = self.server.server_address[1]
        if self.headers.get("Host") in (f"127.0.0.1:{porta}", f"localhost:{porta}"):
            return True
        self.close_connection = True
        self._enviar(b"nao permitido", "text/plain", 403)
        return False

    def _biscoito(self):
        return f"aidubber{self.server.server_address[1]}"  # um por porta: os cookies de 127.0.0.1 valem para todas

    def _tem_chave(self):
        c = http.cookies.SimpleCookie()
        try:
            c.load(self.headers.get("Cookie") or "")
        except http.cookies.CookieError:
            return False
        v = c.get(self._biscoito())
        return v is not None and hmac.compare_digest(v.value.encode(), CHAVE.encode())

    def do_POST(self):
        if not self._daqui():
            return
        nome = self.path.removeprefix("/api/")
        tam = int(self.headers.get("Content-Length") or 0)
        if (self.headers.get("X-Dublador") != "1" or nome not in COMANDOS or tam > 5_000_000
                or self.path not in LIVRES and not self._tem_chave()):
            self.close_connection = True
            return self._enviar(b"nao permitido", "text/plain", 403)
        try:
            d = json.loads(self.rfile.read(tam) or b"{}")
            self._json(getattr(SESSAO, nome)(d) or {"ok": True})
        except ValueError as ex:
            if isinstance(ex, plano.Limite):
                estatisticas.registrar("limite")
            self._json({"erro": str(ex), **({"limite": True} if isinstance(ex, plano.Limite) else {})}, 400)
        except Exception as ex:
            self._json({"erro": f"{type(ex).__name__}: {ex}"[:300]}, 500)

    def do_GET(self):
        if not self._daqui():
            return
        u = urllib.parse.urlparse(self.path)
        caminho = urllib.parse.unquote(u.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if "k" in q:  # a janela chegando com a chave: vira cookie e o endereço fica limpo, sem ela
            if not hmac.compare_digest(q["k"].encode(), CHAVE.encode()):
                return self._enviar(b"nao permitido", "text/plain", 403)
            resto = urllib.parse.urlencode({k: v for k, v in q.items() if k != "k"})
            self.send_response(302)
            self.send_header("Location", u.path + ("?" + resto if resto else ""))
            self.send_header("Set-Cookie", f"{self._biscoito()}={CHAVE}; Path=/; HttpOnly; SameSite=Strict")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if (caminho.startswith(("/api/", "/dublados/")) and caminho not in LIVRES or caminho == "/ir" and not _gastar(q.get("u"))) \
                and not self._tem_chave():
            return self._enviar(b"nao permitido", "text/plain", 403)
        try:
            if caminho == "/api/ola":
                return self._json({"app": ASSINATURA, "versao": VERSAO,
                                   "ocupado": SESSAO.trabalhando() or SESSAO.estado["fase"] == "traducao"})
            if caminho == "/api/eventos":
                return self._eventos()
            if caminho == "/ir" and q.get("site") in CHATS:
                destino = CHATS[q["site"]] + urllib.parse.quote(SESSAO.pedido(int(q.get("parte", 0))), safe="")
                self.send_response(302)
                self.send_header("Location", destino)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Length", "0")
                return self.end_headers()
            if caminho == "/api/tocando":
                return self._tocando()
            if caminho == "/api/extensao":
                nome, pagina = EXTENSOES.get(janela.navegador(), (None, None))
                return self._json({"pasta": str(pasta_da_extensao()), "nome": nome, "pagina": pagina, "vista": extensao_vista()})
            if caminho == "/api/pedaco":
                pasta = SESSAO._pasta_da_lista(q.get("d"))
                return self._enviar(midia.pedaco(pasta, int(q.get("n", 0)), float(q.get("vel", 1)), q.get("fundo") == "1"), "application/octet-stream", extra={"X-Taxa": str(midia.TAXA)})
            if caminho == "/api/original":
                return self._json(original(SESSAO._pasta_da_lista(q.get("d"))))
            if caminho == "/api/lista":
                return self._json(motor.lista_dublados())
            if caminho == "/api/previa":
                vid = q.get("id", "")
                if not re.fullmatch(r"[\w-]{11}", vid, re.A):
                    raise ValueError("Vídeo desconhecido.")
                titulo, canal = transcricao.cartao(vid)
                return self._json({"titulo": titulo, "canal": canal})
            if caminho == "/api/atualizacao":
                return self._json(atualizador.situacao())
            if caminho == "/api/conta":
                return self._json(conta.situacao())
            if caminho == "/api/estatisticas":
                return self._json(dict(estatisticas.situacao(), vozes=conhecidas.quantas()))
            if caminho == "/api/plano":
                return self._json(plano.situacao())
            if caminho == "/api/idiomas":
                return self._json(tx.IDIOMAS)
            if caminho == "/api/qualidades":
                return self._json(dict(vl.lista_niveis(), sem_voz=sorted(vz.SEM_VOZ)))
            if caminho == "/api/vezes":
                return self._json(conversa.para_tela(SESSAO.proj) if SESSAO.proj else [])
            if caminho == "/api/vozes":
                return self._json(SESSAO.vozes(q.get("idioma"), q.get("qualidade")))
            if caminho == "/api/pedido":
                return self._json({"texto": SESSAO.pedido(int(q.get("parte", 0)))})
            if caminho == "/api/amostra":
                return self._enviar(amostra(q.get("voz"), q.get("idioma"), q.get("qualidade")), "audio/wav")
        except (ValueError, IndexError) as ex:
            return self._json({"erro": str(ex)}, 400)
        except (ConnectionError, BrokenPipeError):
            return None
        except Exception as ex:
            return self._json({"erro": f"{type(ex).__name__}: {ex}"[:300]}, 502)
        raiz = WEB_DIR
        rel = {"/": "index.html", "/conferir-extensao": "conferir.html"}.get(caminho, caminho.lstrip("/"))
        if caminho.startswith("/dublados/"):
            raiz, rel = SAIDA_DIR, caminho[len("/dublados/"):]
        arq = (raiz / rel).resolve()
        if raiz.resolve() not in arq.parents:  # não deixa sair da pasta
            return self._enviar(b"nao permitido", "text/plain", 403)
        if not arq.is_file():
            return self._enviar(b"nao encontrado", "text/plain", 404)
        self._enviar(arq.read_bytes(), TIPOS.get(arq.suffix.lower(), "application/octet-stream"))

    def _tocando(self):
        """O que o navegador está tocando, segundo o Windows, umas 5 vezes por segundo."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        midia.OUVINTE.entrar()
        try:
            vista = -1
            while True:
                vista, foto = midia.OUVINTE.foto(vista)
                self.wfile.write(f"data: {json.dumps(foto, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.flush()
        except OSError:
            pass
        finally:
            midia.OUVINTE.sair()
            if not midia.OUVINTE.telas:
                SOM.soltar()

    def _eventos(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        vista = -1
        with SESSAO.cond:
            SESSAO.telas += 1
        try:
            while True:
                with SESSAO.cond:
                    SESSAO.cond.wait_for(lambda: SESSAO.versao != vista, timeout=5)
                    novo = SESSAO.versao != vista
                    vista = SESSAO.versao
                    corpo = json.dumps(SESSAO.estado, ensure_ascii=False) if novo else None
                self.wfile.write(f"data: {corpo}\n\n".encode("utf-8") if novo else b": oi\n\n")
                self.wfile.flush()
                time.sleep(0.15)  # no máximo ~7 atualizações por segundo
        except OSError:
            pass
        finally:
            with SESSAO.cond:
                SESSAO.telas -= 1
                SESSAO.ultima_tela = time.time()


class _Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # no Windows, True deixaria dois programas na mesma porta


SOM = silencio.Guarda()


def iniciar():
    """Sobe o servidor em 127.0.0.1 numa porta livre e devolve a porta."""
    global PORTA
    for porta in range(8865, 8900):
        try:
            srv = _Servidor(("127.0.0.1", porta), _Handler)
        except OSError:
            continue
        PORTA = porta
        try:
            SESSAO_ARQ.parent.mkdir(parents=True, exist_ok=True)
            SESSAO_ARQ.write_text(json.dumps({"porta": porta, "chave": CHAVE}), encoding="utf-8")
        except OSError:
            pass  # sem o arquivo, só uma segunda abertura não acha a janela
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return porta
    return None
