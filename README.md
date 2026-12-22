# AI Dubber

Ouça vídeos do YouTube em português. O AI Dubber lê a transcrição do vídeo, traduz, cria a narração no seu computador e toca a voz junto com o vídeo, no site do YouTube.

- A voz pausa, pula e muda de velocidade junto com o vídeo.
- Dez vozes, masculinas e femininas, em três níveis de qualidade.
- Tradução automática pelo navegador ou pela IA de sua preferência.

## Requisitos

- Windows
- Microsoft Edge ou Google Chrome
- Internet. Na primeira vez, o programa baixa cerca de 400 MB de vozes.
- Vídeos que tenham transcrição no YouTube

## Como instalar

1. Baixe o `AI-Dubber-...-instalador.exe` da [versão mais recente](https://github.com/girakk15/ai-dubber/releases/latest) e abra. Não precisa de senha de administrador.
2. Cole o link do YouTube e clique em **Dublar**.
3. Quando terminar, clique em **Assistir** e depois em **Assistir no YouTube**.

O programa avisa quando sai uma versão nova. Ele só aceita versões assinadas por quem publica o AI Dubber.

Para rodar direto do código: em **Code**, clique em **Download ZIP**, extraia a pasta e abra `iniciar.bat`. Na primeira vez, ele instala o que falta e cria um atalho na área de trabalho.

Não deixe o volume do YouTube no zero: sem som, o Windows não enxerga o vídeo. A extensão opcional, na pasta `extensao`, resolve isso.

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
| `extensao/` | A extensão opcional do navegador |
| `amostras/` | Amostras das vozes em português |
| `licencas/` | Condições de uso das vozes e licenças de terceiros |
| `instalador/` | O que monta o instalador e o pacote da Microsoft Store |
| `supabase/` | Banco de dados e função de assinatura |
| `docs/` | O site, publicado pelo GitHub Pages |

## Licença

O código é público para leitura, mas não pode ser alterado nem redistribuído. Veja a [licença](LICENSE.md) e as [condições de uso das vozes](licencas/CONDICOES-DE-USO.txt).

As vozes e as traduções são geradas por inteligência artificial e podem conter erros. Use somente conteúdo que você tem direito de usar. O AI Dubber é independente e não tem ligação com o YouTube nem com o Google.
