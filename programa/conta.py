# -*- coding: utf-8 -*-
"""A conta da pessoa: entra com um código mandado por e-mail, sem senha. Quem guarda as contas é o Supabase.

A chave abaixo é pública de propósito: só diz qual é o projeto. Quem protege os dados são as regras em supabase/banco.sql.
"""
import ctypes
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from ctypes import wintypes
from datetime import datetime

from lugares import DADOS

URL = "https://dwiscpxlucjvnyjhjnzb.supabase.co"
CHAVE = "sb_publishable_BzQAoGZ0ZxrtnvfudIa-rw_UVnZqY8m"
ATRASO = 3 * 86400    # quando renova, a cobrança pode sair um pouco depois do dia
FOLGA = 7 * 86400     # sem internet, a assinatura continua valendo por este tempo desde a última conferência
CONFERE = 6 * 3600

_ARQ = DADOS / "conta.dat"
_trava = threading.RLock()
_passe = None         # (id da conta, passe, até quando), só na memória
_conta = None         # {"email", "id", "renovar", "ate", "plano", "renova", "visto"}; {} = ninguém entrou


class _Negado(Exception):
    def __init__(self, codigo, motivo):
        super().__init__(motivo)
        self.codigo, self.motivo = codigo, motivo


# ---------------------------------------------------------------- guardar no PC
class _Bloco(ctypes.Structure):
    _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]


def _cofre(dados, abrir):
    """Fecha ou abre com a chave do usuário do Windows: copiado para outro PC, o arquivo não serve."""
    f = ctypes.windll.crypt32.CryptUnprotectData if abrir else ctypes.windll.crypt32.CryptProtectData
    entra, sai = _Bloco(len(dados), ctypes.create_string_buffer(dados, len(dados))), _Bloco()
    if not f(ctypes.byref(entra), None, None, None, None, 1, ctypes.byref(sai)):  # 1 = nunca mostrar janela
        raise OSError("O Windows não abriu os dados da conta.")
    try:
        return ctypes.string_at(sai.p, sai.n)
    finally:
        livre = ctypes.windll.kernel32.LocalFree
        livre.argtypes = [ctypes.c_void_p]
        livre(sai.p)


def _ler():
    global _conta
    with _trava:
        if _conta is None:
            try:
                d = json.loads(_cofre(_ARQ.read_bytes(), True))
                _conta = d if isinstance(d, dict) and d.get("renovar") else {}
            except (OSError, ValueError):
                _conta = {}
        return _conta


def _guardar(d):
    global _conta
    with _trava:
        _conta = d
        if not d:
            return _ARQ.unlink(missing_ok=True)
        _ARQ.parent.mkdir(parents=True, exist_ok=True)
        tmp = _ARQ.with_suffix(".parte")
        tmp.write_bytes(_cofre(json.dumps(d).encode("utf-8"), False))
        os.replace(tmp, _ARQ)


# ---------------------------------------------------------------- Supabase
def _pedir(caminho, corpo=None, passe=None):
    cab = {"apikey": CHAVE, "Content-Type": "application/json"}
    if passe:
        cab["Authorization"] = "Bearer " + passe
    r = urllib.request.Request(URL + caminho, None if corpo is None else json.dumps(corpo).encode("utf-8"), cab)
    try:
        with urllib.request.urlopen(r, timeout=15) as x:
            return json.loads(x.read(1_000_000) or b"{}")
    except urllib.error.HTTPError as ex:
        try:
            d = json.loads(ex.read(100_000))
            motivo = str(d.get("error_code") or d.get("code") or d.get("error") or "")
        except (ValueError, AttributeError):
            motivo = ""
        raise _Negado(ex.code, motivo) from ex
    except (OSError, ValueError) as ex:
        raise ConnectionError("Não consegui falar com o servidor das contas. Confira a internet e tente de novo.") from ex


def _email(e):
    e = str(e or "").strip().lower()
    if len(e) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", e):
        raise ValueError("Confira o e-mail: parece que falta alguma coisa.")
    return e


def pedir_codigo(email):
    email = _email(email)
    try:
        _pedir("/auth/v1/otp", {"email": email, "create_user": True})
    except ConnectionError as ex:
        raise ValueError(str(ex)) from ex
    except _Negado as ex:
        if ex.codigo == 429:
            raise ValueError("Já foram pedidos muitos códigos. Espere um pouco e tente de novo.") from ex
        if ex.motivo in ("email_address_invalid", "validation_failed"):
            raise ValueError("Esse e-mail não foi aceito. Confira se está certo.") from ex
        raise ValueError(f"Não consegui mandar o código agora ({ex.motivo or ex.codigo}).") from ex


def entrar(email, codigo):
    email, codigo = _email(email), re.sub(r"\s", "", str(codigo or ""))
    if not re.fullmatch(r"[0-9]{6,10}", codigo):
        raise ValueError("Digite o código que chegou no e-mail, só com números.")
    try:
        s = _pedir("/auth/v1/verify", {"type": "email", "email": email, "token": codigo})
    except ConnectionError as ex:
        raise ValueError(str(ex)) from ex
    except _Negado as ex:
        if ex.codigo == 429:
            raise ValueError("Muitas tentativas. Espere um pouco e tente de novo.") from ex
        raise ValueError("Código errado ou vencido. Confira ou peça outro.") from ex
    with _trava:
        _guardar({"email": s["user"]["email"], "id": s["user"]["id"], "renovar": s["refresh_token"], "ate": 0, "plano": None, "renova": False, "visto": 0})
        try:
            _buscar(s["access_token"])
        except (ConnectionError, _Negado):
            pass  # já entrou; a assinatura é conferida de novo depois


def _anotar(a):
    _guardar(dict(_ler(), plano=a.get("plano"), renova=bool(a.get("renova")), visto=time.time(),
                  ate=datetime.fromisoformat(a["ate"]).timestamp() if a.get("ate") else 0))


def _buscar(passe):
    """O servidor pergunta ao Mercado Pago. Se ele não puder agora, vale o que ficou anotado no banco."""
    try:
        a = _pedir("/functions/v1/assinatura", {"acao": "conferir"}, passe)
    except (ConnectionError, _Negado):
        linhas = _pedir("/rest/v1/assinaturas?select=plano,ate,renova", passe=passe)
        a = linhas[0] if linhas else {}
    _anotar(a)


def _entrada():
    """Passe de acesso do servidor, que vale perto de uma hora. None = a conta saiu ou foi apagada e precisa entrar de novo."""
    global _passe
    with _trava:
        c = _ler()
        if not c:
            return None
        if _passe and _passe[0] == c["id"] and time.monotonic() < _passe[2]:
            return _passe[1]
        try:
            s = _pedir("/auth/v1/token?grant_type=refresh_token", {"refresh_token": c["renovar"]})
        except _Negado as ex:
            if ex.codigo in (400, 401, 403) and ex.motivo.startswith(("refresh_token", "session", "user")):
                _guardar({})
                return None
            raise
        _guardar(dict(c, renovar=s["refresh_token"]))  # o anterior deixa de servir: guarda antes de qualquer outra coisa
        _passe = (c["id"], s["access_token"], time.monotonic() + float(s.get("expires_in") or 0) - 120)
        return s["access_token"]


def conferir():
    """Atualiza a assinatura. Sem internet, fica como estava."""
    global _passe
    with _trava:
        try:
            passe = _entrada()
            if passe:
                _buscar(passe)
        except _Negado:
            _passe = None  # na próxima, pede outro
        except ConnectionError:
            pass


_RECUSAS = {"ja_assina": "Esta conta já tem uma assinatura ativa.", "muitos": "Foram muitas tentativas hoje. Tente de novo amanhã.",
            "dados": "Confira o plano e o e-mail.", "mercado_pago": "O Mercado Pago não aceitou o pedido. Confira o e-mail e tente de novo.",
            "sem_token": "As assinaturas ainda não estão abertas."}


def _assinatura(corpo):
    global _passe
    with _trava:
        try:
            passe = _entrada()
            if not passe:
                raise ValueError("Entre na sua conta de novo.")
            return _pedir("/functions/v1/assinatura", corpo, passe)
        except ConnectionError as ex:
            raise ValueError(str(ex)) from ex
        except _Negado as ex:
            if ex.codigo == 401:
                _passe = None
            raise ValueError(_RECUSAS.get(ex.motivo, "Não consegui falar com o pagamento agora. Tente de novo daqui a pouco.")) from ex


def assinar(plano, email):
    """Devolve o endereço da página do Mercado Pago onde a pessoa paga."""
    link = str(_assinatura({"acao": "assinar", "plano": plano, "email": _email(email)}).get("link") or "")
    if not re.fullmatch(r"https://([a-z]+\.)?mercadopago\.com(\.br)?/[^\s\"<>]*", link):
        raise ValueError("O Mercado Pago não devolveu a página de pagamento. Tente de novo.")
    return link


def cancelar():
    _anotar(_assinatura({"acao": "cancelar"}))


def sair():
    with _trava:
        c = _ler()
        _guardar({})
    if c:
        def avisar():
            try:
                s = _pedir("/auth/v1/token?grant_type=refresh_token", {"refresh_token": c["renovar"]})
                _pedir("/auth/v1/logout?scope=local", {}, s["access_token"])
            except (ConnectionError, _Negado):
                pass
        threading.Thread(target=avisar, daemon=True).start()


def assinante():
    """Responde na hora, com o que foi visto na última conferência."""
    c, agora = _conta if _conta is not None else _ler(), time.time()
    return bool(c) and agora < c.get("ate", 0) + (ATRASO if c.get("ate") and c.get("renova") else 0) and -3600 < agora - c.get("visto", 0) < FOLGA


def situacao():
    c = _conta if _conta is not None else _ler()
    if not c:
        return {"email": None}
    return {"email": c["email"], "assinante": assinante(), "plano": c.get("plano"), "renova": c.get("renova"), "ate": c.get("ate") or None}


def ao_abrir():
    def f():
        while True:
            try:
                conferir()
            except Exception:
                pass
            time.sleep(CONFERE)
    threading.Thread(target=f, daemon=True).start()
