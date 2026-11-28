# Plano de execução: Nina (Hack IA Brasil, 28/11, submissão até 16:00)

## Diferencial em relação aos outros grupos
Os outros grupos organizam **a informação** do idoso (remédios, receitas, documentos).
**A Nina organiza as pessoas que cuidam dele.** O problema começa quando três pessoas revezam o cuidado e o que uma sabe não chega à outra.

| | Outros grupos | Nina |
|---|---|---|
| Quem usa | Um cuidador | **A rede**: filha, cuidadora e neto, em turnos |
| O que a IA faz | Lê documento e guarda | **Ouve o relato do turno e conta para o próximo, do jeito de cada um** |
| Remédio | É o produto | **Usa o app que a família já tem** (dois modos). Não competimos nisso |
| Foco | Informação parada | **Continuidade**: "a última posição foi a direita, agora é a esquerda" |

> **Frase para o pitch:** "Outros apps organizam a informação do idoso. A Nina organiza as pessoas que cuidam dele."

Ler receita por foto é o que os outros grupos fazem, então **sai da demo**. A avó já começa cadastrada.

## Funcionalidade principal: passagem de turno por voz
1. A Joana encerra o turno com um **áudio de 15s**: "virei ela pro lado direito ao meio-dia, bebeu uns 600 de água, almoçou metade, a pele embaixo das costas tá meio vermelha".
2. **O painel do dia se atualiza sozinho**: posição atual e próxima, barra de água, refeição, alerta 🟡 na pele.
3. **A passagem de turno aparece lado a lado**: objetiva para a cuidadora, carinhosa para o Pedro.
4. **Teste do jurado:** um jurado grava o próprio áudio e vê tudo mudar ao vivo.
5. O relógio avança para 16:30 → a mudança de posição atrasa → **a Cláudia é avisada**. O relatório médico fecha a demo.

## Decisões técnicas
- **Um app só, em Streamlit, rodando localmente, sem FastAPI.** Os jurados rodam com `make demo`. O módulo `nina/` pode ser reaproveitado por um bot do Telegram depois.
- **Gemini** recebe o áudio direto e devolve JSON no formato definido, sem transcrição separada. O modelo é configurável em `GEMINI_MODEL`.
- **A IA só extrai e escreve.** Próxima posição, atraso, meta de água, aviso à cuidadora principal e consulta sem carro são **regras fixas** em `nina/rotina.py`.
- **Cache** das respostas do Gemini em `nina/cache/`, por causa da internet do evento, mais áudios de reserva em `demo/audios/`.
- Telegram fica como extra, só se tudo estiver pronto até as 14h.

## Estrutura
```
app.py               interface Streamlit (persona, relógio, áudio, painel, passagem, relatório)
nina/config.py       data da demo, modelo, caminhos
nina/db.py           SQLite: pessoa, cuidador, turno, remedio, registro, compromisso
nina/seed.py         Dona Maria, 84, acamada, com 7 dias de histórico fictício
nina/rotina.py       REGRAS FIXAS: estado do dia, próxima posição, atrasos, avisos, agenda e carro
nina/ia.py           Gemini: relato → JSON · passagem por papel · relatório médico (com cache)
nina/prompts/        prompts em texto
nina/relatorio_pdf.py PDF simples (fpdf2)
demo/audios/         áudios de reserva
```

## Cronograma (2 pessoas)
| Hora | Peu (IA e dados) | Backend (regras e interface) |
|---|---|---|
| 11:00–11:30 | **Testar o Gemini com áudio → JSON** (`make teste-ia`) | Rodar `make demo`, conferir o painel |
| 11:30–12:30 | Ajustar os prompts (relato e as duas passagens) | Ajustar `rotina.py` e o painel |
| 12:30 | Almoço | |
| 13:15–14:00 | Áudio → painel → passagem funcionando de ponta a ponta | Relógio, atraso às 16:30, aviso, consulta sem carro |
| 14:00 | **Mentoria 2: demo inteira** | |
| 14:30–15:00 | Relatório médico, cache da demo | Visual do painel |
| 15:00 | 🧊 Congela · README · **vídeo de plano B** | |
| 15:30 | **SUBMETER** | |

**Ordem de corte** (o primeiro sai primeiro): Telegram → PDF → consulta sem carro → modo de remédio.
**Nunca cortar:** áudio → painel → passagem lado a lado.
