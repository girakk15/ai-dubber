<div align="center">

<img src="web/icones/microfone.png" alt="" width="88">

# AI Dubber

**Ouça vídeos do YouTube em português.**

O AI Dubber lê a transcrição do vídeo, traduz, cria a narração no seu computador<br>e toca a voz junto com o vídeo, no próprio YouTube.

[**Baixar para Windows**](https://github.com/girakk15/ai-dubber/releases/latest) · [Site](https://girakk15.github.io/ai-dubber/) · [Ouvir as vozes](https://girakk15.github.io/ai-dubber/#vozes)

[![Versão](https://img.shields.io/github/v/release/girakk15/ai-dubber?label=vers%C3%A3o&color=0f172a)](https://github.com/girakk15/ai-dubber/releases/latest)
![Windows](https://img.shields.io/badge/Windows-0f172a?logo=windows&logoColor=white)
[![Grátis por 7 dias](https://img.shields.io/badge/gr%C3%A1tis-7%20dias%20com%20tudo-ffd84d?labelColor=0f172a)](#planos)

<img src="docs/imagens/programa.gif" alt="O AI Dubber recebendo um link do YouTube, escolhendo a voz, gravando a dublagem e mostrando que ficou pronta" width="840">

</div>

## O que ele faz

- **A voz acompanha o vídeo:** pausa, pula e muda de velocidade junto com ele.
- **Dez vozes**, masculinas e femininas, em três níveis de qualidade.
- **Tradução automática** pelo navegador, ou pela IA de sua preferência.
- **Tudo no seu computador:** a imagem do vídeo não é baixada. O som é, para separar a música e os efeitos da voz original (eles tocam por baixo da dublagem quando o som do YouTube está desligado; dá para desligar essa opção) e, com uma voz para cada pessoa, para reconhecer quem fala. Depois ele é apagado.
- **Reconhece vozes:** quem já apareceu em outro vídeo dublado sai com a mesma voz de dublagem.

## Requisitos

- Windows
- Microsoft Edge ou Google Chrome
- Internet. Na primeira vez, o programa baixa cerca de 400 MB de vozes.
- Vídeos que tenham transcrição no YouTube

## Como instalar

1. Baixe o `AI-Dubber-...-instalador.exe` da [versão mais recente](https://github.com/girakk15/ai-dubber/releases/latest) e abra. Não precisa de senha de administrador. Se o Windows avisar que o editor é desconhecido, clique em **Mais informações** e depois em **Executar assim mesmo**.
2. Na primeira vez, o programa pede para adicionar a extensão do AI Dubber ao navegador (Chrome, Edge, Brave, Opera ou Vivaldi) e mostra como. Ela é obrigatória: conta ao programa, só neste computador, quando o vídeo toca, pausa ou pula.
3. Cole o link do YouTube e clique em **Dublar**.
4. Quando terminar, clique em **Assistir** e depois em **Assistir no YouTube**.

O programa avisa quando sai uma versão nova. Ele só aceita versões assinadas por quem publica o AI Dubber.

Para rodar direto do código: em **Code**, clique em **Download ZIP**, extraia a pasta e abra `iniciar.bat`. Na primeira vez, ele instala o que falta e cria um atalho na área de trabalho.

Ao abrir no YouTube, por conta própria, um vídeo já dublado, quem conta onde ele está é o Windows. Nesse caso, não deixe o volume do YouTube no zero: sem som, o Windows não enxerga o vídeo.

## O site

A página do AI Dubber, com as amostras das vozes e os planos, fica em **[girakk15.github.io/ai-dubber](https://girakk15.github.io/ai-dubber/)**. O código dela está na pasta `docs/`.

<div align="center"><img src="docs/imagens/site.gif" alt="O site do AI Dubber: abertura, amostras das vozes, planos e download" width="760"></div>

## Privacidade

As vozes são geradas no seu computador, e a tradução automática também acontece nele. O texto só vai para uma IA na internet se você escolher essa opção. A conta, usada só para assinar, guarda o seu e-mail e a assinatura. Veja a [política de privacidade](PRIVACIDADE.md).

## Planos

- **Teste grátis:** nos primeiros 7 dias, tudo liberado, sem precisar de conta.
- **Grátis:** depois do teste, até 3 vídeos por dia, com uma voz. De vídeos com mais de 10 minutos, são dublados os 10 primeiros.
- **Assinatura:** vídeos sem limite e todas as vozes, por R$ 2 por mês ou R$ 20 por ano, pelo Mercado Pago. Assine em **Conta**, dentro do programa.

## Pastas

| Pasta | O que tem |
|---|---|
| `programa/` | O código do programa, em Python: servidor local, tradução, vozes, conta e atualizações |
| `web/` | As telas do programa |
| `extensao/` | A extensão do navegador, obrigatória |
| `amostras/` | Amostras das vozes em português |
| `licencas/` | Condições de uso das vozes e licenças de terceiros |
| `instalador/` | O que monta o instalador e o pacote da Microsoft Store |
| `supabase/` | Banco de dados e função de assinatura |
| `docs/` | O site, publicado pelo GitHub Pages |

## Licença

O código é público para leitura, mas não pode ser alterado nem redistribuído. Veja a [licença](LICENSE.md) e as [condições de uso das vozes](licencas/CONDICOES-DE-USO.txt).

As vozes e as traduções são geradas por inteligência artificial e podem conter erros. Use somente conteúdo que você tem direito de usar. O AI Dubber é independente e não tem ligação com o YouTube nem com o Google.

O vídeo da demonstração é [Tears of Steel](https://mango.blender.org), © Blender Foundation, sob a licença [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
