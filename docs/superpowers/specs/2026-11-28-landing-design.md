# Landing page da Nina: design

## Para que serve
Porta de entrada da Nina hoje (Hack IA Brasil, 28/11/2026). Abre o vídeo de demo e o pitch, e vira o link enviado com a submissão. O botão principal leva ao bot no Telegram: https://t.me/nina_hack_ia_bot.

## Metas
- Visual parecido com o do Remane (`converge-challenge-61/web`): tipografia grande, muito espaço, cartões arredondados, balões de chat, painel preso na tela que conta uma história conforme a rolagem.
- Cara própria da Nina: cores quentes e calmas, letra grande e legível, tom acolhedor e sem jargão médico.
- Funcionar bem na gravação do vídeo: abre rápido, sem piscar, com e sem animação (respeita `prefers-reduced-motion`).

## Fora do escopo
- O rosto do bot. Fica um espaço reservado no cabeçalho do chat, e desenhamos o rosto juntos depois.
- Formulário, login, analytics, versão em inglês.

## O que não pode acontecer
- Depoimento, logo de parceiro ou número inventado. O único número é o do estudo (1 em cada 3, com a fonte).
- Prometer diagnóstico, cura ou certificação.
- Estética fria de hospital, alarmismo ou imagem de pessoa doente.

## Abordagens consideradas
1. **HTML com CSS escrito à mão e um pouco de JS** (escolhida). Um arquivo, sem dependência além da fonte, sem piscar na gravação.
2. HTML com Tailwind carregado de um link externo. Mais fácil de copiar do Remane, mas a página pisca ao abrir e depende da internet do evento.
3. Copiar o projeto Next.js do Remane. Mais fiel, mas exige build e deploy, o que não compensa hoje.

## Decidido com o time
- Um único `index.html` com CSS e JS no próprio arquivo.
- Hospedagem no Railway do time.
- História da rolagem: o caso do PLANO.md (Joana manda um áudio, o painel se atualiza e a passagem chega objetiva para a cuidadora e carinhosa para o Pedro).
- O cadastro do idoso aparece no "Como funciona".

## Propostas minhas (podem ser corrigidas)
- **Local:** `landing/index.html`. No Railway, um serviço com a pasta raiz em `landing/`, separado do app Python.
- **Seções:** menu → hero → história da rolagem → o problema → como funciona (cadastro, agenda, voz no Telegram, passagem e resumo para o médico) → para quem → segurança → nossa história → chamada final (Telegram e repositório) → rodapé.
- **Hero:** "Quem cuida de quem cuida." e, abaixo, "A cuidadora manda um áudio no fim do turno. A Nina organiza o dia e conta para quem chega, do jeito de cada um."
- **Paleta:** fundo creme (#faf6f0), texto marrom-escuro quente (#2b2420), pêssego como destaque (#f2a07b), verde-sálvia para o que já foi feito e âmbar para o que está pendente (sempre com texto junto, nunca só a cor).
- **Fonte:** Geist (Google Fonts), como no Remane, com texto do corpo em 18px.
- **Dados da história:** Dona Maria, Joana, Pedro e Cláudia, os mesmos do seed, com o aviso "exemplo com dados fictícios".
- **Nossa história:** "um de nós tem a avó acamada, cuidada em casa por uma escala de cuidadoras", sem nomes.

## Fica para quem constrói
Textos finos de cada seção, ícones (SVG simples: remédio, água, refeição, posição), espaçamentos e as animações.
