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
    # a "impressão digital" de uma voz, para separar quem fala pelo som (CAM++ do 3D-Speaker, Apache-2.0, treinado no VoxCeleb)
    "falantes": (_BASE + "speaker-recongition-models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx",
                 "98daf9bcf1c8abf3db374fec4c27a5eda7c58705bb3f180d057b085a72a88bb5", None),
    # separa a voz de quem fala da música e dos efeitos (Spleeter, da Deezer, MIT; versão fp16 do sherpa-onnx)
    "separacao": (_BASE + "source-separation-models/sherpa-onnx-spleeter-2stems-fp16.tar.bz2",
                  "d54561979bd2e08a51e7dbd99ac36bb47564e089eefd403636dbca93e811bba2",
                  ["vocals.fp16.onnx", "accompaniment.fp16.onnx"]),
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
    # Kokoro: o modelo em ONNX e a lista de símbolos (do repositório original), mais o estilo de cada voz brasileira
    "kokoro": (_HF, [
        ("onnx-community/Kokoro-82M-v1.0-ONNX/resolve/1939ad2a8e416c0acfeecc08a694d14ef25f2231/onnx/model.onnx", "model.onnx",
         "8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb", 325532232),
        ("hexgrad/Kokoro-82M/resolve/f3ff3571791e39611d31c381e3a41a3af07b4987/config.json", "config.json",
         "5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f", 2351),
        *((f"onnx-community/Kokoro-82M-v1.0-ONNX/resolve/1939ad2a8e416c0acfeecc08a694d14ef25f2231/voices/{v}.bin", f"{v}.bin", sha, 522240)
          for v, sha in (("pf_dora", "3da7b5b2d91847ebf5646f57631af6ececae3c29a89cd300f06edf9aa6cfe9ee"),
                         ("pm_alex", "0175c753f59c54e7fd5a995bedef0c5ff2fb67e0043dd3dcb2ae74ec2acbeb2a"),
                         ("pm_santa", "8b012db3185778afe2e45a62cbad69db73021774fe68dda634bcc748a982eede"))),
    ]),
    # Piper: cada voz é um modelo separado, baixado só quando alguém a usa
    **{f"piper-{v}": (_HF + f"rhasspy/piper-voices/resolve/97f2183611472245675bc257b5849a85ad0e853e/pt/pt_BR/{v}/medium/", [
        (f"pt_BR-{v}-medium.onnx", f"{v}.onnx", sha, 63221984),
        (f"pt_BR-{v}-medium.onnx.json", f"{v}.json", sha_cfg, tam_cfg),
    ]) for v, sha, sha_cfg, tam_cfg in (
        ("cadu", "d5a662e3f606d5a49dd29ba9ce90c304ae45dd9543f8b0c773bcb0de282499de", "28c27ae86debf5e304176c5be533bbb3a483e456f42272eeb7dbfede48dae741", 6256),
        ("edresson", "823497d58c9af5972a5008a5aed25c25d73e6ad31413342a73993803967c0c6a", "44b9910549f9530e924049b8ef659d73f9d2f9ab50fd3a0b220c4a8736030652", 6349),
        ("faber", "75e913eb463db0b6ac7ddf68d3e4c9ac19ace36dc3b710a81039b448352b8ffc", "6b6801319e5a70aa4d75c63343515f55d1cd671ecd1ac511586bc16216812261", 6257),
        ("jeff", "82ddcdb01a0342f078bd89ce2815eda27185818d15e15f06fb9a72ac3bce94e1", "8dc6e33760a02bc217ae83f8a8ede973c08b0e46c240f48f7f9fb9f0dbe45e0b", 6256),
    )},
    # Qwen3-TTS 0.6B CustomVoice para processador (talker em 8 bits) e o decodificador de som, de outro repositório
    "qwen": (_HF + "NeuralCodecs/", [
        *(("Qwen3-TTS-12Hz-0.6B-CustomVoice-ONNX/resolve/f865f95b480b775c9e276bd0b8e77b3f8538b208/cpu_int8/" + a, a, sha, tam) for a, sha, tam in (
            ("config.json", "a4e85a5dee76ed62271224e6c87468216834feb176af525df2456ba51789f863", 3424),
            ("vocab.json", "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910", 2776833),
            ("merges.txt", "599bab54075088774b1733fde865d5bd747cbcc7a547c5bc12610e874e26f5e3", 1671839),
            ("codec_embed.onnx", "12174b6c06b391e370612f608b2bd60251dfe57232c6002bcb6e8b32697d91f7", 12584726),
            ("code_predictor.onnx", "e7112c61464d60ece5e40f348e7b515e24d3e1e8250f09da89b060ba24069572", 580795611),
            ("talker.onnx", "d7c7f2106cffb5300991595f221af0d71efec9eaafa4473fbf52ccdcfe3cf7e9", 516580991),
            ("text_embed.onnx", "4234f533a14943d5f355ab32aa2f270683ef4561bf66a0f4f9a674525a28988c", 1269848639))),
        ("Qwen3-TTS-12Hz-Codec-ONNX/resolve/14285f34133ca914aa7c474c9cdf1b4f5533967b/vocoder.onnx", "vocoder.onnx",
         "7120782e9c92ee2cf5a9f7a950d3bd6d6b5b0d9156b8a1c060a100e627a8e10f", 457907805),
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


def tamanho_voz(nome):
    """Bytes que ainda faltam baixar para essa voz."""
    return sum(tam for _, a, _, tam in _VOZES[nome][1] if not ((PASTA / nome / a).is_file() and (PASTA / nome / a).stat().st_size == tam))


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
