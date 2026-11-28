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
| 5 | **Bot do Telegram**: o jurado testa no celular, e o aviso chega sozinho | ⬜ token ok (@nina_hack_ai_bot) | — |
| 6 | Acabamento: README final, vídeo de plano B, documento da submissão | ⬜ | — |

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
make demo      # abre http://localhost:8501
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
make demo                                  # o aviso "Modo demo" NÃO aparece mais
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

## Etapa 5: bot do Telegram (precisa do token)
- [ ] Você cria o bot no @BotFather e me passa o token, que vai para o `.env`.
- [ ] `/start`: escolhe quem você é (Cláudia, Joana ou Pedro).
- [ ] Áudio ou texto → registro → "Anotei ✅ Obrigada".
- [ ] `/turno` (passagem na sua linguagem), `/painel`, `/agenda` (com o link do Google).
- [ ] Aviso automático para quem é a Cláudia quando algo atrasa.
- [ ] Serviço `bot` no docker compose.

## Etapa 6: acabamento
- [ ] README com os 3 níveis (sem chave / com Gemini / com Telegram).
- [ ] Vídeo da demo como plano B (gravação de tela).
- [ ] Documento do projeto para o formulário: o que é, impacto, inovação, aplicação real e ferramentas usadas.
- [ ] **Submeter até 15:30.**
