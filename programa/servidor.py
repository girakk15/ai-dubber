# -*- coding: utf-8 -*-
"""Servidor local (só neste PC): mostra a tela do programa e o player, e comanda o motor."""
import hashlib
import json
import os
import re
import shutil
import threading
import time
import traceback
import urllib.parse
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import area
import atualizador
import conta
import janela
import lugares
import midia
import motor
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
                "pessoas": [], "faixa": [], "aviso": None, "idioma": "pt-BR", "origem": None, "resultado": None, "erro": None,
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
            self.proj = proj
            sabe = bool(proj["pessoas"][0]["tom"]) or plano.limitado()  # com uma voz só, não há o que perguntar
            if not sabe:
                proj["aviso"] = "Não deu para saber se quem fala é homem ou mulher. Escolha uma voz: o AI Dubber lembra para este canal."
            self.mudar(fase="elenco", aviso=proj.get("aviso"), pessoas=proj["pessoas"], faixa=self._faixa(proj["falas"]), origem=proj["origem"],
                       video={k: proj.get(k) for k in ("id", "titulo", "canal", "duracao", "categoria")})
            if d.get("direto") and sabe:
                self.dublar(dict(d, idioma=destino))
        self._rodar(f)

    @staticmethod
    def _faixa(falas):
        faixa = []
        for s in falas:
            # em vídeo longo, junta falas vizinhas: a tela recebe isto várias vezes por segundo
            if len(falas) > 400 and faixa[-1:] and faixa[-1][2] == s["pessoa"] and s["ini"] - faixa[-1][1] < 1:
                faixa[-1][1] = round(s["fim"], 1)
            else:
                faixa.append([round(s["ini"], 1), round(s["fim"], 1), s["pessoa"]])
        return faixa

    @staticmethod
    def _destino(idioma):
        return idioma if idioma in tx.IDIOMAS and idioma not in vz.SEM_VOZ else "pt-BR"

    def vozes(self, idioma):
        idioma = self._destino(idioma)
        p = self.proj or {"pessoas": [{"id": 0, "hz": None, "parte": 1}], "categoria": None}
        if plano.limitado():
            listas = {str(q["id"]): sorted((dict(v, trancada=v["id"] != plano.VOZ) for v in vz.recomendar(idioma, q, p["categoria"])),
                                           key=lambda v: v["trancada"]) for q in p["pessoas"]}
            return {"pessoas": listas, "elenco": {k: plano.VOZ for k in listas}}
        return {"pessoas": {str(q["id"]): vz.recomendar(idioma, q, p["categoria"]) for q in p["pessoas"]},
                "elenco": {str(k): v for k, v in vz.escolher_elenco(idioma, p["pessoas"], p["categoria"]).items()}}

    def dublar(self, d):
        if not self.proj or self.trabalhando() or self.estado["fase"] == "traducao":
            raise ValueError("Prepare um vídeo primeiro.")
        plano.conferir(self.proj["id"])
        idioma = self._destino(d.get("idioma"))
        nivel = vl.escolher_nivel(d.get("qualidade"))
        validas = {v["id"]: v["genero"] for v in vz.catalogo(idioma)}
        elenco = vz.escolher_elenco(idioma, self.proj["pessoas"], self.proj["categoria"])
        if plano.limitado():
            if any(v != plano.VOZ for v in (d.get("elenco") or {}).values()):
                raise ValueError("Essa voz é só para assinantes.")
            elenco = {k: plano.VOZ for k in elenco}
        for k, v in ({} if plano.limitado() else d.get("elenco") or {}).items():
            if str(k).isdigit() and int(k) in elenco and v in validas:
                elenco[int(k)] = v
                self.proj["pessoas"][int(k)]["tom"] = validas[v]  # escolha da pessoa: vale mais que a pista
                self.proj["aviso"] = None
                quem.lembrar(self.proj["canal"], validas[v])
        op = {"destino": idioma, "tradutor": "claude" if d.get("tradutor") == "claude" else "auto",
              "elenco": elenco, "nivel": nivel, "ate": plano.corte(self.proj["duracao"])}
        proj = self.proj
        self.mudar(fase="dublando", etapa=1, aviso=proj.get("aviso"), texto="Começando", frac=None, eta=None, idioma=idioma, resultado=None, erro=None, interrompendo=False)

        def f(rel):
            res = motor.dublar(proj, op, rel, self._pedir_traducao)
            plano.contar(proj["id"])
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
        return tx.pedido_ia(self.proj["falas"], self.proj["titulo"], self.trad["idioma"], self.proj["pessoas"],
                            self.proj["canal"], parte, so if so and len(so) < b - a + 1 else None)

    def resposta(self, d):
        if self.estado["fase"] != "traducao":
            raise ValueError("Nenhuma tradução esperando.")
        novas = tx.ler_resposta(str(d.get("texto") or ""))
        if not novas:
            raise ValueError("Não reconheci as falas nesse texto. Copie a resposta inteira, com os números entre colchetes.")
        antes = len(self.trad["faltam"])
        faltam = tx.guardar_resposta(self.trad["prontas"], novas, len(self.proj["falas"]))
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
            janela.abrir(f"http://127.0.0.1:{PORTA}/ir?site={d['site']}&parte={int(d.get('parte') or 0)}")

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
        janela.abrir(f"https://www.youtube.com/watch?v={vid}&t=0s#dublador={PORTA}")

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

    def aba(self, d):
        """A extensão conta o que a aba do vídeo está fazendo."""
        if "confirmar" in d:  # é mesmo a aba que o botão “Assistir” acabou de abrir?
            vid, quando = getattr(self, "abriu", ("", 0))
            return {"ok": bool(vid) and d["confirmar"] == vid and time.time() - quando < 60}
        try:
            midia.OUVINTE.receber(d)
        except (KeyError, TypeError):
            raise ValueError("Aviso inválido.")


SESSAO = Sessao()
PORTA = 0  # preenchida ao iniciar
COMANDOS = {"preparar", "dublar", "resposta", "completar", "cancelar", "interromper", "voltar", "novo", "abrir", "apagar", "chat", "copiado", "video", "aba", "som", "janela", "falas", "atualizar", "codigo", "entrar", "sair", "assinar", "conferir", "desassinar"}
EXTENSOES = {"brave.exe": "brave://extensions", "msedge.exe": "edge://extensions", "chrome.exe": "chrome://extensions",
             "opera.exe": "opera://extensions", "vivaldi.exe": "vivaldi://extensions"}
CHATS = {"gpt": "https://chatgpt.com/?q=", "claude": "https://claude.ai/new?q="}
_trava_amostra = threading.Lock()


def pasta_da_extensao():
    if not lugares.LOJA:
        return APP_DIR / "extensao"
    copia = lugares.DADOS / "extensao"  # a pasta de um programa da loja é fechada para a pessoa
    shutil.copytree(APP_DIR / "extensao", copia, dirs_exist_ok=True)
    return copia


def amostra(vid, idioma, qualidade):
    nivel = vl.escolher_nivel(qualidade)
    if idioma not in vz.FRASE or vid not in {v["id"] for v in vz.catalogo(idioma)}:
        raise ValueError("Voz desconhecida.")
    nome = f"{vid}_{idioma}_{nivel}.wav"
    pronta = APP_DIR / "amostras" / nome  # as em português já vêm gravadas: comparar vozes é na hora
    if pronta.exists():
        return pronta.read_bytes()
    texto = vz.frase(vid, idioma)
    marca = hashlib.sha1(texto.encode("utf-8")).hexdigest()[:8]  # trocou a frase, a gravação guardada não vale mais
    arq = TEMP_DIR / "amostras" / f"{vid}_{idioma}_{nivel}_{marca}.wav"
    with _trava_amostra:
        if not arq.exists():
            a = motor.acabamento(vl.carregar().falar(texto, vz.voz_por_id(vid, idioma), idioma, vl.NIVEIS[nivel]["passos"]))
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

    def do_POST(self):
        if not self._daqui():
            return
        nome = self.path.removeprefix("/api/")
        tam = int(self.headers.get("Content-Length") or 0)
        if self.headers.get("X-Dublador") != "1" or nome not in COMANDOS or tam > 5_000_000:
            self.close_connection = True
            return self._enviar(b"nao permitido", "text/plain", 403)
        try:
            d = json.loads(self.rfile.read(tam) or b"{}")
            self._json(getattr(SESSAO, nome)(d) or {"ok": True})
        except ValueError as ex:
            self._json({"erro": str(ex), **({"limite": True} if isinstance(ex, plano.Limite) else {})}, 400)
        except Exception as ex:
            self._json({"erro": f"{type(ex).__name__}: {ex}"[:300]}, 500)

    def do_GET(self):
        if not self._daqui():
            return
        u = urllib.parse.urlparse(self.path)
        caminho = urllib.parse.unquote(u.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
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
                exe = janela.navegador()
                return self._json({"pasta": str(pasta_da_extensao()), "pagina": EXTENSOES.get(exe)})
            if caminho == "/api/pedaco":
                pasta = SESSAO._pasta_da_lista(q.get("d"))
                return self._enviar(midia.pedaco(pasta, int(q.get("n", 0)), float(q.get("vel", 1))), "application/octet-stream", extra={"X-Taxa": str(midia.TAXA)})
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
            if caminho == "/api/plano":
                return self._json(plano.situacao())
            if caminho == "/api/idiomas":
                return self._json(tx.IDIOMAS)
            if caminho == "/api/qualidades":
                return self._json(dict(vl.lista_niveis(), sem_voz=sorted(vz.SEM_VOZ)))
            if caminho == "/api/vozes":
                return self._json(SESSAO.vozes(q.get("idioma")))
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
        rel = {"/": "index.html"}.get(caminho, caminho.lstrip("/"))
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
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return porta
    return None
