# Escopo do projeto — Hack IA Brasil (Track: Saúde)

Coordenação do cuidado domiciliar de idosos acamados: remédios, mudança de posição (prevenção de escara), dieta e hidratação.

> **Número para abrir o pitch:** em um serviço de atendimento domiciliar, um estudo com 194 idosos acamados encontrou prevalência de 31,4% de úlcera por pressão. Em outro, com pacientes em cuidado domiciliar depois da alta, nem todos os pacientes em risco realizavam todas as medidas de prevenção corretamente.

---

## 1. Qual é o problema?

Idosos acamados cuidados em casa desenvolvem escaras, desidratação, desnutrição e erros de remédio que daria para evitar. Isso leva a internações e piora da saúde. Cerca de 1 em cada 3 acamados em atendimento domiciliar já tem escara.

## 2. Quem sente esse problema?

O idoso acamado e, do lado de quem usaria o produto, o **cuidador principal**: o familiar que coordena tudo, monta a escala e responde quando algo dá errado. As **cuidadoras de turno** também sentem, porque chegam sem saber o que aconteceu antes.

## 3. Como resolvem hoje, e por que não basta?

Com grupo de WhatsApp, caderno, papel na geladeira e memória. O cuidado é revezado por várias pessoas, então a informação fica espalhada. Ninguém sabe ao certo se ela foi virada às 14h, quanto bebeu de água hoje ou se o remédio já foi dado. E ninguém percebe a tendência: três dias comendo pouco passam despercebidos.

## 4. O que a demo vai mostrar? (60s)

1. O cuidador principal manda a foto da receita e um áudio com a rotina. A IA monta o cadastro: remédios, dieta, metas de hidratação e a escala de cuidadoras.
2. A cuidadora da tarde faz check-in e recebe o resumo do turno da manhã com as pendências.
3. Ela manda um áudio: "virei ela pro lado esquerdo, deu 200ml de água, almoçou metade". O painel marca as tarefas como feitas.
4. O relógio avança para as 16h30. Aparece o lembrete "mudança de posição atrasada" e o alerta "hidratação abaixo da meta pelo 2º dia".
5. Sai o resumo dos últimos 7 dias para o médico.

## 5. O que vocês NÃO vão fazer?

Diagnóstico, avaliação de ferida por foto, WhatsApp real, notificação no celular, login, mais de um idoso, app mobile e plano de dieta (a IA só registra o que foi comido, não prescreve).

## 6. Como a IA entra, e por que é necessária?

- **Ler o que é bagunçado:** receita por foto e áudios soltos viram dados organizados. Sem IA, o cuidador teria que preencher formulários no meio do cuidado, e ninguém faz isso.
- **Resumir para cada pessoa:** a passagem de turno para a cuidadora e o histórico de vários dias para o médico.
- **Perceber tendências:** cruzar hidratação, alimentação, posição e comportamento ao longo dos dias e explicar o alerta.
- **O que não é IA, de propósito:** horários de remédio, dose duplicada e mudança de posição atrasada são regras fixas no código. Quando a banca perguntar "e se a IA errar?", a resposta é que o que é crítico não depende dela, e os alertas da IA só sinalizam, quem decide é uma pessoa.
- **Modelos:** um LLM com visão e saída em JSON, e transcrição de áudio. Pode ser Gemini, que já faz as duas coisas.

## 7. Quem faz o quê?

- **Peu (dados e IA):** prompts de extração do onboarding e dos registros, os resumos (turno, dia e médico), os alertas de tendência e os dados fictícios da avó.
- **Backend:** modelo de dados e SQLite, API em FastAPI, motor da agenda (gera as tarefas do dia a partir do cadastro e da escala), regras de pendência e o relógio simulado.
- **Os dois juntos:** o painel em Streamlit, o README e o vídeo de backup.

---

**Pergunta para a mentoria:** mostrar o onboarding por IA na demo vale os 15 segundos, ou é melhor começar com a avó já cadastrada?

## Fontes

- Prevalência de úlcera por pressão em serviço de atendimento domiciliar (194 idosos acamados): https://dialnet.unirioja.es/descarga/articulo/8801901.pdf
- Prevalência de úlcera por pressão e contexto do cuidado domiciliar após a alta: https://scielo.br/j/ean/a/JFTPmsk5kfZLVTfbXNWMBCm/?lang=en