# Roteiro e exemplos para o vídeo-pitch (anotações, o vídeo ainda não foi gerado)

## Princípio: sentimento, não intimidade. A Nina cuida de quem cuida.
O vídeo precisa fazer a pessoa **sentir** o alívio de quem cuida, sem **expor** quem é cuidado.

| ✅ Mostrar (sentimento) | 🚫 Não mostrar (intimidade) |
|---|---|
| Mãos segurando o celular, uma xícara de café, luz de fim de tarde | O corpo da idosa, a cama, fralda, banho |
| A tela do chat, ondas de áudio, a agenda, um "obrigada" | Foto de ferida ou da pele |
| Preferências e afeto ("ela gosta de ouvir Roberto Carlos à tarde") | Detalhe clínico em tela cheia |
| A Cláudia descansando, o Pedro chegando com o carro | Clima de hospital, medo, sirene |
| Reconhecimento: "turno registrado, obrigada, Joana" | Tom de vigilância ("a Nina fiscaliza a cuidadora") |

**Regra de ouro:** a pele vira **texto** ("pele avermelhada: observar"). **Nunca** foto. Isso também é decisão de produto: a Nina não pede nem guarda foto do corpo.

---

## Exemplos de mensagens para usar no vídeo
*(todas fictícias, em formato de chat)*

### 1. Documento: a Cláudia manda o resumo de alta do hospital (PDF ou foto)
> **Cláudia:** 📄 *resumo_alta.pdf*
> **Nina:** Li o resumo da alta da sua mãe. Anotei:
> • mudar de posição **a cada 2 horas**
> • meta de **1,5 litro de água** por dia
> • retorno com o **cardiologista na sexta, dia 20, às 14h**
> Confere se está certo? ✅ / ✏️

*(Mostra a IA lendo documento, mas com o humano confirmando.)*

### 2. Áudio: a Joana encerra o turno
> **Joana:** 🎙️ *0:14* "Virei ela pro lado direito ao meio-dia, bebeu uns 600 de água, almoçou metade e dei o remédio do almoço. Ela ficou bem animada quando eu coloquei música."
> **Nina:** Anotei tudo ✅ Obrigada, Joana. Bom descanso!

*(A música é um detalhe de afeto que passa para o próximo turno.)*

### 3. A Nina responde em áudio: a passagem para o Pedro
> **Nina:** 🎙️ *0:12* (voz calma) "Oi, Pedro! A vó passou bem a manhã. Às duas, vira ela para o lado esquerdo e coloca um travesseiro entre os joelhos. Ela bebeu pouca água: oferece um copinho a cada hora. E ela gostou da música hoje, se quiser, coloca de novo."

*(Funcionalidade a anotar: **a Nina fala**. É bom para quem prefere ouvir a ler, como familiares mais velhos ou cuidadoras com pouca leitura. Implementação futura: transformar o texto da passagem em voz.)*

### 4. Agenda: a consulta sem carro
> **Nina → Cláudia:** Sexta, 14h, tem cardiologista. Quem está escalado não tem carro. O Pedro tem e pode acompanhar. Pergunto para ele?
> **Cláudia:** Pode!
> **Pedro:** Eu levo 👍
> **Nina:** Combinado. 📅 Coloquei na agenda de vocês dois e vou lembrar na véspera.

*(Mostra a conexão com o calendário, que já está implementada na aba Agenda.)*

### 5. Fim do dia: a Nina cuida de quem cuida
> **Nina → Cláudia, 21h:** 🎙️ "Oi, Cláudia. Hoje foi um dia tranquilo. Sua mãe tomou todos os remédios, foi virada no horário e ouviu música à tarde. Amanhã quem cobre a tarde é o Pedro. Você também pode descansar. 💛"

*(É o momento emocional do vídeo. Encerrar perto daqui.)*

### 6. Para o médico
> **Cláudia:** Gera o resumo para a consulta de sexta?
> **Nina:** 📄 *relatorio_dona_maria.pdf* Pronto: remédios, água, alimentação e as perguntas que vale levar.

---

## Rascunho do vídeo de 30s (versão 2, não gerar ainda)
| Tempo | Tela | Narração (voz calma e calorosa) |
|---|---|---|
| 0–5s | Mãos da Cláudia com o celular à noite, várias notificações do grupo da família | "Cuidar de quem a gente ama cansa. Ainda mais quando o cuidado é dividido." |
| 5–10s | Chat: a Joana manda um **áudio** (onda animada) → a Nina responde "Anotei, obrigada" | "A Nina escuta quem cuida…" |
| 10–16s | A Nina manda um **áudio** para o Pedro, com a passagem em linguagem simples, e um detalhe de afeto (música) | "…e passa para o próximo, do jeito de cada um." |
| 16–21s | **Documento** de alta lido → rotina montada. Agenda: "O Pedro leva na sexta" 📅 | "Organiza a rotina, a agenda e quem leva na consulta." |
| 21–27s | 21h, mensagem de áudio da Nina para a Cláudia: "Você também pode descansar 💛" | "E lembra quem cuida de que também precisa de cuidado." |
| 27–30s | Logo: **nina · quem cuida de quem cuida** | "Nina. Quem cuida de quem cuida." |

**Notas de produção:**
- Voz neural calma (Thalita ou Francisca). Ou, melhor ainda, uma pessoa do time gravando.
- Bolhas de áudio com onda animada e duração (0:14) deixam claro que a pessoa **fala**, não digita.
- A idosa aparece só pelo nome e por um detalhe de afeto (música), nunca pelo corpo.
- Paleta e logo de `video/marca/` (coral e verde-azulado, fonte Nunito).
- Fechar com sentimento, não com funcionalidade.
