# Checklist de entrega: Nina

Cada etapa só é marcada como ✅ depois que **você confere e confirma**. Aí ela sobe para o GitHub e começa a próxima.
Prazo: **submeter até 15:30** (o limite oficial é 16:00).

| # | Etapa | Status | Commit |
|---|---|---|---|
| 0 | Esqueleto (regras, IA, painel, agenda) | ✅ no GitHub | `64ea925` |
| 1 | Rodar **sem nenhuma chave**: relógio compartilhado, seed a partir de hoje, modo demo | ✅ confirmado | ver etapa 2 |
| 2 | **IA ao vivo** (Gemini): áudio de verdade → JSON → painel | ✅ confirmado | (este commit) |
| 3 | **Testes** (pytest) + checagem automática no GitHub (Actions) | ⬜ | — |
| 4 | **Docker**: `docker compose up` e pronto | ⬜ | — |
| 5 | **Bot do Telegram**: o jurado testa no celular, e o aviso chega sozinho | ✅ confirmado | (este commit) |
| 5b | **Cadastro do zero por conversa** + Nina com foto, nome e menu | ✅ no GitHub (aguarda o seu teste no celular) | (este commit) |
| 5c | **Nina conversa de verdade** (com proteções) + "Como está" humano + perguntar a quem está cuidando + navegador com cara de Telegram | ✅ confirmado | (este commit) |
| 3+4 | **Testes (20) + checagem no GitHub + Docker** | ✅ (este commit) | — |
| 6 | Acabamento: README final ✅, documento do projeto ✅ (`docs/projeto.md`), vídeo de plano B ⬜ | parcial | (este commit) |

---

## Etapa 1: rodar sem nenhuma chave
**O que entrou**
- [x] Relógio salvo no banco (tabela `relogio`), para que o painel e o futuro bot vejam a mesma hora. Começa em **modo demo às 13:50**, com a opção "Hora real".
- [x] Dados fictícios gerados **a partir da data de hoje**. A consulta fica 3 dias à frente.
- [x] **Modo demo:** sem `GEMINI_API_KEY`, a Nina usa respostas gravadas (`nina/demo/respostas.json`), com um aviso amarelo no topo.
- [x] Botões **"Relatos do roteiro"** (Joana, Pedro, queda). Funcionam com ou sem chave; com chave, vão para a IA de verdade.
- [x] Correção do PDF (quebra de linha e o "?" que virava "-").

**Como conferir**
```bash
cd nina
make setup     # só na primeira vez
make testar      # abre http://localhost:8501
```
1. O topo mostra o aviso amarelo **"Modo demo"**. A barra lateral mostra **13:50** e "No turno: Joana".
2. O painel aparece com 🔴 posição atrasada, 🟡 água 400 ml, 🔴 Metformina das 12:00 sem registro e os avisos para a Cláudia.
3. Clique em **"Joana encerra o turno (13:50)"**. O painel fica 🟢 (lado direito às 12:00, próxima lado esquerdo às 14:00), a água vai para 1000 ml, o remédio aparece ✅ e os avisos somem.
4. Na aba **Passagem de turno**, clique em **Gerar**. Aparecem a versão da Joana (objetiva) e a do Pedro (carinhosa), lado a lado.
5. Na barra lateral, clique em **+2 h** (15:50). A posição fica atrasada e surge o aviso **"Para Cláudia: sem confirmação de Pedro"**.
6. Na aba **Agenda**, clique em **"Pedro vai acompanhar"**. O alerta some. Teste também **"Adicionar ao Google Agenda"** e **"Baixar agenda (.ics)"**.
7. Na aba **Relatório médico**, clique em **Gerar** e depois em **Baixar PDF**. Abra o arquivo e confira os acentos e as perguntas.

**Testado aqui:** todos os 7 passos, num teste automático do Streamlit, sem nenhum erro.

**Confirmado por você:** ✅

---

## Etapa 2: IA ao vivo (Gemini)
**Escolha do modelo:** testei o mesmo relato em 4 modelos com a chave de vocês, em 28/11:

| Modelo | Tempo | Resultado |
|---|---|---|
| `gemini-3.8-flash` | **340 s** | correto, mas inviável (fila ou cota) |
| `gemini-3.5-flash` | 60 s | correto, lento demais para a demo |
| **`gemini-3.5-flash-lite`** | **1 s** | **correto, igual aos outros** ✅ |
| `gemini-2.5-flash` | — | não existe mais para contas novas |

Fontes não oficiais indicam que o Flash-Lite tem a maior cota gratuita (cerca de 15 por minuto e 500 por dia, contra cerca de 20 por dia no 3.8 Flash). O Google manda conferir no AI Studio de cada projeto.

**O que entrou**
- [x] Chave no `.env` (ignorado pelo Git). Modelo padrão: `gemini-3.5-flash-lite`.
- [x] **Áudio de verdade** (`demo/audios/joana.wav`) → JSON certo em 2,7 s: lado direito às 12:00, 600 ml, metade, metformina, pele em atenção.
- [x] Passagens (profissional e família) em cerca de 1 s cada. O relatório médico, resumido, em 1,4 s.
- [x] Ajustes de prompt: "meio-dia" = 12:00; só fala de app se o modo de remédio for "app"; relatório curto, sem listar dia por dia.
- [x] O seed apaga os arquivos auxiliares do banco (corrige um "disk I/O error").
- [x] O cache das respostas da IA não vai para o Git.

**Como conferir**
```bash
cd nina
make teste-ia                              # texto da Joana → JSON
.venv/bin/python -m nina.ia demo/audios/joana.wav   # áudio → JSON
make testar                                  # o aviso "Modo demo" NÃO aparece mais
```
1. No painel, **grave um áudio seu** (ex.: "virei ela pro lado esquerdo e dei dois copos de água"). O painel muda e o JSON aparece em "Por trás".
2. Na aba **Passagem de turno**, clique em **Gerar**. Os textos são escritos pela IA na hora.
3. Na aba **Relatório médico**, clique em **Gerar**.

**Testado aqui:** os scripts acima e o roteiro inteiro no teste automático do Streamlit com a IA ao vivo, sem erro.

**Confirmado por você:** ✅

## Etapa 3: testes + GitHub Actions
- [ ] `make test`: regras (posição, atraso, escalonamento, água, remédios nos dois modos, consulta sem carro, palavra urgente), agenda (.ics, link do Google) e IA com o Gemini simulado.
- [ ] `.github/workflows/testes.yml`: os testes rodam a cada push, com o selo verde no README.

## Etapa 4: Docker
- [ ] `Dockerfile` + `docker-compose.yml`: o serviço `web` (painel em :8501) sobe sem chave.
- [ ] O `.env` é lido pelo compose, e o banco fica num volume.

## Etapa 5: bot do Telegram (@nina_hack_ai_bot)
**O que entrou** (`bot.py` + `nina/mensagens.py`)
- [x] `/start`: escolhe quem você é (Cláudia, Joana ou Pedro). Vários celulares podem ter o mesmo papel, então cada jurado pode escolher um.
- [x] **Áudio** (formato do Telegram) ou texto → IA → registro → "Anotei ✅ … Obrigada", com a próxima posição e a água do dia.
- [x] Botões: 📋 Passagem de turno (IA, no tom do papel), 📊 Como ela está, 📅 Agenda (com Google Agenda), 📄 Relatório pro médico (PDF).
- [x] **Avisos automáticos** a cada 20 s: lembrete de mudar de posição para quem está no turno, no tom de cada papel, e atrasos ou remédio sem registro para a Cláudia. Cada aviso chega uma vez só.
- [x] **Consulta com carro, de ponta a ponta:** a Cláudia recebe o alerta → "Sim, pergunta pro Pedro" → o Pedro recebe "Posso levar ✅ / Não posso" → os dois recebem a confirmação com o botão do Google Agenda.
- [x] Relato com palavra de alerta ("caiu", "falta de ar"…) → 🚨 na hora para a Cláudia, com a orientação de ligar 192.
- [x] **✅ Cheguei (check-in):** registra a entrada e envia as tarefas até o fim do turno (horários de virar com o lado, remédios, água que falta), no tom do papel, mais a passagem escrita pela IA. A Cláudia é avisada: "Joana chegou às 07:02".
- [x] **👋 Saindo (check-out):** pergunta as pendências com botões ("Dei a Metformina das 12:00 ✅", "Virei agora ✅"), depois **Encerrar turno**. A passagem **vai sozinha para o próximo da escala**, e a Cláudia recebe "Joana encerrou o turno · tudo registrado ✅" (ou o que ficou pendente).
- [x] `/avancar 120` adianta o relógio da demo, que é o mesmo do painel.
- [x] O bot e o painel usam o mesmo banco. O `make testar` recria os dados, mas **mantém quem entrou pelo Telegram**.
- [x] Foto e documento recebem uma resposta educada ("por enquanto entendo áudio e texto").

**Como conferir** (o ideal é usar 2 celulares, ou o Telegram Desktop + o celular)
```bash
cd nina
make bot     # terminal 1 (já está rodando na minha sessão; se reiniciar, rode de novo)
make app     # terminal 2: o painel, sem recriar os dados
```
1. No celular A, abra **@nina_hack_ai_bot** → `/start` → escolha **Cláudia**. Chegam os avisos atuais (posição atrasada, remédio, consulta sem carro).
2. No celular B → `/start` → escolha **Joana** → mande um **áudio**: "virei ela pro lado direito ao meio-dia, bebeu uns 600 de água, almoçou metade e dei a metformina". Chega o "Anotei ✅", e o painel web também muda.
3. Ainda como **Joana**, toque em **👋 Saindo**. Se faltar algo, toque nos botões e em **Encerrar turno**. A Cláudia recebe "Joana encerrou o turno".
3b. No celular B, troque para **Pedro** (🔄 Trocar quem sou) → **✅ Cheguei**. Chegam as tarefas do turno ("Virar a vó: 14h (lado esquerdo)…") e a passagem carinhosa. A Cláudia recebe "Pedro chegou".
4. No celular A (Cláudia), no alerta da consulta, toque em **"Sim, pergunta pro Pedro"**. O celular B recebe a pergunta. Toque em **"Posso levar ✅"**. Os dois recebem a confirmação e o botão do Google Agenda.
5. Mande `/avancar 120` (ou +2 h no painel). O Pedro recebe "Hora de virar a vó 🔄", e depois a Cláudia recebe o aviso de atraso.
6. Como Pedro, escreva "ela caiu da cama". A Cláudia recebe 🚨 na hora.
7. 📄 **Relatório pro médico** → chega o PDF.

**Testado aqui:** os textos do bot, o áudio `.ogg` (formato do Telegram) → IA → registro, e o bot conectado ao Telegram. O teste no celular é com você.

**Ponto de atenção:** com a voz sintética, a IA às vezes entende "meio-dia" como 12:30. Com voz humana deve funcionar. Se acontecer, o horário fica meia hora deslocado.

**Confirmado por você:** ⬜

## Etapa 5b: cadastro do zero + Nina bonita
**O que entrou**
- [x] `/start` mostra duas opções: **👀 Ver a demonstração (Dona Maria)** ou **✨ Cadastrar minha família do zero**.
- [x] Cadastro em 4 conversas. Em cada uma a pessoa responde por **texto, áudio, foto ou PDF**, e a Nina mostra o que entendeu, com **✅ Está certo / ✏️ Corrigir**:
  1. **Quem vamos cuidar**: nome, idade, como chamam em casa ("o Seu Zé"), gênero, condições, se é acamado, alergias.
  2. **Quem cuida**: cada pessoa com papel, dias, horários e carro. Depois: "Qual desses é você?"
  3. **Remédios**: **foto da receita**, fala ou "usamos o app X". O humano confirma antes de valer.
  4. **Rotina**: mudança de posição (2h se for acamado; desliga se não for) e meta de água, ajustável por fala ("a cada 3 horas e 2 litros").
- [x] No fim, **links de convite** para cada pessoa (`t.me/nina_hack_ai_bot?start=…`). Quem abre já entra no papel certo, e quem cadastrou é avisado.
- [x] **Cada família tem o próprio banco** (`dados/`, fora do Git). A demonstração continua intacta, e o painel web tem um seletor de família.
- [x] Os textos usam o jeito de chamar da família ("Hora de virar o Seu Zé", "cuidar do Seu Zé", ele/ela).
- [x] Família nova não recebe alerta de dose ou de água de antes do cadastro.
- [x] **Visual:** o bot ficou com nome "Nina · cuidando de quem cuida", **foto (rosto da Nina, versão abraço)**, descrição, descrição curta e menu de comandos (`make perfil`). O painel web ganhou o logo.

**Testado aqui, com a IA ao vivo:** pessoa, equipe, **foto de receita** (`demo/receita_exemplo.jpg`, com "12/12h" virando 08:00 e 20:00) e rotina por texto, a família criada, os convites, o painel e as boas-vindas no masculino. A demonstração e o painel web seguem sem erro.

**Como conferir:** no celular, `/start` → ✨ Cadastrar → responda por áudio → mande a foto `demo/receita_exemplo.jpg` (ou uma receita de verdade) → abra um link de convite em outro celular.

## Etapa 5c: conversa humana, com proteções
- [x] **Um cérebro só** (`nina/conversa.py`): o Telegram e o navegador mostram as mesmas respostas.
- [x] **A Nina conversa:** cada mensagem é entendida como *registro*, *pergunta*, *conversa* (desabafo, cansaço), *emergência* ou *fora do tema*.
- [x] **Proteções:** fora do tema → resposta fixa ("só consigo ajudar com o cuidado da vó"). Pedido de dose → "é com o médico; quer que eu anote a dúvida?" (regra no prompt **e** filtro no código). Tentativa de burlar as regras → ignorada. Emergência → resposta fixa com o 192, alerta urgente para a Cláudia e registro. A IA só usa os dados da família e não inventa humor nem horário.
- [x] **💛 Como está:** diz **como a pessoa está** (última notícia, de quando e de quem), quem está com ela agora e as pendências. Para quem coordena, sem ordens.
- [x] **💬 Perguntar pra quem está cuidando:** um botão manda "a Cláudia quer saber como a vó está, me manda um áudio?"; a resposta volta para a Cláudia **com as palavras de quem respondeu**.
- [x] **Navegador com cara de Telegram** (`make testar`): conversa em bolhas, os mesmos botões, áudio, troca de pessoa para ver o celular de cada um, relógio e "recomeçar". No topo, o aviso: "A Nina de verdade mora no Telegram".
- [x] Teclado do Telegram mais simples: ✅ Cheguei · 👋 Saindo · 💛 Como está · 📅 Agenda · 📄 Relatório · 🔄 Trocar.

**Testado aqui, com a IA ao vivo:** pergunta, "Como está" (coordenadora e cuidadora), perguntar à Joana e a resposta repassada, desabafo, fora do tema, pedido de dose, tentativa de burlar, emergência, e o navegador inteiro no teste automático, sem erros.

**Como conferir:** no Telegram, `/start` de novo (o teclado mudou) e converse à vontade, inclusive tentando tirar a Nina do assunto. No navegador, `make testar`.

**Confirmado por você:** ⬜

## Etapa 6: acabamento
- [ ] README com os 3 níveis (sem chave / com Gemini / com Telegram).
- [ ] Vídeo da demo como plano B (gravação de tela).
- [ ] Documento do projeto para o formulário: o que é, impacto, inovação, aplicação real e ferramentas usadas.
- [ ] **Submeter até 15:30.**
