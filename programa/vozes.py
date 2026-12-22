# -*- coding: utf-8 -*-
"""Catálogo das vozes do PC e as estrelinhas (o quanto cada voz combina com a pessoa e o vídeo)."""
import math

# tom = altura média da voz em Hz, medida nas amostras. estilo: calma, clara, animada, firme, proxima
_NATURAIS = [  # Supertonic 3. O nome em português é só deste programa; "arquivo" é a voz original
    ("bruno", "Bruno", "M1", "m", 133, "Animada e segura", {"animada", "clara", "proxima"}),
    ("otavio", "Otávio", "M2", "m", 91, "Grave, calma e séria", {"calma", "firme"}),
    ("caio", "Caio", "M3", "m", 104, "Grave, de ritmo ágil", {"firme", "clara"}),
    ("renato", "Renato", "M4", "m", 119, "Tom médio", {"clara", "proxima"}),
    ("heitor", "Heitor", "M5", "m", 89, "A mais grave", {"calma", "firme"}),
    ("helena", "Helena", "F1", "f", 193, "Calma e firme", {"calma", "firme", "clara"}),
    ("bia", "Bia", "F2", "f", 216, "Alegre e jovem", {"animada", "proxima"}),
    ("clara", "Clara", "F3", "f", 172, "Um pouco mais grave", {"clara", "firme"}),
    ("livia", "Lívia", "F4", "f", 193, "Tom médio, de ritmo ágil", {"clara", "proxima"}),
    ("marta", "Marta", "F5", "f", 167, "A mais grave delas", {"calma", "firme"}),
]
SEM_VOZ = {"zh", "pt-PT"}  # nenhuma das vozes livres fala chinês, e o português delas é o do Brasil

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
    return [{"id": i, "nome": n, "arquivo": a, "genero": g, "tom": t, "desc": d, "estilo": e}
            for i, n, a, g, t, d, e in _NATURAIS]


def voz_por_id(vid, idioma):
    cat = catalogo(idioma)
    return next((v for v in cat if v["id"] == vid), cat[0])


def _nota(v, pessoa, categoria):
    nota, motivos = 5.0, []
    hz = (pessoa or {}).get("hz")
    if hz:
        genero = "m" if hz < 165 else "f"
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


def recomendar(idioma, pessoa=None, categoria=None):
    """Vozes do idioma, da que mais combina para a que menos combina, com 1 a 5 estrelas."""
    itens = []
    for v in catalogo(idioma):
        nota, motivos = _nota(v, pessoa, categoria)
        itens.append({"id": v["id"], "nome": v["nome"], "genero": v["genero"], "desc": v["desc"],
                      "nota": round(nota, 2), "motivo": ", ".join(motivos[:2])})
    itens.sort(key=lambda i: -i["nota"])
    for i in itens:  # a melhor do idioma vale 5; as outras caem conforme a distância
        i["estrelas"] = max(1, min(5, round(5 - 1.6 * (itens[0]["nota"] - i["nota"]))))
    return itens


def escolher_elenco(idioma, pessoas, categoria=None):
    """Uma voz diferente para cada pessoa; quem fala mais escolhe primeiro."""
    usadas, elenco = set(), {}
    for p in sorted(pessoas, key=lambda p: -p.get("parte", 0)):
        lista = recomendar(idioma, p, categoria)
        v = ([v for v in lista if v["id"] not in usadas] or lista)[0]
        usadas.add(v["id"])
        elenco[p["id"]] = v["id"]
    return elenco
