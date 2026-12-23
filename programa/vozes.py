# -*- coding: utf-8 -*-
"""Catálogo das vozes do PC e as estrelinhas (o quanto cada voz combina com a pessoa, o vídeo e este PC)."""
import math

import voz_local as vl
from voz_qwen import IDIOMAS as _QWEN_FALA

_SO_BR = {"pt-BR"}
# tom = altura média da voz em Hz, medida nas amostras. estilo: calma, clara, animada, firme, proxima
# (id, nome, motor, arquivo, genero, tom, desc, estilo, idiomas; None = todos os do motor)
_VOZES = [
    # Supertonic 3. O nome em português é só deste programa; "arquivo" é a voz original
    ("bruno", "Bruno", "supertonic", "M1", "m", 133, "Animada e segura", {"animada", "clara", "proxima"}, None),
    ("otavio", "Otávio", "supertonic", "M2", "m", 91, "Grave, calma e séria", {"calma", "firme"}, None),
    ("caio", "Caio", "supertonic", "M3", "m", 104, "Grave, de ritmo ágil", {"firme", "clara"}, None),
    ("renato", "Renato", "supertonic", "M4", "m", 119, "Tom médio", {"clara", "proxima"}, None),
    ("heitor", "Heitor", "supertonic", "M5", "m", 89, "A mais grave", {"calma", "firme"}, None),
    ("helena", "Helena", "supertonic", "F1", "f", 193, "Calma e firme", {"calma", "firme", "clara"}, None),
    ("bia", "Bia", "supertonic", "F2", "f", 216, "Alegre e jovem", {"animada", "proxima"}, None),
    ("clara", "Clara", "supertonic", "F3", "f", 172, "Um pouco mais grave", {"clara", "firme"}, None),
    ("livia", "Lívia", "supertonic", "F4", "f", 193, "Tom médio, de ritmo ágil", {"clara", "proxima"}, None),
    ("marta", "Marta", "supertonic", "F5", "f", 167, "A mais grave delas", {"calma", "firme"}, None),
    # Kokoro: as três vozes brasileiras dele
    ("dora", "Dora", "kokoro", "pf_dora", "f", 175, "Natural e tranquila", {"calma", "clara", "proxima"}, _SO_BR),
    ("alex", "Alex", "kokoro", "pm_alex", "m", 135, "Natural, de conversa", {"clara", "proxima"}, _SO_BR),
    ("noel", "Noel", "kokoro", "pm_santa", "m", 145, "Calorosa, de Papai Noel", {"animada", "proxima"}, _SO_BR),
    # Piper: mais simples e um pouco robóticas, mas rodam em qualquer PC
    ("cadu", "Cadu", "piper", "cadu", "m", 140, "Simples e direta", {"clara", "firme"}, _SO_BR),
    ("edu", "Edu", "piper", "edresson", "m", 150, "Simples, de leitura", {"clara", "calma"}, _SO_BR),
    ("fabiana", "Fabiana", "piper", "faber", "f", 182, "Simples e clara", {"clara"}, _SO_BR),
    ("jeferson", "Jeferson", "piper", "jeff", "m", 150, "Simples, tom médio", {"clara"}, _SO_BR),
    # Qwen3-TTS: falam vários idiomas, mas cada uma nasceu em outra língua e pode ter sotaque
    ("raul", "Raul", "qwen", "ryan", "m", 121, "Firme e expressiva. Original em inglês", {"animada", "firme"}, _QWEN_FALA),
    ("igor", "Igor", "qwen", "aiden", "m", 125, "Clara e jovem. Original em inglês", {"clara", "proxima"}, _QWEN_FALA),
    ("fausto", "Fausto", "qwen", "uncle_fu", "m", 91, "Grave e madura. Original em chinês", {"calma", "firme"}, _QWEN_FALA),
    ("erico", "Érico", "qwen", "eric", "m", 160, "Animada. Original em chinês", {"animada", "proxima"}, _QWEN_FALA),
    ("diego", "Diego", "qwen", "dylan", "m", 150, "Jovem e solta. Original em chinês", {"animada", "proxima"}, _QWEN_FALA),
    ("viviane", "Viviane", "qwen", "vivian", "f", 240, "Viva e clara. Original em chinês", {"animada", "clara"}, _QWEN_FALA),
    ("serena", "Serena", "qwen", "serena", "f", 230, "Suave e calma. Original em chinês", {"calma", "proxima"}, _QWEN_FALA),
    ("ana", "Ana", "qwen", "ono_anna", "f", 250, "Leve e alegre. Original em japonês", {"animada", "proxima"}, _QWEN_FALA),
    ("sofia", "Sofia", "qwen", "sohee", "f", 260, "Doce e próxima. Original em coreano", {"proxima", "calma"}, _QWEN_FALA),
]
SEM_VOZ = {"zh", "pt-PT"}  # o chinês só teria as vozes pesadas, e o português de todas é o do Brasil
PESOS = {"leve": "Leves", "moderado": "Moderadas", "pesado": "Pesadas"}
_QUALIDADE = {"supertonic": 0.0, "kokoro": -0.2, "qwen": -0.5, "piper": -1.0}  # o quanto cada família soa natural
_AJUSTE = {"jeferson": -0.4}  # a mais difícil de entender no teste

FRASE = {
    "pt-BR": "Oi! É assim que eu vou soar no seu vídeo. Tranquilo, sem pressa, como numa conversa de verdade.",
    "en": "Hi! This is how I'll sound in your video. Relaxed, no rush, just like a real conversation.",
    "es": "¡Hola! Así voy a sonar en tu video. Tranquilo, sin prisa, como en una conversación de verdad.",
    "fr": "Salut ! Voilà comment je vais parler dans ta vidéo. Tranquillement, comme dans une vraie conversation.",
    "de": "Hallo! So klinge ich in deinem Video. Ganz entspannt, wie in einem echten Gespräch.",
    "it": "Ciao! Ecco come suonerò nel tuo video. Con calma, come in una vera conversazione.",
    "ja": "こんにちは。あなたの動画では、こんな感じで話します。ゆっくり、自然な会話のように。",
    "ko": "안녕하세요! 영상에서는 이런 목소리로 말할게요. 편안하게, 진짜 대화처럼요.",
    "ru": "Привет! Вот так я буду звучать в вашем видео. Спокойно, как в настоящем разговоре.",
    "hi": "नमस्ते! आपके वीडियो में मैं ऐसे ही बोलूँगी। आराम से, जैसे असली बातचीत में।",
}

# a amostra de cada voz é uma fala famosa de filme, a mesma do site (docs/vozes). Nos idiomas sem fala aqui, vale a FRASE
FALAS = {  # voz -> (filme, {idioma: fala})
    "helena": ("Forrest Gump", {"pt-BR": "Minha mãe sempre dizia: a vida é como uma caixa de chocolates. Você nunca sabe o que vai encontrar.",
                                "en": "My mama always said life was like a box of chocolates. You never know what you're gonna get."}),
    "bia": ("Procurando Nemo", {"pt-BR": "Continue a nadar, continue a nadar, continue a nadar, nadar, nadar!",
                                "en": "Just keep swimming, just keep swimming, just keep swimming, swimming, swimming!"}),
    "clara": ("E o Vento Levou", {"pt-BR": "Eu penso nisso amanhã. Afinal, amanhã é outro dia.",
                                  "en": "I'll think about it tomorrow. After all, tomorrow is another day."}),
    "livia": ("O Mágico de Oz", {"pt-BR": "Totó, tenho a impressão de que não estamos mais no Kansas.",
                                 "en": "Toto, I've a feeling we're not in Kansas anymore."}),
    "marta": ("A Malvada", {"pt-BR": "Apertem os cintos. Vai ser uma noite turbulenta.",
                            "en": "Fasten your seatbelts. It's going to be a bumpy night."}),
    "bruno": ("O Show de Truman", {"pt-BR": "Bom dia! E, caso eu não veja vocês: boa tarde, boa noite e boa noite!",
                                   "en": "Good morning! And in case I don't see ya, good afternoon, good evening, and good night!"}),
    "otavio": ("O Poderoso Chefão", {"pt-BR": "Vou fazer uma oferta que ele não vai poder recusar.",
                                     "en": "I'm gonna make him an offer he can't refuse."}),
    "caio": ("O Sexto Sentido", {"pt-BR": "Eu vejo gente morta. Andando por aí, como gente normal.",
                                 "en": "I see dead people. Walking around like regular people."}),
    "renato": ("De Volta para o Futuro", {"pt-BR": "Estradas? Para onde nós vamos, não precisamos de estradas.",
                                          "en": "Roads? Where we're going, we don't need roads."}),
    "heitor": ("O Senhor dos Anéis", {"pt-BR": "Um mago nunca se atrasa. Nem se adianta. Ele chega exatamente quando pretende.",
                                      "en": "A wizard is never late. Nor is he early. He arrives precisely when he means to."}),
    "dora": ("Alice no País das Maravilhas", {"pt-BR": "Não adianta voltar para ontem, porque naquela época eu era outra pessoa.",
                                              "en": "It's no use going back to yesterday, because I was a different person then."}),
    "alex": ("Clube da Luta", {"pt-BR": "A primeira regra do Clube da Luta é: você não fala sobre o Clube da Luta.",
                               "en": "The first rule of Fight Club is: you do not talk about Fight Club."}),
    "noel": ("Esqueceram de Mim", {"pt-BR": "Feliz Natal, seu animal imundo. E um feliz Ano Novo!",
                                   "en": "Merry Christmas, ya filthy animal. And a Happy New Year!"}),
    "cadu": ("Star Wars", {"pt-BR": "Que a Força esteja com você. Sempre.", "en": "May the Force be with you. Always."}),
    "edu": ("Matrix", {"pt-BR": "Você toma a pílula azul e a história acaba. Você acorda na sua cama e acredita no que quiser.",
                       "en": "You take the blue pill, the story ends. You wake up in your bed and believe whatever you want to believe."}),
    "fabiana": ("Mary Poppins", {"pt-BR": "Em todo trabalho que precisa ser feito, existe um elemento de diversão.",
                                 "en": "In every job that must be done, there is an element of fun."}),
    "jeferson": ("Gladiador", {"pt-BR": "O que fazemos em vida ecoa na eternidade.", "en": "What we do in life echoes in eternity."}),
    "raul": ("Rocky Balboa", {"pt-BR": "Não importa o quanto você bate, e sim o quanto aguenta apanhar e continuar seguindo em frente.",
                              "en": "It ain't about how hard you hit. It's about how hard you can get hit and keep moving forward."}),
    "igor": ("Coração Valente", {"pt-BR": "Eles podem tirar as nossas vidas, mas nunca vão tirar a nossa liberdade!",
                                 "en": "They may take our lives, but they'll never take our freedom!"}),
    "fausto": ("Homem-Aranha", {"pt-BR": "Com grandes poderes vêm grandes responsabilidades.", "en": "With great power comes great responsibility."}),
    "erico": ("Kung Fu Panda", {"pt-BR": "Ontem é história, amanhã é um mistério, mas hoje é uma dádiva. Por isso se chama presente.",
                                "en": "Yesterday is history, tomorrow is a mystery, but today is a gift. That is why it is called the present."}),
    "diego": ("O Rei Leão", {"pt-BR": "Você é meu filho e o único rei verdadeiro. Lembre-se de quem você é.",
                             "en": "You are my son, and the one true king. Remember who you are."}),
    "viviane": ("Jerry Maguire", {"pt-BR": "Fica quieto. Você me ganhou no olá.", "en": "Just shut up. You had me at hello."}),
    "serena": ("O Diabo Veste Prada", {"pt-BR": "Por favor, mova-se o mais devagar possível. Você sabe o quanto isso me encanta.",
                                       "en": "By all means, move at a glacial pace. You know how that thrills me."}),
    "ana": ("A Viagem de Chihiro", {"pt-BR": "Quem você conhece, nunca esquece de verdade. Só não consegue lembrar.",
                                    "en": "Once you've met someone you never really forget them. It just takes a while for your memories to return."}),
    "sofia": ("Ratatouille", {"pt-BR": "Qualquer um pode cozinhar, mas só os destemidos podem ser grandes.",
                              "en": "Anyone can cook, but only the fearless can be great."}),
}


def frase(vid, idioma):
    """O texto que a amostra da voz diz nesse idioma."""
    return FALAS.get(vid, ("", {}))[1].get(idioma) or FRASE[idioma]


_TEMAS = {  # categoria do YouTube -> estilos que combinam, e como explicar isso
    "Education": ({"clara", "calma"}, "aulas"), "Howto & Style": ({"clara", "proxima"}, "tutoriais"),
    "Science & Technology": ({"clara", "firme"}, "ciência e tecnologia"), "News & Politics": ({"firme", "clara"}, "notícias"),
    "Gaming": ({"animada", "proxima"}, "jogos"), "Comedy": ({"animada", "proxima"}, "humor"),
    "Entertainment": ({"animada", "proxima"}, "entretenimento"), "People & Blogs": ({"proxima", "calma"}, "vlogs"),
    "Sports": ({"animada", "firme"}, "esportes"), "Travel & Events": ({"proxima", "animada"}, "viagens"),
    "Pets & Animals": ({"proxima", "animada"}, "animais"), "Autos & Vehicles": ({"firme", "proxima"}, "carros"),
    "Film & Animation": ({"animada", "firme"}, "filmes"), "Nonprofits & Activism": ({"calma", "firme"}, "causas sociais"),
}


def catalogo(idioma):
    if idioma in SEM_VOZ:
        return []
    return [{"id": i, "nome": n, "motor": m, "arquivo": a, "genero": g, "tom": t, "desc": d, "estilo": e,
             "peso": vl.MOTORES[m]["peso"], "familia": vl.MOTORES[m]["nome"]}
            for i, n, m, a, g, t, d, e, fala in _VOZES if fala is None or idioma in fala]


def voz_por_id(vid, idioma):
    cat = catalogo(idioma)
    return next((v for v in cat if v["id"] == vid), cat[0])


def _nota(v, pessoa, categoria):
    nota, motivos = 5.0, []
    hz = (pessoa or {}).get("hz")
    if hz:
        # homem ou mulher vem da pessoa (o tom da voz, quando é claro, a escolha de quem usa ou a IA); o tom só aproxima
        genero = (pessoa or {}).get("tom") or ("m" if hz < 165 else "f")
        dist = abs(12 * math.log2(v["tom"] / hz))
        if v["genero"] != genero:
            nota -= 2.2
        elif dist < 2.5:
            motivos.append("tom parecido com o original")
        nota -= min(1.6, max(0.0, dist - 1.5) * 0.22)
    elif (pessoa or {}).get("tom") and v["genero"] != pessoa["tom"]:
        nota -= 2.2
    querem, tema = _TEMAS.get(categoria or "", (None, ""))
    if querem:
        comuns = len(querem & v["estilo"])
        nota -= (2 - comuns) * 0.4
        if comuns:
            motivos.append(f"boa para {tema}")
    return nota, motivos


def _no_pc(v, pc):
    """Desconto pelo PC: voz lenta demais aqui, ou memória que não dá. Devolve (desconto, motivo)."""
    if not pc["memoria"].get(v["motor"], True):
        return 3.0, "pouca memória neste PC"
    vezes = pc["min10"][v["motor"]] / 10  # minutos de trabalho para cada minuto de fala
    if vezes <= 0.6:
        return 0.0, "rápida neste PC" if v["peso"] == "leve" else ""
    return min(2.5, (vezes - 0.6) * 0.8), "lenta neste PC" if vezes > 1.2 else ""


def situacao_pc(nivel=None):
    """O que este PC aguenta: minutos para 10 de fala em cada família, e se a memória dá."""
    return {"min10": {m: round(10 / vl.velocidade(vl.chave(m, nivel)), 1) for m in vl.MOTORES},
            "memoria": {m: vl.cabe(m) for m in vl.MOTORES}}


def recomendar(idioma, pessoa=None, categoria=None, nivel=None, sempre=None):
    """Vozes do idioma, da que mais combina para a que menos combina (com o vídeo e com o PC), com 1 a 5 estrelas.
    sempre: a voz de sempre do canal (quem.voz_do_canal). Vai para o começo da lista, sem mexer nas estrelas das outras.
    Quem o programa reconheceu pela voz (conhecidas.py) traz a sua própria voz de sempre, que vale mais que a do canal."""
    pc, itens = situacao_pc(nivel), []
    da_pessoa = ((pessoa or {}).get("sempre") or {}).get(idioma)
    sempre = da_pessoa or sempre
    for v in catalogo(idioma):
        nota, motivos = _nota(v, pessoa, categoria)
        desconto, porque = _no_pc(v, pc)
        nota += _QUALIDADE[v["motor"]] + _AJUSTE.get(v["id"], 0) - desconto
        if porque:  # o aviso de lentidão vem antes dos elogios
            motivos.insert(0 if desconto else len(motivos), porque)
        falta = vl.falta_baixar(v)
        itens.append({"id": v["id"], "nome": v["nome"], "genero": v["genero"], "tom": v["tom"], "desc": v["desc"], "motor": v["motor"],
                      "familia": v["familia"], "peso": v["peso"], "min10": pc["min10"][v["motor"]], "baixar_mb": round(falta / 1e6),
                      "nota": round(nota, 2), "motivo": ", ".join(motivos[:2])})
    itens.sort(key=lambda i: -i["nota"])
    for i in itens:  # a melhor do idioma vale 5; as outras caem conforme a distância
        i["estrelas"] = max(1, min(5, round(5 - 1.6 * (itens[0]["nota"] - i["nota"]))))
    de_sempre = next((i for i in itens if i["id"] == sempre and _vale_sempre(i, pessoa)), None)
    if de_sempre:
        itens.remove(de_sempre)
        nome = (pessoa or {}).get("nome")
        motivo = (f"a voz de sempre de {nome}" if nome else "a mesma voz da última vez que essa pessoa apareceu") if da_pessoa \
            else "a voz de sempre neste canal"
        itens.insert(0, dict(de_sempre, motivo=motivo, sempre=True))
    return itens


def _vale_sempre(v, pessoa):
    """A voz de sempre só vale se ainda roda aqui e combina com quem fala (o canal pode ter mudado de apresentador)."""
    tom = (pessoa or {}).get("tom")
    return vl.cabe(v["motor"]) and (v["motor"] == "supertonic" or not v["baixar_mb"]) and (not tom or tom == v["genero"])


def peso_indicado(nivel=None):
    """O grupo mais pesado que este PC roda sem fazer esperar demais (até 1,5 minuto de trabalho por minuto de fala)."""
    pc = situacao_pc(nivel)
    for peso, motores in (("pesado", ["qwen"]), ("moderado", ["supertonic", "kokoro"])):
        if any(pc["memoria"][m] and pc["min10"][m] <= 15 for m in motores):
            return peso
    return "leve"


DISTINTAS = 4.0  # semitons: abaixo disso, duas vozes do mesmo gênero confundem quem ouve (Caio e Renato estão a 2,3)


def distancia(a, b):
    """O quanto duas vozes soam diferentes, em semitons. De gênero diferente, contam como bem diferentes."""
    if a["genero"] != b["genero"]:
        return 12.0
    return abs(12 * math.log2(a["tom"] / b["tom"]))


def escolher_elenco(idioma, pessoas, categoria=None, nivel=None, sempre=None):
    """Uma voz para cada pessoa, bem diferentes entre si. A pessoa 0 (quem fala primeiro, quase sempre o dono do canal)
    fica com a voz de sempre do canal, quando há. O elenco é escolhido junto, e não uma pessoa de cada vez: senão a
    primeira pega a melhor para si e deixa a segunda sem nenhuma que se distinga dela.
    Sozinho, o programa só escolhe vozes já baixadas (ou as Supertonic, as de sempre): nunca começa um download grande sem a pessoa pedir."""
    cat = {v["id"]: v for v in catalogo(idioma)}
    tem_sempre = lambda p: (p.get("sempre") or {}).get(idioma) or (sempre and p["id"] == 0)
    ordem = sorted(pessoas, key=lambda p: (not tem_sempre(p), -p.get("parte", 0)))  # quem tem voz de sempre escolhe antes
    opcoes, presas = [], set()
    for p in ordem:
        if (p.get("sempre") or {}).get(idioma) in presas:  # duas pessoas com a mesma voz de sempre: só a primeira fica com ela
            p = dict(p, sempre=None)
        lista = [v for v in recomendar(idioma, p, categoria, nivel, sempre if p["id"] == 0 else None)
                 if v["motor"] == "supertonic" or not v["baixar_mb"]]
        opcoes.append(lista[:1] if lista[:1] and lista[0].get("sempre") else lista[:10])
        if lista[:1] and lista[0].get("sempre"):
            presas.add(lista[0]["id"])
    # busca em feixe: guarda os melhores elencos parciais e vai somando pessoas
    feixe = [(0.0, [])]
    for k, lista in enumerate(opcoes):
        peso = 1 + ordem[k].get("parte", 0)  # quem fala mais pesa mais: a voz dela é a que mais se ouve
        novos = []
        for nota, ja in feixe:
            for v in lista:
                if v["id"] in (x["id"] for x in ja) and len(lista) > len(ja):
                    continue
                eu, n = cat[v["id"]], nota + peso * v["nota"]
                for outra in ja:  # perto demais de outra voz da conversa: parece a mesma pessoa
                    n -= 1.0 * max(0.0, DISTINTAS - distancia(eu, cat[outra["id"]]))
                if ja and eu["motor"] == cat[ja[0]["id"]]["motor"]:
                    n += 0.2  # da mesma família da primeira: a qualidade não muda de uma pessoa para outra
                novos.append((n, ja + [v]))
        feixe = sorted(novos, key=lambda x: -x[0])[:40]
    melhor = feixe[0][1]
    return {p["id"]: v["id"] for p, v in zip(ordem, melhor)}
