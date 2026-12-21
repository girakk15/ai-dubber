# -*- coding: utf-8 -*-
"""Assinatura digital Ed25519 (RFC 8032), só com a biblioteca padrão do Python.

O programa usa para conferir que uma versão nova foi mesmo publicada por quem tem a chave. Assinar só acontece no PC de quem
publica (instalador/montar.py); a conta não é em tempo constante, então não serve para assinar em máquinas de terceiros.
"""
import hashlib

_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _x(y, sinal):
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    if x2 == 0:
        return None if sinal else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P:
        x = x * _I % _P
    if (x * x - x2) % _P:
        return None
    return _P - x if x & 1 != sinal else x


def _soma(a, b):
    A, B = (a[1] - a[0]) * (b[1] - b[0]) % _P, (a[1] + a[0]) * (b[1] + b[0]) % _P
    C, D = 2 * a[3] * b[3] * _D % _P, 2 * a[2] * b[2] % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return E * F % _P, G * H % _P, F * G % _P, E * H % _P


def _vezes(n, p):
    q = (0, 1, 1, 0)
    while n:
        if n & 1:
            q = _soma(q, p)
        p, n = _soma(p, p), n >> 1
    return q


_GY = 4 * pow(5, _P - 2, _P) % _P
_GX = _x(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _ponto(b):
    if len(b) != 32:
        return None
    y = int.from_bytes(b, "little")
    sinal, y = y >> 255, y & ((1 << 255) - 1)
    x = _x(y, sinal) if y < _P else None
    return None if x is None else (x, y, 1, x * y % _P)


def _em_bytes(p):
    z = pow(p[2], _P - 2, _P)
    return ((p[1] * z % _P) | ((p[0] * z % _P) & 1) << 255).to_bytes(32, "little")


def _igual(a, b):
    return (a[0] * b[2] - b[0] * a[2]) % _P == 0 and (a[1] * b[2] - b[1] * a[2]) % _P == 0


def _segredo(semente):
    h = hashlib.sha512(semente).digest()
    a = int.from_bytes(h[:32], "little") & ((1 << 254) - 8) | (1 << 254)
    return a, h[32:]


def chave_publica(semente):
    return _em_bytes(_vezes(_segredo(semente)[0], _G))


def assinar(semente, msg):
    a, prefixo = _segredo(semente)
    A = _em_bytes(_vezes(a, _G))
    r = int.from_bytes(hashlib.sha512(prefixo + msg).digest(), "little") % _L
    R = _em_bytes(_vezes(r, _G))
    k = int.from_bytes(hashlib.sha512(R + A + msg).digest(), "little") % _L
    return R + ((r + k * a) % _L).to_bytes(32, "little")


def confere(publica, msg, assinatura):
    if len(assinatura) != 64:
        return False
    A, R, s = _ponto(publica), _ponto(assinatura[:32]), int.from_bytes(assinatura[32:], "little")
    if A is None or R is None or s >= _L:
        return False
    k = int.from_bytes(hashlib.sha512(assinatura[:32] + publica + msg).digest(), "little") % _L
    return _igual(_vezes(s, _G), _soma(R, _vezes(k, A)))


def mensagem(versao, url, sha256):
    """O que é assinado numa versão nova."""
    return f"ai-dubber-versao\n{versao}\n{url}\n{sha256.lower()}".encode("utf-8")
