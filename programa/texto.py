# -*- coding: utf-8 -*-
"""Texto: remonta frases inteiras a partir da legenda, escreve o pedido para a IA e lê a resposta.

Uma "palavra" é uma tupla (inicio, fim, texto). Uma "fala" é um dict com
ini, fim, orig (texto original), pessoa (número) e, depois de traduzida, texto.
"""
import re
import urllib.parse

IDIOMAS = {
    "pt-BR": "Português (Brasil)", "en": "Inglês", "es": "Espanhol", "fr": "Francês", "de": "Alemão",
    "it": "Italiano", "ja": "Japonês", "ko": "Coreano", "zh": "Chinês", "ru": "Russo", "hi": "Hindi",
    "pt-PT": "Português (Portugal)",
}
# letras faladas por segundo num ritmo tranquilo (para caber no tempo da fala original)
LETRAS_S = {"ja": 7.0, "ko": 6.5, "zh": 4.5, "hi": 12.0}
SEM_ESPACO = {"ja", "zh"}


def letras_s(idioma):
    return LETRAS_S.get(idioma, 15.0)


# ---------------------------------------------------------------- frases
_FIM = re.compile(r"[.?!…。？！][\"'”’)\]]*$")
_ABREV = re.compile(r"^(?:mr|mrs|ms|dr|dra|sr|sra|st|vs|etc|prof|jr|e\.g|i\.e|[a-z])\.$", re.I)
_VIRGULA = re.compile(r"[,;:—–、，][\"'”’)]*$")
_LIGACAO = set("""and but so because then or which when while if although however that where
e mas então porque ou quando enquanto se embora porém onde
y pero entonces porque o cuando mientras si aunque donde et mais donc parce quand si ou où
und aber also weil oder wenn während obwohl ma quindi perché quando mentre se oppure""".split())
# palavras que ficam órfãs se a fala terminar nelas
_PENDURADA = set("""a an the of to in on at by for with from my your his her our their this these those and or but so
um uma o os as de do da em no na para por com meu sua e ou mas que el la los las un una del en con y
that this is are was were be i you he she we they it's i'm very really just if when que não é são está
le les des du et der die das ein eine und il lo gli di""".split())

ALVO_MAX = 13.0      # segundos: acima disso a fala é dividida
LETRAS_MAX = 230


def _limpa(w):
    return re.sub(r"[^\w']+", "", w).lower()


def _termina(w):
    return bool(_FIM.search(w)) and not _ABREV.match(w)


def palavras_de_trechos(trechos):
    """Distribui as palavras de cada trecho (ini, fim, texto) pelo tempo dele."""
    saida = []
    for ini, fim, txt in trechos:
        ws = txt.split()
        if len(ws) <= 1 and len(txt) > 24:  # japonês/chinês: não tem espaço entre palavras
            ws = [p for p in re.findall(r"[^、。，！？!?]+[、。，！？!?]*", txt) if p.strip()]
        if not ws:
            continue
        total = sum(len(w) + 1 for w in ws)
        t, d = ini, max(0.05, fim - ini)
        for w in ws:
            dt = d * (len(w) + 1) / total
            saida.append((t, t + dt, w))
            t += dt
    return saida


def tem_pontuacao(palavras):
    return sum(1 for p in palavras if _termina(p[2])) * 40 >= len(palavras)


def sem_muletas(palavras):
    """Tira "um", "uh"... do inglês: o tradutor leria como palavra de verdade."""
    saida = []
    for a, b, w in palavras:
        if re.fullmatch(r"(?:u+m+|u+h+m*|erm*|hmm+)[,.…]*", w, re.I):
            if saida and _termina(w) and not _termina(saida[-1][2]):  # não perde o ponto final
                saida[-1] = (saida[-1][0], saida[-1][1], saida[-1][2].rstrip(",;") + ".")
            continue
        saida.append((a, b, w))
    return saida or palavras


def pontuar_ingles(palavras):
    """Legenda automática sem pontos: um modelo pequeno devolve pontos, vírgulas e maiúsculas."""
    import sherpa_onnx as so
    from recursos import obter
    d = obter("pontuacao")
    modelo = so.OnlinePunctuation(so.OnlinePunctuationConfig(model_config=so.OnlinePunctuationModelConfig(
        cnn_bilstm=str(d / "model.int8.onnx"), bpe_vocab=str(d / "bpe.vocab"))))
    saida, k = [], 0
    while k < len(palavras):
        bloco = palavras[k:k + 180]
        res = modelo.add_punctuation_with_case(" ".join(p[2].lower() for p in bloco)).split()
        # só aceita se for palavra por palavra a mesma coisa: nunca perde nem inventa texto
        if len(res) == len(bloco) and all(_limpa(a) == _limpa(b[2]) for a, b in zip(res, bloco)):
            novo = [(p[0], p[1], r) for p, r in zip(bloco, res)]
        else:
            novo = list(bloco)
        if k + 180 < len(palavras):  # recomeça numa frase inteira, para o corte do bloco não virar ponto
            fins = [i for i, p in enumerate(novo[:-12]) if _termina(p[2])]
            if fins and fins[-1] > 40:
                novo = novo[:fins[-1] + 1]
        saida += novo
        k += len(novo)
    return saida


def _cortar(ps):
    """Divide uma frase longa no lugar mais natural (vírgula, pausa, conjunção) e nunca numa palavra solta."""
    dur, letras = ps[-1][1] - ps[0][0], sum(len(p[2]) + 1 for p in ps)
    if len(ps) < 4 or (dur <= ALVO_MAX and letras <= LETRAS_MAX):
        return [ps]
    melhor, nota_m = len(ps) // 2, -1e9
    for i in range(2, len(ps) - 1):
        feito = (ps[i][0] - ps[0][0]) / max(dur, 0.1)
        nota = -5.0 * abs(feito - 0.5)
        if _termina(ps[i - 1][2]):
            nota += 6
        elif _VIRGULA.search(ps[i - 1][2]):
            nota += 3
        nota += 3 * min(1.0, max(0.0, ps[i][0] - ps[i - 1][1]))
        if _limpa(ps[i][2]) in _LIGACAO:
            nota += 1.5
        if _limpa(ps[i - 1][2]) in _PENDURADA:
            nota -= 5
        if nota > nota_m:
            melhor, nota_m = i, nota
    return _cortar(ps[:melhor]) + _cortar(ps[melhor:])


def montar_falas(palavras, turnos=None, sem_espaco=False):
    """Junta as palavras em frases completas, separando quando muda a vez de falar.
    turnos: para cada palavra, o número da vez (conversa.py). Cada fala guarda o seu em "turno"; a pessoa vem depois."""
    if not palavras:
        return []
    quem = list(turnos) if turnos else [0] * len(palavras)
    # a troca de pessoa quase sempre cai entre frases: puxa a fronteira até o ponto mais próximo
    i = 1
    while i < len(palavras):
        if quem[i] != quem[i - 1] and not _termina(palavras[i - 1][2]):
            for d in (1, -1, 2, -2, 3, -3):
                j = i + d
                if 0 < j < len(palavras) and _termina(palavras[j - 1][2]):
                    faixa = range(i, j) if d > 0 else range(j, i)
                    novo = quem[i - 1] if d > 0 else quem[i]
                    if d > 0 and any(quem[x] != quem[i] for x in faixa):
                        continue
                    if d < 0 and any(quem[x] != quem[i - 1] for x in faixa):
                        continue
                    for x in faixa:
                        quem[x] = novo
                    i = max(i, j)
                    break
        i += 1

    frases, atual = [], [0]
    for i in range(1, len(palavras)):
        a, b = palavras[i - 1], palavras[i]
        pausa = b[0] - a[1]
        if quem[i] != quem[i - 1] or _termina(a[2]) or \
                (pausa > 1.5 and _limpa(a[2]) not in _PENDURADA) or pausa > 4:
            frases.append(atual)
            atual = []
        atual.append(i)
    frases.append(atual)

    junta = "" if sem_espaco else " "
    falas = []
    for f in frases:
        for ps in _cortar([palavras[i] for i in f]):
            falas.append({"ini": ps[0][0], "fim": ps[-1][1], "pessoa": 0, "turno": quem[f[0]],
                          "orig": junta.join(p[2] for p in ps)})
    # frases curtinhas seguidas da mesma vez de falar ficam juntas: a entonação sai contínua
    saida = [falas[0]]
    for s in falas[1:]:
        a = saida[-1]
        pequeno = min(a["fim"] - a["ini"], s["fim"] - s["ini"]) < 3.0
        if a["turno"] == s["turno"] and s["ini"] - a["fim"] < 0.5 and pequeno \
                and s["fim"] - a["ini"] < 10 and len(a["orig"]) + len(s["orig"]) < LETRAS_MAX:
            a["orig"] += junta + s["orig"]
            a["fim"] = s["fim"]
        else:
            saida.append(s)
    return saida


# ---------------------------------------------------------------- pedido para a IA
FALAS_POR_PARTE = 160
LINK_MAX = 14500      # tamanho das falas de uma parte dentro de um link (o pedido vai escrito no endereço do chat)
_ESTILO_BR = """- Use o português falado no Brasil, do jeito que se conversa: "a gente", "pra", "tá", "dá pra ver". Só fique mais formal se o vídeo for formal.
"""
# os números altos não se confundem com os das falas, se a IA repetir o exemplo
_EXEMPLO_BR = """
<exemplo>
[9001 | A | até 45 letras] So, um, what you wanna do is take about
[9002 | A | até 55 letras] five pounds off and, you know, keep your back straight.
[9003 | B | até 20 letras] Piece of cake!
[9004 | A | até 45 letras] The lumber spine should stay neutral.
Resposta:
{pessoas}[9001-9002{a}] Tira umas cinco libras e mantém as costas retas.
[9003{b}] Moleza!
[9004{a}] A coluna lombar tem que ficar neutra.
(A frase partida virou uma só, as muletas saíram, a expressão ganhou equivalente e "lumber" era "lumbar".)
</exemplo>
"""


def _exemplo(com_quem):
    return _EXEMPLO_BR.format(pessoas="Pessoas: A = homem, instrutor; B = mulher, aluna\n" if com_quem else "",
                              a=" | A" if com_quem else "", b=" | B" if com_quem else "")


def limite_letras(s, prox_ini, idioma):
    vaga = max(s["fim"], min(prox_ini, s["fim"] + 1.0)) - s["ini"]
    return max(12, int(round(vaga * letras_s(idioma) * 0.98 / 5) * 5))


def letra_pessoa(n):
    return chr(65 + n) if n < 26 else f"P{n + 1}"


def partes(falas, tam=FALAS_POR_PARTE):
    """Intervalos (primeira, última) de cada parte; cada uma termina em fim de frase sempre que der."""
    pesos = [len(urllib.parse.quote(s["orig"])) + 50 for s in falas]
    # divide por igual, para não sobrar uma última parte com duas falas
    alvo = min(LINK_MAX, sum(pesos) / max(1, -(-sum(pesos) // LINK_MAX)) + max(pesos, default=0))
    saida, a, n = [], 0, len(falas)
    while a < n:
        b, peso = a + 1, pesos[a]
        while b < n and b - a < tam and peso + pesos[b] <= alvo:
            peso += pesos[b]
            b += 1
        if n - b < min(25, tam // 2) and sum(pesos[a:]) <= LINK_MAX:
            b = n
        elif b < n:
            for j in range(b, max(a + 1, b - 15), -1):
                if _termina(falas[j - 1]["orig"].split()[-1]):
                    b = j
                    break
        saida.append((a + 1, b))
        a = b
    return saida


def pedido_ia(falas, titulo, idioma, pessoas=None, canal="", parte=0, so=None, quem=None):
    """Texto pronto para colar no chat. `so` = lista de números que ainda faltam.
    quem: com uma voz para cada pessoa, a IA confirma quem fala. {"marcas": a legenda marca as trocas?,
    "letras": {número: letra} do que a IA já respondeu, "pessoas": {letra: descrição} do que ela já disse}."""
    lista = partes(falas)
    a, b = lista[parte]
    numeros = list(so) if so else list(range(a, b + 1))
    nome = IDIOMAS.get(idioma, idioma)
    letras = (quem or {}).get("letras") or {}
    letra = lambda n: letras.get(n) or letra_pessoa(falas[n - 1]["pessoa"])
    grupo = []
    for p in pessoas or []:
        tom = {"m": "voz grave, provavelmente homem", "f": "voz aguda, provavelmente mulher"}.get(p.get("tom"), "")
        grupo.append(f"{letra_pessoa(p['id'])} = pessoa {p['id'] + 1}" + (f" ({tom})" if tom else ""))
    if quem and quem.get("pessoas"):  # o que a IA já disse nas partes anteriores vale mais
        grupo = [f"{k} = {v}" for k, v in sorted(quem["pessoas"].items())]
    tem_quem = ("Quem fala: " + "; ".join(grupo) + ". Confirme pelo contexto e acerte a concordância de gênero.\n"
                if grupo else "")
    linhas = []
    for n in numeros:
        s = falas[n - 1]
        prox = falas[n]["ini"] if n < len(falas) else s["fim"] + 2
        linhas.append(f"[{n} | {letra(n)} | até {limite_letras(s, prox, idioma)} letras] {s['orig']}")
    antes = ""
    if numeros[0] > 1:
        de = range(max(1, numeros[0] - 4), numeros[0])
        ctx = " ".join((f"{letra(n)}: " if quem else "") + falas[n - 1]["orig"] for n in de)
        antes = f"<contexto>\nFalas logo antes, só para você se situar (não traduza): {ctx}\n</contexto>\n\n"
    if quem and quem.get("som"):  # quem fala veio das vozes no áudio: a IA mantém, e só diz quem é cada uma
        regra_quem = """
6. Quem fala
- A letra de cada fala diz quem fala, e a voz de cada pessoa é diferente. Ela veio das vozes no áudio do vídeo e quase sempre está certa: mantenha a letra de cada fala.
- Se tiver certeza de que duas pessoas falam na mesma fala, escreva o número duas vezes, uma linha para cada pessoa, na ordem em que falam.
"""
    elif quem:
        sem = not quem.get("marcas")
        regra_quem = f"""
6. Quem fala
- A letra de cada fala diz quem fala, e a voz de cada pessoa é diferente. {"A legenda não marca quem fala, então todas vieram com A." if sem else "Ela veio da legenda e pode estar errada, mais ainda nas falas curtas e logo depois de uma troca."} Descubra pelo contexto quem diz cada fala: quem pergunta, quem responde, quem é chamado pelo nome, quem fala de si.
- {"Se na mesma fala uma pessoa pergunta e outra responde, escreva o número duas vezes, uma linha para cada pessoa, na ordem em que falam." if sem else "Se tiver certeza de que duas pessoas falam na mesma fala, escreva o número duas vezes, uma linha para cada pessoa, na ordem em que falam."}
- Cada pessoa tem uma letra só, do começo ao fim. Letra nova (C, D...) só para quem ainda não falou.
"""
    if quem:
        formato = f"""Responda só com as falas, dentro de um bloco de código. Na primeira linha, quem é cada pessoa: a letra, homem ou mulher, e o papel ou o nome. Depois, uma fala por linha: o número entre colchetes, a letra de quem fala e o texto, sem o limite.
Pessoas: A = homem, apresentador; B = mulher, convidada
[{numeros[0]} | A] texto
[{numeros[0] + 1} | B] texto"""
    else:
        regra_quem = ""
        formato = f"""Responda só com as falas, uma por linha, dentro de um bloco de código: o número entre colchetes e o texto, sem a letra da pessoa nem o limite.
[{numeros[0]}] texto
[{numeros[0] + 1}] texto"""
    ex1, ex2 = numeros[0], numeros[0] + 1
    # nada depois das falas pode começar com número entre colchetes: ler_resposta tomaria por tradução
    return f"""Você é roteirista de dublagem. Adapte as falas de um vídeo para {nome}. Uma voz sintética vai ler sua resposta em voz alta, no tempo das falas originais, e quem assiste só ouve. Por isso o texto precisa soar como alguém falando e ser entendido de primeira.

<video>
Título: {titulo}
{f'Canal: {canal}{chr(10)}' if canal else ''}{tem_quem}</video>

<regras>
Se duas regras brigarem, vale a que vem primeiro.

1. Sentido
- Leia todas as falas antes de escrever. Passe tudo o que a pessoa quis dizer, sem inventar nem explicar a mais.
- A transcrição é automática: corrija pelo contexto palavras ouvidas errado, nomes e termos técnicos. Se um nome de pessoa não der para reconhecer, deixe de fora em vez de adivinhar.
- Dê a cada termo técnico o nome usado por profissionais da área, sempre o mesmo.

2. Frases inteiras
- Cada linha vira um áudio separado, então toda linha fecha a ideia e termina em ponto, "?" ou "!". Quando a frase continua na fala seguinte da mesma pessoa, junte as duas (no máximo 3) num intervalo: [{ex1}-{ex2}] frase inteira.
- Frases já completas ficam cada uma no seu número, para a voz não sair do tempo da imagem.
- Todo número aparece uma vez, sozinho ou num intervalo.

3. Tempo
- "até N letras" conta os espaços e é o que a voz consegue dizer sem correr. Num intervalo, some os limites. Se a frase natural já couber, deixe como está. Se passar, tire repetições e rodeios e prefira palavras curtas, mas mantenha os dados e o nome completo dos termos técnicos.

4. Naturalidade
- Traduza a intenção, com a frase que um falante nativo diria nessa hora. Troque expressões idiomáticas por equivalentes.
{_ESTILO_BR if idioma == 'pt-BR' else ''}- Mantenha o jeito de cada pessoa do começo ao fim. Tire gaguejos e muletas.

5. Escrita para a voz
- Números, medidas, símbolos, siglas técnicas e abreviações por extenso, como se fala.
- Só letras e pontuação comum (vírgula, ponto, "?", "!"): a pontuação vira pausa e entonação.
{regra_quem}</regras>
{_exemplo(bool(quem)) if idioma == 'pt-BR' else ''}
<formato>
{formato}
</formato>

{antes}<falas>
""" + "\n".join(linhas) + f"""
</falas>

Agora escreva a adaptação de todas as falas acima, até a {numeros[-1]}. Se não couber numa resposta, pare no fim de uma fala e continue quando eu pedir."""


# ---------------------------------------------------------------- resposta da IA
_LINHA = re.compile(r"^\W{0,3}\[\s*(\d+)\s*(?:[-–—a]\s*(\d+))?\s*(?:\|\s*(?:([A-Z]|P\d{1,2})\b)?[^\]]*)?\]\W{0,3}?\s*(.*)$")
# a fala com a letra de quem fala (só com uma voz para cada pessoa): "letra␟texto", e as partes de uma fala dividida
# entre duas pessoas separadas por ␞. Sem letra, é só o texto, como sempre foi
_QUEM, _PARTE = "\x1f", "\x1e"


def pedacos(valor):
    """[(letra ou None, texto)] de uma fala guardada."""
    saida = []
    for p in valor.split(_PARTE):
        letra, _, texto = p.rpartition(_QUEM)
        saida.append((letra or None, texto))
    return saida


def ler_pessoas(texto):
    """A linha "Pessoas: A = homem, apresentador; B = mulher" da resposta. Devolve {letra: (gênero ou None, descrição)}."""
    texto = sem_pedido(re.sub(r"\r\n?", "\n", texto))
    m = re.search(r"(?im)^\W{0,3}pessoas\s*:\s*(.+)$", texto)
    saida = {}
    for x in re.finditer(r"\b([A-Z]|P\d{1,2})\s*[=:–-]\s*([^;\n]+)", m[1] if m else ""):
        desc = x[2].strip(" .,")
        genero = ("f" if re.search(r"(?i)\b(?:mulher|feminin\w*|female|woman|mujer|femme|frau|donna)\b", desc)
                  else "m" if re.search(r"(?i)\b(?:homem|masculin\w*|male|man|hombre|homme|mann|uomo)\b", desc) else None)
        saida[x[1]] = (genero, desc[:60])
    return saida


def _arruma(t):
    t = re.sub(r"\*\*|__|`", "", t)
    return re.sub(r"\s+", " ", t).strip()


_DO_PEDIDO = re.compile(r"\[\s*\d+\s*\|[^\]\n]*\|\s*até \d+ letras\s*\][^\n]*")


def sem_pedido(texto):
    """Se a pessoa copiou a conversa inteira, fica só o que vem depois do pedido."""
    fim = max((m.end() for m in _DO_PEDIDO.finditer(texto)), default=0)
    return texto[fim:]


def ler_resposta(texto):
    """Lê "[3] texto" ou "[3-4] texto" (e também um .srt). Devolve {(a, b): texto}."""
    texto = re.sub(r"\r\n?|[\u2028\u2029]", "\n", re.sub(r"[\ufeff\u200b\x00]", "", texto))
    texto = sem_pedido(texto)
    if re.match(r"\s*\[\s*\d", texto) and len(re.findall(r"(?m)^\s*\[\s*\d", texto)) < 2:  # alguns lugares copiam tudo numa linha só
        texto = re.sub(r"\s*(\[\s*\d+\s*(?:[-–—]\s*\d+\s*)?(?:\|[^\]]{0,12})?\])", r"\n\1", texto)
    linhas = texto.split("\n")
    falas, atual = {}, None
    if any(_LINHA.match(l.strip()) for l in linhas):
        partes = {}  # (a, b) -> [[letra, texto]]
        for l in linhas:
            l = l.strip()
            m = _LINHA.match(l)
            if m:
                a = int(m[1])
                atual = (a, int(m[2] or a))
                ja = partes.get(atual)
                if ja and m[3] and ja[-1][0] and m[3] != ja[-1][0]:  # o mesmo número com outra letra: duas pessoas na fala
                    ja.append([m[3], m[4]])
                else:  # o mesmo número de novo, com a mesma letra ou sem: a IA corrigiu, vale a última
                    partes[atual] = [[m[3], m[4]]]
            elif not l or l.startswith("```"):
                atual = None
            elif atual:
                partes[atual][-1][1] += " " + l
        for k, ps in partes.items():
            ps = [(q, _arruma(t)) for q, t in ps if _arruma(t)]
            if ps:
                falas[k] = _PARTE.join((q + _QUEM if q else "") + t for q, t in ps)
        return falas
    else:
        for k, l in enumerate(linhas):
            l = l.strip()
            if l.isdigit() and k + 1 < len(linhas) and "-->" in linhas[k + 1]:
                atual = (int(l), int(l))
                falas[atual] = ""
            elif "-->" in l:
                continue
            elif not l or l.startswith("```"):
                if atual and falas[atual]:
                    atual = None
            elif atual:
                falas[atual] += " " + l
    return {k: _arruma(v) for k, v in falas.items() if _arruma(v)}


def guardar_resposta(prontas, novas, total):
    """Soma uma resposta (pode ser só uma parte) ao que já chegou. Devolve os números que faltam."""
    for (a, b), t in sorted(novas.items()):
        if not (1 <= a <= b <= total) or b - a > 5:
            continue
        for k in [k for k in prontas if k[0] <= b and a <= k[1]]:
            del prontas[k]
        prontas[(a, b)] = t
    tem = {n for a, b in prontas for n in range(a, b + 1)}
    return [n for n in range(1, total + 1) if n not in tem]


def aplicar_resposta(falas, prontas):
    """As falas traduzidas. Cada uma guarda de que falas veio (de, ate) e, quando a IA disse, a letra de quem fala.
    Uma fala dividida entre duas pessoas vira duas, com o tempo repartido pelo tamanho de cada parte."""
    saida = []
    for (a, b), valor in sorted(prontas.items()):
        base = dict(falas[a - 1], de=a, ate=b)
        base["fim"] = falas[b - 1]["fim"]
        base["orig"] = " ".join(f["orig"] for f in falas[a - 1:b])
        ps = pedacos(valor)
        total, t = sum(len(x) for _, x in ps) or 1, base["ini"]
        for k, (letra, texto) in enumerate(ps):
            s = dict(base, texto=texto, letra_ia=letra)
            if len(ps) > 1:
                d = (base["fim"] - base["ini"]) * len(texto) / total
                s.update(ini=t, fim=t + d, pedaco=k, orig=base["orig"] if k == 0 else "")
                t += d
            saida.append(s)
    return saida


def para_voz(t):
    """Últimos retoques antes de virar voz: tira o que a voz leria estranho."""
    t = re.sub(r"\[[^\]]{0,40}\]|\([^)]{0,20}\)", " ", t)  # [música], (risos)
    t = re.sub(r"[\[(♪*#_<>{}|\])]+", " ", t)
    t = t.replace("...", "…").replace(" - ", ", ").replace(" — ", ", ").replace(" – ", ", ")
    t = re.sub(r"\s+([,.;:?!…])", r"\1", re.sub(r"\s+", " ", t)).strip(" ,;")
    if t and not re.search(r"[.?!…。？！।]$", t):
        t += "."  # sem ponto a voz termina "pendurada"
    return t


# ---------------------------------------------------------------- texto limpo para o tradutor automático
# A transcrição automática traz a fala como saiu: "What do you Do you have", "I I mean", "are are so bizarre", "cuz".
# O tradutor automático traduz isso ao pé da letra e a frase sai quebrada. A IA do chat entende sozinha; ele não.
# Só o que vai para o tradutor muda: o texto original da fala fica como veio.
_GIRIAS_EN = {"cuz": "because", "coz": "because", "'cause": "because", "cause": None, "gonna": "going to", "wanna": "want to",
              "gotta": "got to", "kinda": "kind of", "sorta": "sort of", "dunno": "don't know", "lemme": "let me",
              "gimme": "give me", "outta": "out of", "lotta": "lot of", "tryna": "trying to", "y'know": "you know",
              "ya": "you", "yall": "you all", "y'all": "you all", "'em": "them", "nah": "no", "yep": "yes", "yup": "yes"}
# palavras que começam frase de novo quando a pessoa desiste no meio ("They So people…"): nunca nome próprio
_RECOMECO = set("so do does did well and but what no yes it it's the we they he she you is are was were how why when where "
                "that this like oh okay i i'm i've there there's let's can could would should if or my our".split())


def _sem_repeticao(t):
    """“I I mean” → “I mean”; “the the” → “the”; “I'm not a I'm not a” → “I'm not a”."""
    for n in (3, 2):
        t = re.sub(r"\b(\w+(?:'\w+)?(?:\s+\w+(?:'\w+)?){%d})(?:[,\s]+\1\b)+" % (n - 1), r"\1", t, flags=re.I)
    return re.sub(r"\b(\w+(?:'\w+)?)(?:[,\s]+\1\b)+", r"\1", t, flags=re.I)


def _sem_comeco_falso(frase):
    """Tira o pedaço que a pessoa abandonou: “What do you Do you have…” → “Do you have…”. Só pedaço curto (até 4 palavras)
    seguido de uma palavra de começo de frase em maiúscula, sem pontuação entre os dois."""
    ws = frase.split()
    for i in range(1, min(5, len(ws))):
        w, antes = ws[i], ws[i - 1]
        limpa = re.sub(r"[^\w']", "", w).lower()
        if w[:1].isupper() and limpa in _RECOMECO and limpa != "i" and not re.search(r"[,.;:?!…\"]$", antes) \
                and not (limpa.startswith("i'") and w.startswith("I'")):
            return " ".join(ws[i:])
    return frase


def para_tradutor(t, idioma):
    """O texto de uma fala do jeito que o tradutor automático entende melhor."""
    t = re.sub(r"\s+", " ", t).strip()
    if idioma.split("-")[0] != "en":
        return _sem_repeticao(t)
    t = re.sub(r"(?i)(?<![\w-])(?:u+m+|u+h+|e+rm*|hmm+)(?![\w-])[,.]?\s*", "", t)  # "Uh-huh" fica
    t = re.sub(r"(?i)(^|[.?!]\s+)you know,\s*", r"\1", t)          # "You know, the…" → "The…"
    t = re.sub(r"(?i),\s*you know\s*([,.?!])", r"\1", t)            # "…the thing, you know, that" → "…the thing, that"
    t = re.sub(r"(?i),\s*like,", ",", t)

    def giria(m):
        novo = _GIRIAS_EN.get(m[0].lower())
        if not novo:
            return m[0]
        return novo[:1].upper() + novo[1:] if m[0][:1].isupper() else novo
    t = re.sub(r"(?<![\w'])'?[A-Za-z]+(?:'[A-Za-z]+)?(?![\w])", giria, t)
    t = _sem_repeticao(t)
    frases = re.split(r"(?<=[.?!…])\s+", t)
    t = " ".join(_sem_comeco_falso(f) for f in frases)
    t = re.sub(r"(^|[.?!]\s+)([a-z])", lambda m: m[1] + m[2].upper(), t)  # a frase que sobrou começa em maiúscula
    return re.sub(r"\s+([,.?!])", r"\1", t).strip() or t


# ---------------------------------------------------------------- números por extenso (só na tradução automática)
# A IA do chat já escreve "cinquenta e dois mil"; o tradutor automático devolve "52,000", no formato do inglês, e a voz
# leria "cinquenta e dois vírgula zero zero zero"
_UNI = "zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove".split()
_DEZ = [None, None] + "vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
_CEM = [None, "cento"] + "duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos".split()


def _ate_mil(n):
    if n < 20:
        return _UNI[n]
    if n < 100:
        return _DEZ[n // 10] + ("" if n % 10 == 0 else " e " + _UNI[n % 10])
    if n == 100:
        return "cem"
    return _CEM[n // 100] + ("" if n % 100 == 0 else " e " + _ate_mil(n % 100))


def extenso(n):
    """Um número inteiro por extenso, em português: 1996 → "mil novecentos e noventa e seis"."""
    if n < 1000:
        return _ate_mil(n)
    partes = []
    for valor, um, varios in ((10 ** 12, "um trilhão", "trilhões"), (10 ** 9, "um bilhão", "bilhões"),
                              (10 ** 6, "um milhão", "milhões"), (1000, "mil", "mil")):
        q, n = divmod(n, valor)
        if q:
            partes.append(um if q == 1 else f"{extenso(q)} {varios}")
    if n:
        partes.append(_ate_mil(n))
    if len(partes) == 1:
        return partes[0]
    # "e" antes do último pedaço quando ele é redondo ou menor que cem: "mil e quinhentos", "dois mil e dez"
    junta = " e " if n and (n < 100 or n % 100 == 0) else " "
    return ", ".join(partes[:-1]).replace(", ", " ") + junta + partes[-1] if n else " e ".join(partes) if len(partes) == 2 \
        else " ".join(partes)


def _num(txt):
    return int(re.sub(r"[.,\s]", "", txt))


def numeros_por_extenso(t, idioma):
    """Troca os algarismos que o tradutor automático devolveu pelas palavras. Só para o português."""
    if idioma.split("-")[0] != "pt":
        return t

    def decimal(m):
        a, b = m[1], m[2]
        return f"{extenso(_num(a))} vírgula {' '.join(_UNI[int(c)] for c in b) if b.startswith('0') else extenso(int(b))}"
    t = re.sub(r"(\d)s\b", r"\1", t)  # "os 47s" do inglês
    fracoes = {"1/2": "meio", "1/3": "um terço", "2/3": "dois terços", "1/4": "um quarto", "3/4": "três quartos"}
    t = re.sub(r"(?<![\d/])(\d+)/(\d+)(?![\d/])", lambda m: fracoes.get(m[0]) or f"{extenso(int(m[1]))} barra {extenso(int(m[2]))}", t)
    t = re.sub(r"(\d+):(\d{2})\b", lambda m: f"{extenso(int(m[1]))} e {extenso(int(m[2]))}" if int(m[2]) else extenso(int(m[1])), t)
    t = re.sub(r"\$\s?(\d{1,3}(?:[.,]\d{3})+|\d+)", lambda m: f"{extenso(_num(m[1]))} {'dólar' if _num(m[1]) == 1 else 'dólares'}", t)
    t = re.sub(r"(?<![\d.,])(\d{1,3}(?:([.,])\d{3})(?:\2\d{3})*)(?![\d]|[.,]\d)", lambda m: extenso(_num(m[1])), t)  # 52,000 e 52.000
    t = re.sub(r"(?<![\d.,])(\d+)[.,](\d{1,2})(?![\d])", decimal, t)
    t = re.sub(r"(?<![\d.,])(\d+)(?![\d])", lambda m: extenso(int(m[1])), t)
    t = re.sub(r"(\w)\s?%", r"\1 por cento", t)
    return t
