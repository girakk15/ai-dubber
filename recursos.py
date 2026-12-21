# -*- coding: utf-8 -*-
"""Baixa (uma vez só) os modelos pequenos e gratuitos que rodam no seu PC."""
import hashlib
import os
import shutil
import tarfile
import threading
import urllib.request
import zipfile

from lugares import APP_DIR, DADOS

PASTA = DADOS / "modelos"
_BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
_PACOTES = {
    "pontuacao": (_BASE + "punctuation-models/sherpa-onnx-online-punct-en-2024-08-06.tar.bz2",
                  "9f5e5a72c7d2829635bd074fce92b6bbd5b78da8a52e7ad8ed1be933f366b99d",
                  ["model.int8.onnx", "bpe.vocab"]),
}
_trava = threading.Lock()


def obter(nome):
    """Devolve a pasta com os arquivos do modelo, baixando e conferindo se for a primeira vez."""
    url, sha, membros = _PACOTES[nome]
    destino = PASTA / nome
    quero = membros or ["model.onnx"]
    with _trava:
        if all((destino / a).is_file() for a in quero):
            return destino
        destino.mkdir(parents=True, exist_ok=True)
        tmp = destino / "baixando.tmp"
        try:
            with urllib.request.urlopen(url, timeout=30) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            with open(tmp, "rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != sha:
                    raise RuntimeError(f"O download do modelo '{nome}' veio corrompido. Tente de novo.")
            if membros is None:
                os.replace(tmp, destino / "model.onnx")
            else:
                with tarfile.open(tmp) as t:
                    for m in t:
                        a = m.name.rsplit("/", 1)[-1]
                        if m.isfile() and a in membros:  # só os arquivos esperados, sem usar o caminho do pacote
                            with t.extractfile(m) as o, open(destino / (a + ".parte"), "wb") as d:
                                shutil.copyfileobj(o, d)
                            os.replace(destino / (a + ".parte"), destino / a)
        finally:
            tmp.unlink(missing_ok=True)
    return destino

# vozes: versões fixas, conferidas pela impressão digital (caminho no site, nome aqui, sha256, bytes)
_HF = "https://huggingface.co/"
_VOZES = {
    "supertonic": (_HF + "Supertone/supertonic-3/resolve/3cadd1ee6394adea1bd021217a0e650ede09a323/", [
        ("onnx/duration_predictor.onnx", "duration_predictor.onnx", "c3eb91414d5ff8a7a239b7fe9e34e7e2bf8a8140d8375ffb14718b1c639325db", 3700147),
        ("onnx/text_encoder.onnx", "text_encoder.onnx", "c7befd5ea8c3119769e8a6c1486c4edc6a3bc8365c67621c881bbb774b9902ff", 36416150),
        ("onnx/vector_estimator.onnx", "vector_estimator.onnx", "883ac868ea0275ef0e991524dc64f16b3c0376efd7c320af6b53f5b780d7c61c", 256534781),
        ("onnx/vocoder.onnx", "vocoder.onnx", "085de76dd8e8d5836d6ca66826601f615939218f90e519f70ee8a36ed2a4c4ba", 101424195),
        ("onnx/unicode_indexer.json", "unicode_indexer.json", "9bf7346e43883a81f8645c81224f786d43c5b57f3641f6e7671a7d6c493cb24f", 277676),
        ("voice_styles/M1.json", "M1.json", "e35604687f5d23694b8e91593a93eec0e4eca6c0b02bb8ed69139ab2ea6b0a5b", 291748),
        ("voice_styles/M2.json", "M2.json", "b76cbf62bac707c710cf0ae5aba5e31eea1a6339a9734bfae33ab98499534a50", 292055),
        ("voice_styles/M3.json", "M3.json", "ea1ac35ccb91b0d7ecad533a2fbd0eec10c91513d8951e3b25fbba99954e159b", 290198),
        ("voice_styles/M4.json", "M4.json", "ca8eefad4fcd989c9379032ff3e50738adc547eeb5e221b82593a6d7b3bac303", 291522),
        ("voice_styles/M5.json", "M5.json", "dd22b92740314321f8ae11c5e87f8dd60d060f15dd3a632b5adf77f471f77af2", 291469),
        ("voice_styles/F1.json", "F1.json", "bbdec6ee00231c2c742ad05483df5334cab3b52fda3ba38e6a07059c4563dbc2", 292046),
        ("voice_styles/F2.json", "F2.json", "7c722c6a72707b1a77f035d67f0d1351ba187738e06f7683e8c72b1df3477fc6", 292423),
        ("voice_styles/F3.json", "F3.json", "12f6ef2573baa2defa1128069cb59f203e3ab67c92af77b42df8a0e3a2f7c6ab", 290794),
        ("voice_styles/F4.json", "F4.json", "c2fa764c1225a76dfc3e2c73e8aa4f70d9ee48793860eb34c295fff01c2e032b", 291808),
        ("voice_styles/F5.json", "F5.json", "45966e73316415626cf41a7d1c6f3b4c70dbc1ba2bee5c1978ef0ce33244fc8d", 291479),
    ]),
    # tradutor reserva (inglês para português)
    "opus": (_HF + "gabrielsmash/opus-mt-tc-big-en-pt-ct2-int8/resolve/a5c120fb8f4be9de1305ada4196e99a914aa6b5e/", [
        ("model.bin", "model.bin", "5c2b607d9f0c00e935a00a497aa4c523225288697fbca57ddb7f9ee96fe80006", 235625373),
        ("shared_vocabulary.json", "shared_vocabulary.json", "9dcef92228c074bd608459f25472da586e2d15ca1ff1af0956d17573d35b9d1b", 1008431),
        ("config.json", "config.json", "8f6496adfc930cbfecbe8281112197705c488fab47d34b4829b06d7f478909af", 223),
        ("source.spm", "source.spm", "7a7fcf812cf03a5785daa35d4932bbbe69e7e605c0fe56fce5a3f731d6c355aa", 802741),
        ("target.spm", "target.spm", "b3cf20ccd4e48a89882cfdba157c05fa1cd71a6b69517dfc80e3a34d387ea91f", 824855),
    ]),
}


def tem_voz(nome):
    return all((PASTA / nome / a).is_file() and (PASTA / nome / a).stat().st_size == tam for _, a, _, tam in _VOZES[nome][1])


def baixar_voz(nome, avisar=None, oque="as vozes"):
    """Pasta da voz (ou do tradutor reserva). avisar(fração, texto) é chamado durante o download e pode interrompê-lo com uma exceção."""
    base, arquivos = _VOZES[nome]
    destino = PASTA / nome
    with _trava:
        faltam = [a for a in arquivos if not (destino / a[1]).is_file() or (destino / a[1]).stat().st_size != a[3]]
        destino.mkdir(parents=True, exist_ok=True)
        total, feito = sum(a[3] for a in faltam), 0
        for caminho, arq, sha, tam in faltam:
            tmp, inicio = destino / (arq + ".parte"), feito
            for tent in range(3):
                feito, conta = inicio, hashlib.sha256()
                try:
                    with urllib.request.urlopen(base + caminho, timeout=30) as r, open(tmp, "wb") as f:
                        while bloco := r.read(1 << 18):
                            f.write(bloco)
                            conta.update(bloco)
                            feito += len(bloco)
                            if avisar:
                                avisar(feito / total, f"Baixando {oque}, só na primeira vez: {feito / 1e6:.0f} de {total / 1e6:.0f} MB")
                    if conta.hexdigest() != sha:
                        raise OSError("arquivo diferente do esperado")
                    os.replace(tmp, destino / arq)
                    break
                except OSError as ex:
                    if tent == 2:
                        raise RuntimeError(f"Não consegui baixar {oque}. Confira a internet e tente de novo.") from ex
                finally:
                    tmp.unlink(missing_ok=True)
    return destino


# FFmpeg na versão LGPL, com as bibliotecas separadas. O instalador já o leva pronto; rodando da pasta, baixa na primeira vez
FFMPEG_URL = ("https://github.com/BtbN/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45/"
              "ffmpeg-n9.1-7-gb19b76de55-win64-lgpl-shared-9.1.zip")
FFMPEG_SHA = "6a8af335105d39a89a4314b03d913e5e2d37a54301ba3c88e9d4a02b04fdced7"


def ffmpeg():
    """Caminho do ffmpeg.exe."""
    pasta = APP_DIR / "ffmpeg"
    exe = pasta / "ffmpeg.exe"
    if exe.is_file():
        return exe
    with _trava:
        if exe.is_file():
            return exe
        tmp, montando = APP_DIR / "ffmpeg.zip.parte", APP_DIR / "ffmpeg.parte"
        try:
            shutil.rmtree(montando, ignore_errors=True)
            montando.mkdir()
            with urllib.request.urlopen(FFMPEG_URL, timeout=30) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            with open(tmp, "rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != FFMPEG_SHA:
                    raise RuntimeError("O download do FFmpeg veio corrompido. Tente de novo.")
            with zipfile.ZipFile(tmp) as z:
                for nome in z.namelist():
                    arq = nome.rsplit("/", 1)[-1]
                    if arq == "LICENSE.txt" or "/bin/" in nome and (arq.endswith(".dll") or arq == "ffmpeg.exe"):
                        with z.open(nome) as o, open(montando / arq, "wb") as d:
                            shutil.copyfileobj(o, d)
            os.replace(montando, pasta)
        finally:
            tmp.unlink(missing_ok=True)
    return exe
