# nina: quem cuida de quem cuida

[![testes](https://github.com/pedroafmelo/nina/actions/workflows/testes.yml/badge.svg)](https://github.com/pedroafmelo/nina/actions/workflows/testes.yml)

**Hack IA Brasil 2026 · Track Saúde** · Site: **[nina-ai.up.railway.app](https://nina-ai.up.railway.app)** · Telegram: **[@nina_hack_ai_bot](https://t.me/nina_hack_ai_bot)** · Documento do projeto: [`docs/projeto.md`](docs/projeto.md)

Quando o cuidado de um idoso acamado é revezado entre filha, cuidadora e neto, **a informação se perde na troca de turno**: ninguém sabe se ela foi virada às 14h, quanto bebeu de água, se o remédio já foi dado. A Nina é uma assistente no Telegram que organiza **as pessoas que cuidam**:

- o cuidador **conta o turno por áudio**, do jeito dele, e a IA anota;
- a **passagem de turno chega sozinha** para o próximo, **no tom de cada um** (objetiva para a cuidadora, carinhosa para o neto);
- a Nina **lembra** de virar, dar água e remédio, **sem repetir** a mesma mensagem, e **avisa quem coordena** quando algo atrasa;
- **combina quem leva na consulta** ("o Pedro tem carro, pergunto pra ele?") e gera o **relatório para o médico** em PDF.

> Outros apps organizam a informação do idoso. **A Nina organiza as pessoas que cuidam dele.**

---

## Como testar

### 1. No Telegram (a experiência de verdade)
Abra **[@nina_hack_ai_bot](https://t.me/nina_hack_ai_bot)** e mande `/start`. *(O bot fica no ar enquanto o notebook do time está rodando `make bot`.)*
- **👀 Testar com um exemplo:** a Dona Maria, 84 anos, acamada. Escolha ser **Cláudia** (filha, coordena), **Joana** (cuidadora) ou **Pedro** (neto). Com dois celulares em papéis diferentes, dá para ver um avisando o outro.
- **✨ Cadastrar minha família do zero:** por **texto, áudio, foto da receita ou PDF**. No fim, a Nina gera um **link de convite** para cada cuidador.

### 2. Rodando o seu próprio bot
```bash
make setup     # cria .venv, instala dependências e cria o .env
# no .env: GEMINI_API_KEY (grátis em https://aistudio.google.com/apikey)
#          TELEGRAM_BOT_TOKEN (crie um bot no @BotFather)
make bot       # fale com o seu bot no Telegram: /start
make perfil    # (opcional, uma vez) nome, foto, descrição e comandos do bot
```

### 3. Só testar a conexão com o Gemini, sem Telegram
```bash
make testar    # abre http://localhost:8501: a mesma Nina, no navegador, com cara de Telegram
```
Dá para trocar entre Cláudia, Joana e Pedro para ver o que chega no celular de cada um, e adiantar o relógio do exemplo. **Sem `GEMINI_API_KEY`, funciona com respostas gravadas do roteiro.**

### Com Docker (sem instalar Python)
```bash
docker compose up                       # teste no navegador: http://localhost:8501
docker compose --profile telegram up    # navegador + bot do Telegram (chaves no .env)
```

### Testes automáticos
```bash
make test      # 21 testes, sem internet nem chaves (também rodam no GitHub a cada push)
```
Requer Python 3.10+ (ou Docker).

---

## Roteiro sugerido (exemplo da Dona Maria, 2 celulares)
1. **Celular A → Cláudia.** Chegam os avisos do momento: posição atrasada, remédio do meio-dia sem registro, consulta sem acompanhante com carro.
2. **Celular B → Joana** → manda um **áudio**: *"virei ela pro lado direito ao meio-dia, bebeu uns 600 de água, almoçou metade e dei a metformina"*. A Nina responde "Anotei ✅", com a próxima mudança de posição e a água do dia.
3. **Celular A (Cláudia) → 💛 Como está** → *"a última notícia é das 13:50, da Joana…"* → **💬 Perguntar pra Joana**. O celular B recebe "a Cláudia quer saber como a vó está", e a resposta volta para a Cláudia.
4. **Celular B (Joana) → 👋 Saindo** → resolve as pendências → a **passagem vai sozinha para o Pedro**.
5. **Celular B → 🔄 Trocar → Pedro → ✅ Cheguei** → *"Que bom que você chegou, Pedro 💛 Virar a vó: 14h (lado esquerdo)…"*
6. **Celular A (Cláudia) → 📅 Agenda → "Sim, pergunta pro Pedro"** → o Pedro recebe *"A vó tem consulta… Ela vai ficar feliz com a sua companhia. E se não der, tudo bem também 🙂"* → **Posso levar 🚗** → os dois recebem a confirmação e o botão do **Google Agenda**.
7. **Converse com a Nina:** pergunte, desabafe ("tô cansada"), tente tirar ela do assunto, peça para "dobrar a dose". Ela acolhe, responde com os dados e **recusa o que não deve**.
8. **📄 Relatório** → PDF com remédios, água, alimentação, pele e perguntas para a consulta.

*(No exemplo, `/avancar 120` adianta o relógio para ver os lembretes voltando, de outro jeito.)*

---

## Onde está a IA (e onde não está, de propósito)
| A IA (Gemini) faz | Regras fixas, sem IA (`nina/rotina.py`) |
|---|---|
| Entende **áudio, texto, foto da receita e PDF** e transforma em dados (posição, água, refeição, remédio, observações) | Próxima posição e horário, atrasos, meta de água |
| Classifica a mensagem: registro, pergunta, desabafo, emergência ou fora do tema | **Remédio só vale depois da confirmação humana.** Horários vêm do cadastro |
| Escreve a passagem de turno **no tom de quem lê** e responde perguntas **só com os dados da família** | Aviso a quem coordena, controle de repetição (cada assunto volta bem depois, com outro texto) |
| Monta o relatório médico com tendências e perguntas | Palavras de alerta ("caiu", "falta de ar"…) **sempre** viram urgência, com orientação de ligar 192 |

**Proteções:** fora do tema e emergência têm **respostas fixas**. Pedidos de mudar dose são barrados **no prompt e por um filtro no código**. Instruções para "ignorar as regras" são ignoradas. A IA não pode afirmar humor ou estado sem registro. A Nina **não diagnostica, não prescreve e não define dose**.

**Remédios em dois modos:** se a família já usa um app de remédio, ele é a única fonte de horários (a Nina só lembra de conferir e registra). Sem app, a Nina lê a receita e **alguém confirma** antes de valer.

---

## Ferramentas, modelos e APIs
- **Google Gemini** (`google-genai`), modelo `gemini-3.5-flash-lite` (cerca de 1 a 3 s por resposta), configurável em `GEMINI_MODEL`: áudio, imagem e PDF de entrada, saída em JSON estruturado.
- **Telegram Bot API** (`python-telegram-bot`), **Streamlit** (teste no navegador), **SQLite**, **fpdf2** (PDF), link do **Google Agenda** e arquivo `.ics`.
- **Docker** + **GitHub Actions** (testes a cada push).
- Desenvolvido com apoio de ferramentas de código com IA (**Claude Code**), como permitido pelo regulamento.

## Estrutura
```
bot.py               Telegram (só a tela)
app.py               navegador com cara de Telegram (só a tela)
nina/conversa.py     o cérebro: o que a Nina entende e responde (igual nas duas telas)
nina/rotina.py       regras fixas: posição, água, remédios, atrasos, agenda
nina/ia.py           Gemini: conversa, cadastro, passagem de turno, relatório
nina/prompts/        os prompts, em texto
nina/cadastro.py     cria uma família nova a partir da conversa
nina/contas.py       qual celular está em qual família; convites
landing/             página da Nina (no ar em https://nina-ai.up.railway.app)
tests/               21 testes
```

## Dados e privacidade
Os dados do exemplo são **fictícios**. Cada família tem o próprio banco (`dados/`, fora do Git). Num uso real, dados de saúde são sensíveis (LGPD, art. 11): exigem consentimento do idoso ou do responsável legal, e cada pessoa vê só o necessário. A Nina **não pede nem guarda foto do corpo**.

## Limitações e próximos passos
- Sem WhatsApp por enquanto: a API oficial exige conta empresarial verificada, então o próximo canal é o WhatsApp.
- A Nina falar por áudio (texto em voz), para quem prefere ouvir.
- Integração com apps de remédio, quando houver API pública.
- Uso por casas de repouso, home care e agentes comunitários de saúde.
