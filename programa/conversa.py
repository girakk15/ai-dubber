# -*- coding: utf-8 -*-
"""Quem fala em cada vez.

Com uma voz para cada pessoa ligada, o som do vídeo decide (ouvir.py, em _pelo_som): cada voz é uma pessoa, e o tom
dela diz homem ou mulher quando é claro. O que vem abaixo é o caminho só pelo texto, quando o som não vem.

A legenda marca onde outra pessoa começa (legenda.py). O trecho entre duas marcas é uma "vez". Três pistas dizem de
quem é cada vez:
- duas vezes seguidas quase nunca são da mesma pessoa (só quando a legenda errou a marca);
- os nomes: quem diz “I'm Nicole”, quem é chamado (“Thanks, John”: quem fala não é o John, e o John costuma responder);
- o jeito de cada pessoa: quem pergunta, quem fala comprido, as palavras que cada uma usa.
O jeito é aprendido no próprio vídeo: começa por grupos de vezes parecidas e refina algumas vezes, sempre pelo caminho
mais provável (Viterbi). Os pesos foram medidos em duas entrevistas marcadas à mão: 91% e 95% das vezes certas, contra
54% e 68% de só alternar. Sem marcas na legenda não há como separar: a pergunta e a resposta vêm na mesma frase.
A pessoa confere na tela, troca quem fala numa vez ou diz quantas pessoas são, e tudo é refeito com isso.
Uma voz para cada pessoa é opção de quem usa, desligada no começo.
"""
import math
import re
from collections import Counter

import numpy as np

import quem

MAX_PESSOAS = 6
TOM_HOMEM, TOM_MULHER = 132, 160  # Hz: até aqui é voz de homem, daqui para cima de mulher (medido em 5 vídeos e 26 vozes)
PESO_JEITO, PESO_LEX, CURTA = 1.0, 0.3, 40  # o quanto o jeito de falar e as palavras de cada pessoa pesam contra a alternância
_FICA = math.log(0.1)  # a mesma pessoa em duas vezes seguidas: só quando a legenda marcou errado
# o "aham" de quem está ouvindo: sairia como uma voz atropelando a outra
_ECO = set("""yeah yes yep yup yah right okay ok mm mhm hmm mmhmm mm-hmm uh-huh uhhuh wow sure exactly true totally
absolutely really oh ah nice cool great interesting sí si claro vale exacto sim certo isso né ja genau oui""".split())


def _limpa(w):
    return re.sub(r"[^\w'-]+", "", w).lower()


def separar(palavras, trocas):
    """Divide as palavras nas vezes de falar. Devolve (palavras sem os “aham” de quem ouve, a vez de cada palavra,
    as vezes: [{ini, fim, texto, rotulo}]), em que rotulo é o nome que a legenda deu, quando deu."""
    grupos, rotulos = [[]], [None]
    marcas, k = sorted(trocas or []), 0
    for i, p in enumerate(palavras):
        while k < len(marcas) and marcas[k][0] <= p[0] + 0.05:
            if grupos[-1]:
                grupos.append([])
                rotulos.append(marcas[k][1])
            else:
                rotulos[-1] = marcas[k][1] or rotulos[-1]
            k += 1
        grupos[-1].append(i)

    def eco(g):
        return len(g) <= 3 and all(_limpa(palavras[i][2]) in _ECO for i in g)

    juntos, nomes, fora, j = [], [], set(), 0
    while j < len(grupos):
        g = grupos[j]
        # “aham” entre duas vezes da mesma pessoa: sai, e as duas voltam a ser uma só. Depois de uma pergunta, é resposta
        if juntos and j + 1 < len(grupos) and eco(g) and not palavras[juntos[-1][-1]][2].rstrip("\"'”)").endswith("?"):
            fora.update(g)
            juntos[-1] += grupos[j + 1]
            j += 2
            continue
        juntos.append(list(g))
        nomes.append(rotulos[j])
        j += 1

    saida, turnos, vezes = [], [], []
    for n, (g, rot) in enumerate(zip(juntos, nomes)):
        ps = [palavras[i] for i in g if i not in fora]
        saida += ps
        turnos += [n] * len(ps)
        vezes.append({"ini": ps[0][0] if ps else 0, "fim": ps[-1][1] if ps else 0,
                      "texto": " ".join(p[2] for p in ps), "rotulo": rot})
    return saida, turnos, vezes


# ---------------------------------------------------------------- de quem é cada vez
def _pistas(vezes, idioma):
    for v in vezes:
        v["sou"] = v["rotulo"] or quem.apresentacao(v["texto"], idioma)
        v["chama"] = sorted(quem.chamados(v["texto"]) - {v["sou"]})


def _nomes(vezes, n):
    """Os nomes de quem fala, do mais certo para o menos: quem a legenda nomeia ou se apresenta, e quem é chamado
    mais de uma vez (chamado uma vez só pode ser alguém de quem se fala: “Thanks, Mom”)."""
    certos, chamados, primeiro = Counter(), Counter(), {}
    for i, v in enumerate(vezes):
        if v["sou"]:
            certos[v["sou"]] += 1
            primeiro.setdefault(v["sou"], i)
        for c in v["chama"]:
            chamados[c] += 1
            primeiro.setdefault(c, i)
    nomes = [x for x in primeiro if certos[x] or chamados[x] >= 2]
    nomes.sort(key=lambda x: (-certos[x] * 10 - chamados[x]))
    return sorted(nomes[:n], key=lambda x: primeiro[x])


def _gauss(x, mu, var):
    return -0.5 * (math.log(2 * math.pi * var) + (x - mu) ** 2 / var)


# quem fala de si e quem fala com o outro: quem entrevista diz "você", quem responde diz "eu". "you know" é muleta
_MULETA = re.compile(r"\b(?:you know|y'know|sabe|tipo assim|o sea|tu sais|weißt du)\b", re.I)
_EU = set("i i'm i've i'd i'll me my mine myself we we're we've our us eu meu minha comigo nós nosso nossa yo mí mi "
          "nosotros nuestro je j'ai moi mon ma nous notre ich mein meine wir unser io mio mia noi".split())
_VOCE = set("you you're you've you'd you'll your yours yourself você vocês seu sua contigo tú usted ustedes tu tus "
            "vous ton ta votre du dein deine euch voi tuo tua".split())


def _tracos(v):
    """O jeito de uma vez: tamanho, se pergunta, quanto diz "eu" e quanto diz "você"."""
    ws = [w.strip(".,!?;:\"'”“()").lower() for w in _MULETA.sub(" ", v["texto"]).split()]
    n = max(1, len(ws))
    return (math.log(1 + len(ws)), sum(w in _EU for w in ws) / n, sum(w in _VOCE for w in ws) / n), 1 if "?" in v["texto"] else 0


def _viterbi(n, pontos, troca):
    """O caminho de pessoas mais provável e a nota dele. pontos[i][s]: o quanto a vez i combina com a pessoa s."""
    melhor = list(pontos[0])
    volta = []
    for i in range(1, len(pontos)):
        novo, de = [], []
        for s in range(n):
            p, r = max((melhor[r] + (_FICA if r == s else troca), r) for r in range(n))
            novo.append(p + pontos[i][s])
            de.append(r)
        melhor = novo
        volta.append(de)
    s = max(range(n), key=lambda s: melhor[s])
    nota, caminho = melhor[s], [s]
    for de in reversed(volta):
        s = de[s]
        caminho.append(s)
    return caminho[::-1], nota


def _grupos(x, n):
    """Divide as vezes em n grupos pelo jeito (k-médias), para começar de um palpite que não depende das marcas."""
    dims = len(x[0])
    media = [sum(v[d] for v in x) / len(x) for d in range(dims)]
    desvio = [max(1e-6, math.sqrt(sum((v[d] - media[d]) ** 2 for v in x) / len(x))) for d in range(dims)]
    z = [[(v[d] - media[d]) / desvio[d] for d in range(dims)] for v in x]
    dist = lambda a, b: sum((p - q) ** 2 for p, q in zip(a, b))
    centros = [max(z, key=lambda v: v[0])]  # começa pela vez mais comprida e vai pegando a mais distante
    while len(centros) < n:
        centros.append(max(z, key=lambda v: min(dist(v, c) for c in centros)))
    rot = [0] * len(z)
    for _ in range(20):
        rot = [min(range(n), key=lambda k: dist(v, centros[k])) for v in z]
        for k in range(n):
            meus = [v for v, r in zip(z, rot) if r == k]
            if meus:
                centros[k] = [sum(v[d] for v in meus) / len(meus) for d in range(dims)]
    return rot


def _decidir(vezes, n):
    """Para cada vez, o número da pessoa (0 a n-1), e o nome de cada pessoa que se sabe."""
    nomes = _nomes(vezes, n)
    de_nome = {x: k for k, x in enumerate(nomes)}
    troca = math.log((1 - math.exp(_FICA)) / max(1, n - 1))
    tracos = [_tracos(v) for v in vezes]
    cont, perg = [t[0] for t in tracos], [t[1] for t in tracos]
    dims = len(cont[0])
    geral_mu = [sum(c[d] for c in cont) / len(cont) for d in range(dims)]
    geral_var = [max(1e-4, sum((c[d] - geral_mu[d]) ** 2 for c in cont) / len(cont)) for d in range(dims)]
    termos = [Counter(re.findall(r"[^\W\d_]{4,}", v["texto"].lower())) for v in vezes]
    # numa fala curtinha (“Wow.”, “so good.”) o jeito é só ruído: ali vale mais a alternância
    certeza = [min(1.0, len(v["texto"].split()) / CURTA) for v in vezes]
    geral = sum(termos, Counter())
    total_geral, vocab = sum(geral.values()) or 1, len(geral) or 1

    def nomes_combinam(i, s):
        v, p = vezes[i], 0.0
        if v["sou"] in de_nome:
            p += 0 if de_nome[v["sou"]] == s else (-14 if v["rotulo"] else -10)
        for c in v["chama"]:
            if de_nome.get(c) == s:
                p -= 4  # quem chama o John não é o John
        if i:
            for c in vezes[i - 1]["chama"]:
                if c in de_nome and de_nome[c] != s:
                    p -= 1.5  # quem foi chamado costuma responder
        return p

    fixo = [[nomes_combinam(i, s) for s in range(n)] for i in range(len(vezes))]

    def pontuar(rotulos):
        jeito = []
        for s in range(n):
            meus = [i for i, r in enumerate(rotulos) if r == s]
            q, k = len(meus), 3  # k: o quanto o jeito de todo mundo pesa, para quem tem poucas vezes
            mu = [(sum(cont[i][d] for i in meus) + k * geral_mu[d]) / (q + k) for d in range(dims)]
            var = [max(geral_var[d] * 0.05, (sum((cont[i][d] - mu[d]) ** 2 for i in meus) + k * geral_var[d]) / (q + k)) for d in range(dims)]
            pq = min(0.95, max(0.05, (sum(perg[i] for i in meus) + 1) / (q + 2)))
            palavras = sum((termos[i] for i in meus), Counter())
            jeito.append((mu, var, pq, palavras, sum(palavras.values())))
        pontos = []
        for i in range(len(vezes)):
            linha = []
            for s, (mu, var, pq, palavras, tot) in enumerate(jeito):
                p = sum(_gauss(cont[i][d], mu[d], var[d]) for d in range(dims)) + math.log(pq if perg[i] else 1 - pq)
                lex, proprio = 0.0, rotulos[i] == s  # a própria vez não conta para o jeito dela: senão ela só se confirma
                tot_s = tot - (sum(termos[i].values()) if proprio else 0)
                for w, c in termos[i].items():
                    cs = palavras[w] - (c if proprio else 0)
                    lex += c * (math.log((cs + 0.5) / (tot_s + 0.5 * vocab)) - math.log((geral[w] + 0.5) / (total_geral + 0.5 * vocab)))
                linha.append(certeza[i] * (PESO_JEITO * p + max(-3.0, min(3.0, PESO_LEX * lex))) + fixo[i][s])
            pontos.append(linha)
        return pontos

    def refinar(rotulos):
        nota = -math.inf
        for _ in range(8):
            pontos = pontuar(rotulos)
            novos, nota = _viterbi(n, pontos, troca)
            if novos == rotulos:
                break
            rotulos = novos
        return rotulos, nota, pontos

    # começa pelos grupos de jeito parecido, não pela alternância: medido em entrevistas marcadas à mão, partir da
    # alternância prende o resultado nas trocas que a legenda errou. Os nomes entram no refinamento
    rotulos, _, pontos = refinar(_grupos(cont, n))
    for s in set(range(n)) - set(rotulos):  # a pessoa disse quantas são: ninguém fica sem nenhuma vez
        conta = Counter(rotulos)
        i = max((i for i in range(len(vezes)) if conta[rotulos[i]] > 1), key=lambda i: pontos[i][s] - pontos[i][rotulos[i]], default=None)
        if i is not None:
            rotulos[i] = s
    return rotulos, {de_nome[x]: x for x in nomes}


# ---------------------------------------------------------------- o projeto
def _contar(proj, nomes=None, renumerar=False):
    """Refaz a lista de pessoas a partir das vezes e passa a pessoa de cada vez para as falas dela.
    renumerar: A é quem fala primeiro, B a segunda... (na correção à mão, as letras não mudam de lugar)."""
    vezes, antes = proj["vezes"], {p["id"]: p for p in proj.get("pessoas") or []}
    usadas = {s["turno"] for s in proj["falas"]}
    ordem = list(dict.fromkeys(v["pessoa"] for k, v in enumerate(vezes) if k in usadas))
    if not renumerar:
        ordem.sort()
    novo = {p: k for k, p in enumerate(ordem)}
    for v in vezes:
        v["pessoa"] = novo.get(v["pessoa"], 0)
    for s in proj["falas"]:
        s["pessoa"] = vezes[s["turno"]]["pessoa"]
    letras = Counter()
    for s in proj["falas"]:
        letras[s["pessoa"]] += len(s["orig"])
    total = sum(letras.values()) or 1
    pessoas = []
    for velho, k in sorted(novo.items(), key=lambda x: x[1]):
        if renumerar:  # tudo refeito: a letra de antes era de outra divisão
            nome = (nomes or {}).get(velho)
            tom = quem.genero_do_nome(nome) or (proj.get("tom0") if k == 0 else None)
        else:
            nome, tom = (antes.get(velho) or {}).get("nome"), (antes.get(velho) or {}).get("tom")
        suas = [v["texto"] for i, v in enumerate(vezes) if v["pessoa"] == k and i in usadas]
        amostra = max(suas[:6], key=len, default="")
        pessoas.append({"id": k, "hz": None, "tom": tom, "nome": nome, "parte": round(letras[k] / total, 3),
                        "amostra": amostra[:180] + ("…" if len(amostra) > 180 else "")})
    proj["pessoas"] = pessoas or [{"id": 0, "hz": None, "tom": proj.get("tom0"), "nome": None, "parte": 1.0, "amostra": ""}]
    proj["quantas"] = len(proj["pessoas"])
    return novo


def tem_marcas(proj):
    """Se a legenda marca quando muda quem fala: sem isso, não há como separar as pessoas pelo texto."""
    usadas = {s["turno"] for s in proj["falas"]}
    return len(usadas) >= 2


def quantas_achou(vezes):
    """Quantas pessoas o texto mostra: uma sem nenhuma troca; duas numa conversa; mais quando há mais nomes."""
    if sum(1 for v in vezes if v["texto"]) < 2:
        return 1
    return max(2, min(MAX_PESSOAS, len(_nomes(vezes, MAX_PESSOAS))))


def _pelo_som(proj, idioma, n):
    """Com o som (ouvir.py): as vezes de falar são refeitas onde a voz muda, e cada pessoa é uma voz. A legenda só
    entra com os nomes. O tom de cada voz diz se é homem ou mulher e ajuda a escolher a voz da dublagem."""
    import conhecidas
    import ouvir
    import texto as tx
    som, pal = proj["som"], proj["palavras"]
    r, k = ouvir.agrupar(som, n, conhecidas.impressoes(), conhecidas.JANELA, conhecidas.MESMA)
    if not n:
        proj["quantas_som"] = k
    voz = ouvir.por_palavra(pal, som, r, k)
    trocas = [(p[0], None) for i, p in enumerate(pal) if i and voz[i] != voz[i - 1]]
    palavras, turnos, vezes = separar(pal, trocas)
    inicio = [p[0] for p in pal]
    for v in vezes:  # a pessoa da vez: a da maioria das palavras dela (um "aham" do outro no meio não conta)
        de = [voz[i] for i in range(len(pal)) if v["ini"] <= inicio[i] <= v["fim"]]
        v["pessoa"] = Counter(de).most_common(1)[0][0] if de else 0
    proj["vezes"] = vezes
    proj["falas"] = tx.montar_falas(palavras, turnos, sem_espaco=idioma in tx.SEM_ESPACO)
    _pistas(vezes, idioma)
    nomes = {}
    for s in range(k):  # o nome de quem se apresenta, se for sempre a mesma voz
        sou = Counter(v["sou"] for v in vezes if v["pessoa"] == s and v["sou"])
        if sou and sou.most_common(1)[0][0] not in nomes.values():
            nomes[s] = sou.most_common(1)[0][0]
    novo = _contar(proj, nomes, renumerar=True)
    centros = ouvir._centros(som["emb"], r, k)
    contas = np.bincount(r, minlength=k)
    som["centros"] = {k2: centros[velho] for velho, k2 in novo.items()}  # a impressão da voz de cada pessoa
    som["janelas"] = {k2: int(contas[velho]) for velho, k2 in novo.items()}
    hz = ouvir.tons(som, r, k)
    for velho, k2 in novo.items():
        p = next(x for x in proj["pessoas"] if x["id"] == k2)
        if hz.get(velho):
            p["hz"] = round(hz[velho])
            # o tom da voz vale mais que o nome ou o canal, quando é claro. Entre os dois fica a pista de antes: voz de
            # mulher mais grave (ou rouca) e de homem mais aguda se misturam ali
            if hz[velho] >= TOM_MULHER:
                p["tom"] = "f"
            elif hz[velho] <= TOM_HOMEM:
                p["tom"] = "m"
    conhecidas.reconhecer(proj)  # quem já foi ouvido em outro vídeo ganha o nome, o gênero e a voz de antes


def dividir(proj, idioma, n=None):
    """Decide de quem é cada vez. n: quantas pessoas, quando quem usa disse; None = o programa acha."""
    if proj.get("som") is not None:
        return _pelo_som(proj, idioma, n)
    vezes = proj["vezes"]
    if "sou" not in (vezes[0] if vezes else {"sou": 1}):
        _pistas(vezes, idioma)
    proj.setdefault("quantas_achou", quantas_achou(vezes))
    n = max(1, min(MAX_PESSOAS, n or proj["quantas_achou"]))
    if n > 1 and not tem_marcas(proj):
        raise ValueError("A legenda deste vídeo não marca quando muda quem fala, então não dá para separar as pessoas.")
    if n == 1 or len(vezes) < 2:
        rotulos, nomes = [0] * len(vezes), {}
        sou = {v["sou"] for v in vezes if v["sou"]}
        if len(sou) == 1:
            nomes = {0: sou.pop()}
    else:
        rotulos, nomes = _decidir(vezes, n)
    for v, r in zip(vezes, rotulos):
        v["pessoa"] = r
    _contar(proj, nomes, renumerar=True)


def mudar_vez(proj, k, pessoa):
    """Quem usa disse de quem é a vez k. pessoa = None: uma pessoa nova."""
    vezes = proj["vezes"]
    if not 0 <= k < len(vezes):
        raise ValueError("Essa fala não existe.")
    ids = {p["id"] for p in proj["pessoas"]}
    if pessoa is None:
        if len(ids) >= MAX_PESSOAS:
            raise ValueError(f"São no máximo {MAX_PESSOAS} pessoas.")
        pessoa = max(ids) + 1
        proj["pessoas"].append({"id": pessoa, "hz": None, "tom": None, "nome": None, "parte": 0, "amostra": ""})
    elif pessoa not in ids:
        raise ValueError("Essa pessoa não existe.")
    vezes[k]["pessoa"] = pessoa
    _contar(proj)


def _numero(letra):
    return ord(letra) - 65 if len(letra) == 1 else int(letra[1:]) - 1


def aplicar_ia(proj, traduzidas, pessoas_ia=None):
    """A IA da tradução disse quem fala em cada fala: vale mais que o palpite pela legenda, porque ela entende a conversa.
    traduzidas: o que texto.aplicar_resposta devolveu. pessoas_ia: {letra: (gênero, descrição)} da linha "Pessoas:".
    Muda as falas e as vezes do projeto (a tela de conferir mostra o que a IA disse) e devolve as pessoas novas."""
    letra_de = {}
    for s in traduzidas:
        if s.get("letra_ia") and not s.get("pedaco"):  # numa fala dividida, a pessoa da fala é a da primeira parte
            for n in range(s["de"], s["ate"] + 1):
                letra_de[n - 1] = s["letra_ia"]
    if not letra_de:
        return set()
    antes = {p["id"] for p in proj["pessoas"]}
    falas = proj["falas"]
    # com o som, quem fala já veio das vozes: a IA só diz quem é cada pessoa e divide a fala com pergunta e resposta
    som = proj.get("som") is not None
    for i, s in enumerate(falas):
        if i in letra_de and not som:
            s["pessoa"] = min(_numero(letra_de[i]), MAX_PESSOAS - 1)
    # a vez de falar se divide onde a IA disse que mudou quem fala
    grupos = []
    for s in falas:
        if grupos and grupos[-1][0] == (s["turno"], s["pessoa"]):
            grupos[-1][1].append(s)
        else:
            grupos.append(((s["turno"], s["pessoa"]), [s]))
    velhas, vezes = proj["vezes"], []
    for k, ((t, p), ss) in enumerate(grupos):
        v = velhas[t] if t < len(velhas) else {}
        vezes.append({"ini": ss[0]["ini"], "fim": ss[-1]["fim"], "texto": " ".join(x["orig"] for x in ss), "pessoa": p,
                      "rotulo": v.get("rotulo"), "sou": v.get("sou"), "chama": v.get("chama", [])})
        for x in ss:
            x["turno"] = k
    proj["vezes"] = vezes
    for p in range(MAX_PESSOAS):  # as pessoas que a IA apresentou ganham lugar, com o gênero e o papel que ela disse
        if p not in {x["id"] for x in proj["pessoas"]} and any(s["pessoa"] == p for s in falas):
            proj["pessoas"].append({"id": p, "hz": None, "tom": None, "nome": None, "parte": 0, "amostra": ""})
    for letra, (genero, desc) in (pessoas_ia or {}).items():
        p = next((x for x in proj["pessoas"] if x["id"] == _numero(letra)), None)
        if p:
            claro = p.get("hz") and not TOM_HOMEM < p["hz"] < TOM_MULHER  # o tom da voz já disse homem ou mulher
            p["tom"] = p["tom"] if claro else genero or p["tom"]
            papel = re.sub(r"(?i)\b(?:homem|mulher|masculino|feminino|man|woman|male|female)\b[,;]?\s*", "", desc).strip(" ,.;")
            if papel and not p.get("nome"):
                p["nome"] = papel[:1].upper() + papel[1:30]
    novo = _contar(proj)
    for s in traduzidas:  # as partes de uma fala dividida seguem a numeração nova
        if s.get("pedaco") is not None and s.get("letra_ia"):
            s["pessoa_ia"] = novo.get(min(_numero(s["letra_ia"]), MAX_PESSOAS - 1))
    proj["quem_ia"] = True
    return {p["id"] for p in proj["pessoas"]} - antes


def para_tela(proj):
    """As vezes de falar, para conferir na tela: só as que viraram fala."""
    usadas = {s["turno"] for s in proj["falas"]}
    return [{"k": k, "ini": round(v["ini"], 1), "pessoa": v["pessoa"],
             "texto": v["texto"][:220] + ("…" if len(v["texto"]) > 220 else "")}
            for k, v in enumerate(proj.get("vezes") or []) if k in usadas]
