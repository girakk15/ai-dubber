# -*- coding: utf-8 -*-
"""Mantém o yt-dlp em dia sozinho (o YouTube muda e ele para de funcionar) e avisa quando sai uma versão nova do AI Dubber.

O yt-dlp novo vem do PyPI, o endereço oficial dos pacotes de Python, e só é usado se bater com a impressão digital de lá,
se o PyPI atestar que ele foi montado pelo repositório oficial do yt-dlp no GitHub e se já estiver publicado há um tempo:
uma versão adulterada costuma ser descoberta e retirada em poucas horas. Fica numa pasta à parte: se vier com defeito,
o que veio com o programa continua valendo.
"""
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

import ed25519
from lugares import DADOS, ENDERECO, INSTALADO, LOJA, VERSAO

# só vale uma versão nova assinada com a chave de quem publica, que nunca sai do PC dela (instalador/montar.py).
# Assim, nem quem invadir o GitHub consegue fazer o programa instalar outra coisa
CHAVE = bytes.fromhex("cc26ac336958bb695008b77bca318f0c65dc96f6759925619e63e2ccd27a9a55")

PASTA = DADOS / "atualizacoes"
_YTDLP = PASTA / "yt-dlp"
_OLHOU = PASTA / "olhou.txt"
_DIA = 20 * 3600
_DESCANSO = 24 * 3600         # idade mínima de uma versão do yt-dlp para ser baixada sozinha
_DESCANSO_SOCORRO = 6 * 3600  # com o YouTube recusando agora, espera menos
_OFICIAL = {"kind": "GitHub", "repository": "yt-dlp/yt-dlp", "workflow": "release.yml"}  # quem publica o yt-dlp
_trava = threading.RLock()


def _numeros(v):
    return tuple(int(n) for n in re.findall(r"\d+", v))


def _json(url):
    with urllib.request.urlopen(url, timeout=15) as r:
        return json.loads(r.read(20_000_000))


def _baixar(url, sha, destino):
    if not url.startswith("https://"):
        raise OSError("endereço sem segurança")
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp, conta = destino.with_name(destino.name + ".parte"), hashlib.sha256()
    try:
        with urllib.request.urlopen(url, timeout=30) as r, open(tmp, "wb") as f:
            while bloco := r.read(1 << 18):
                f.write(bloco)
                conta.update(bloco)
        if conta.hexdigest() != sha.lower():
            raise OSError("o arquivo baixado não é o esperado")
        os.replace(tmp, destino)
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------- yt-dlp
def _de_fabrica():
    from importlib import metadata
    try:
        return next(d.version for d in metadata.distributions(name="yt-dlp") if not Path(d.locate_file("")).is_relative_to(_YTDLP))
    except StopIteration:
        return "0"


def _baixados():
    """Versões prontas, da mais nova para a mais velha."""
    if not _YTDLP.is_dir():
        return []
    return sorted((p for p in _YTDLP.iterdir() if (p / "yt_dlp" / "__init__.py").is_file() and re.fullmatch(r"[\d.]+", p.name)),
                  key=lambda p: _numeros(p.name), reverse=True)


def _esquecer():
    for n in [n for n in sys.modules if n.split(".")[0] == "yt_dlp"]:
        del sys.modules[n]
    sys.path[:] = [p for p in sys.path if not Path(p).is_relative_to(_YTDLP)]
    importlib.invalidate_caches()


def yt_dlp():
    """O módulo yt_dlp mais novo que funciona."""
    with _trava:
        if "yt_dlp" in sys.modules:
            return sys.modules["yt_dlp"]
        for p in _baixados()[:1]:
            if _numeros(p.name) <= _numeros(_de_fabrica()):
                break
            sys.path.insert(0, str(p))
            try:
                return importlib.import_module("yt_dlp")
            except Exception:
                _esquecer()
        return importlib.import_module("yt_dlp")


def _em_uso():
    p = _baixados()
    return max([_de_fabrica()] + [p[0].name] if p else [_de_fabrica()], key=_numeros)


def _oficial(versao, arquivo):
    """O PyPI atesta que este arquivo saiu do repositório do yt-dlp, montado pelo GitHub? Uma senha do PyPI roubada não
    basta para fazer esse atestado."""
    try:
        p = _json(f"https://pypi.org/integrity/yt-dlp/{versao}/{arquivo}/provenance")
    except Exception:
        return False
    return any(all(str((b.get("publisher") or {}).get(k, "")).lower() == v.lower() for k, v in _OFICIAL.items())
               for b in p.get("attestation_bundles") or [])


def _escolher_versao(d, descanso):
    """A versão mais nova que já descansou o bastante, com o pacote para qualquer sistema: (versão, pacote)."""
    agora = time.time()
    for v in sorted((v for v in d.get("releases", {}) if re.fullmatch(r"[\d.]+", v)), key=_numeros, reverse=True):
        rodas = [a for a in d["releases"][v] if a["filename"].endswith("-py3-none-any.whl") and not a.get("yanked")]
        if not rodas:
            continue
        quando = datetime.fromisoformat(rodas[0]["upload_time_iso_8601"].replace("Z", "+00:00")).timestamp()
        if agora - quando >= descanso:
            return v, rodas[0]
    return None, None


def atualizar_yt_dlp(descanso=_DESCANSO):
    """Baixa a versão nova, se houver. Devolve True se passou a ter uma mais nova."""
    with _trava:
        d = _json("https://pypi.org/pypi/yt-dlp/json")
        nova, pacote = _escolher_versao(d, descanso)
        if not nova or _numeros(nova) <= _numeros(_em_uso()) or not _oficial(nova, pacote["filename"]):
            return False
        arq, montando, pronto = _YTDLP / "novo.whl", _YTDLP / "montando", _YTDLP / nova
        _baixar(pacote["url"], pacote["digests"]["sha256"], arq)
        try:
            for lixo in (montando, pronto):
                shutil.rmtree(lixo, ignore_errors=True)
            with zipfile.ZipFile(arq) as z:
                z.extractall(montando)
            os.replace(montando, pronto)
        finally:
            arq.unlink(missing_ok=True)
        for velho in _baixados()[1:]:
            if "yt_dlp" not in sys.modules or not Path(sys.modules["yt_dlp"].__file__).is_relative_to(velho):
                shutil.rmtree(velho, ignore_errors=True)
        return True


def socorro():
    """O YouTube não respondeu: tenta um yt-dlp mais novo agora. True = vale tentar de novo."""
    with _trava:
        try:
            if not atualizar_yt_dlp(_DESCANSO_SOCORRO):
                return False
        except Exception:
            return False
        _esquecer()
        return True


# ---------------------------------------------------------------- o próprio AI Dubber
_nova = None


def _procurar():
    global _nova
    if not (INSTALADO and ENDERECO) or LOJA:
        return
    d = _json(ENDERECO)
    try:
        assinada = ed25519.confere(CHAVE, ed25519.mensagem(d["versao"], d["url"], d["sha256"]), bytes.fromhex(d["assinatura"]))
    except (KeyError, TypeError, ValueError):
        assinada = False
    if assinada and _numeros(d["versao"]) > _numeros(VERSAO) and d["url"].startswith("https://") and re.fullmatch(r"[0-9a-fA-F]{64}", d["sha256"]):
        _nova = {k: str(d[k]) for k in ("versao", "url", "sha256")}


def situacao():
    return {"versao": VERSAO, "nova": _nova and _nova["versao"]}


def instalar_nova():
    """Baixa o instalador novo e o abre. Quem chamou precisa fechar o programa em seguida."""
    if not _nova:
        raise ValueError("Você já tem a versão mais nova.")
    arq = PASTA / "AI-Dubber-instalador.exe"
    try:
        _baixar(_nova["url"], _nova["sha256"], arq)
    except OSError as ex:
        raise ValueError("Não consegui baixar a versão nova. Confira a internet e tente de novo.") from ex
    subprocess.Popen([str(arq), "/SILENT", "/ABRIR=1"])


def ao_abrir():
    """Em segundo plano, sem atrapalhar: o yt-dlp é conferido uma vez por dia; o programa, sempre que abre."""
    def f():
        try:  # o instalador da última atualização já fez o trabalho: não precisa ocupar espaço
            (PASTA / "AI-Dubber-instalador.exe").unlink(missing_ok=True)
        except OSError:
            pass  # ainda aberto (o programa abriu antes de o instalador fechar): fica para a próxima
        try:
            _procurar()
        except Exception:
            pass
        try:
            if time.time() - (_OLHOU.stat().st_mtime if _OLHOU.exists() else 0) > _DIA:
                atualizar_yt_dlp()
                PASTA.mkdir(parents=True, exist_ok=True)
                _OLHOU.write_text(time.strftime("%Y-%m-%d %H:%M"), encoding="utf-8")
        except Exception:
            pass  # sem internet: fica para a próxima
    threading.Thread(target=f, daemon=True).start()
