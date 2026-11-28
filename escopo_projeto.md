# Escopo do projeto: Nina, Hack IA Brasil (Track: Saúde)

**Nina: quem cuida de quem cuida.** Coordenação do cuidado domiciliar de idosos acamados: remédios, mudança de posição (prevenção de escara), dieta, hidratação e a agenda de quem cuida.

> **Número para abrir o pitch:** em um serviço de atendimento domiciliar, um estudo com 194 idosos acamados encontrou prevalência de 31,4% de úlcera por pressão. Em outro, com pacientes em cuidado domiciliar depois da alta, nem todos os pacientes em risco realizavam todas as medidas de prevenção corretamente.
>
> *No pitch, falar "um estudo encontrou 31,4%" em vez de "1 em cada 3 acamados". É um estudo só, não dá para generalizar.*

---

## 1. Qual é o problema?

Idosos acamados cuidados em casa desenvolvem escaras, desidratação, desnutrição e erros de remédio que daria para evitar. Isso leva a internações e piora da saúde. Em um estudo com idosos acamados em atendimento domiciliar, 31,4% já tinham escara.

## 2. Quem sente esse problema?

O idoso acamado e, do lado de quem usaria o produto, o **cuidador principal**: o familiar que coordena tudo, monta a escala e responde quando algo dá errado. As **cuidadoras de turno** também sentem, porque chegam sem saber o que aconteceu antes. O mesmo vale para os **familiares que ajudam em alguns turnos**, como o neto à tarde ou a filha no fim de semana, que não têm formação em cuidado.

## 3. Como resolvem hoje, e por que não basta?

Com grupo de WhatsApp, caderno, papel na geladeira e memória. O cuidado é revezado por várias pessoas, então a informação fica espalhada. Ninguém sabe ao certo se ela foi virada às 14h, quanto bebeu de água hoje ou se o remédio já foi dado. E ninguém percebe a tendência: três dias comendo pouco passam despercebidos. A consulta marcada para o dia 20 só vira problema no dia 19, quando alguém percebe que quem está escalado não tem carro.

## 4. O que a demo vai mostrar? (60s)

1. O cuidador principal manda a foto da receita e um áudio com a rotina. A IA monta o cadastro: remédios, dieta, metas de hidratação e a escala de cuidadoras.
2. Check-in das 14h. **A mesma passagem de turno aparece em duas versões, lado a lado**: uma para a cuidadora profissional e outra para o neto (veja a seção 8).
3. A cuidadora manda um áudio: "virei ela pro lado esquerdo, deu 200ml de água, almoçou metade". O painel marca as tarefas como feitas.
4. O relógio avança para as 16h30. Aparece o lembrete "mudança de posição atrasada" e o alerta "hidratação abaixo da meta pelo 2º dia". Sem confirmação, **o cuidador principal é avisado**.
5. Alerta da agenda: "Dia 20, 14h, cardiologista. Quem está escalado não tem carro. O Pedro tem e está livre. Pergunto para ele?"
6. Sai o resumo dos últimos 7 dias para o médico.

## 5. O que vocês NÃO vão fazer?

Diagnóstico, avaliação de ferida por foto, WhatsApp real, notificação no celular, login, mais de um idoso, app mobile, plano de dieta (a IA só registra o que foi comido, não prescreve) e **integração com apps de remédio**. Medisafe e MyTherapy não têm API pública, até onde sabemos, e o app Saúde do iPhone só seria acessível por um app nativo de iOS.

## 6. Como a IA entra, e por que é necessária?

- **Ler o que é bagunçado:** receita por foto e áudios soltos viram dados organizados. Sem IA, o cuidador teria que preencher formulários no meio do cuidado, e ninguém faz isso.
- **Falar a língua de cada pessoa:** a mesma informação sai em linguagem de plantão para a cuidadora profissional e em linguagem simples e carinhosa para o familiar. O histórico de vários dias vai para o médico.
- **Perceber tendências e buracos:** cruzar hidratação, alimentação, posição e comportamento ao longo dos dias. Cruzar a agenda com a escala (quem pode acompanhar a consulta, quem tem carro) e explicar o alerta.
- **O que não é IA, de propósito:** horários de remédio, dose duplicada, mudança de posição atrasada e escalonamento são regras fixas no código. Quando a banca perguntar "e se a IA errar?", a resposta é que o que é crítico não depende dela, e os alertas da IA só sinalizam, quem decide é uma pessoa.
- **Modelos:** um LLM com visão e saída em JSON, e transcrição de áudio. Pode ser Gemini, que já faz as duas coisas.

## 7. Quem faz o quê?

- **Peu (dados e IA):** prompts de extração do onboarding e dos registros, os resumos (turno em duas linguagens, dia e médico), os alertas de tendência e da agenda e os dados fictícios da avó.
- **Backend:** modelo de dados e SQLite, API em FastAPI, motor da agenda (gera as tarefas do dia a partir do cadastro e da escala), compromissos com requisitos (acompanhante, carro), regras de pendência e escalonamento e o relógio simulado.
- **Os dois juntos:** o painel em Streamlit, o README e o vídeo de backup.

---

## 8. A mesma passagem de turno, duas linguagens

Mesmo dia (terça, 14h) e mesmos fatos. Só muda quem vai ler. Na demo, aparece **lado a lado**.

**Para a Joana (cuidadora profissional):**
> **Terça, 14h. Passagem do turno da manhã.**
> Virada às 12h para o lado direito; **próxima mudança às 14h, para o lado esquerdo**.
> Água: 600 ml de 1,5 L.
> Almoço: comeu metade.
> Remédio das 8h dado.
> **Próximo remédio às 18h, com o jantar.**
> Pele da região sacral avermelhada: observar.

**Para o Pedro (neto):**
> Oi Pedro! A vó passou bem a manhã 💛
> Às **14h** é hora de virar ela para o **lado esquerdo**; da última vez ela ficou virada para a direita. Coloca um travesseiro entre os joelhos dela.
> Ela bebeu pouca água até agora, então oferece um copo a cada hora.
> Às **18h** tem o remédio, junto com o jantar. Me avisa aqui quando der ✅

## 9. Lembretes ao longo do dia

A agenda do dia sai do cadastro e da escala. Cada lembrete vai para **quem está no turno**, na linguagem dessa pessoa:

- **Mudança de posição**, no intervalo combinado com a equipe de saúde (ex.: a cada 2h), sempre dizendo **qual foi a última posição**.
- **Água**, com a meta do dia e o quanto falta.
- **Refeições e lanches** ("10h, hora da fruta"), com registro de quanto comeu.
- **Remédios** (veja a seção 10).
- **Compromissos**: consulta, exame, fisioterapia. Com antecedência, a Nina confere se há alguém escalado que **pode acompanhar** e que **tem carro**. Se não houver, avisa o cuidador principal e sugere quem pode ir.
- **Sem confirmação**, a Nina lembra de novo em 15 minutos e, depois, **avisa o cuidador principal**.

## 10. Remédios: dois modos (escolhidos no cadastro)

| | **A família já usa um app de remédio** (Medisafe, MyTherapy, Saúde do iPhone…) | **A família não usa app** |
|---|---|---|
| Quem diz remédio, dose e horário | **O app da família**. A Nina não cria lembrete de dose | A Nina, a partir da foto da receita, **com confirmação humana** |
| O que a Nina faz | No check-in: "confira no app os remédios do seu turno". Pergunta se foi dado e registra | Lembra no horário, pede confirmação e alerta dose duplicada |
| Por quê | **Uma fonte só da verdade.** Dois sistemas lembrando do mesmo remédio é como acontece dose dobrada | Horário e dose são regra fixa no código, não IA |

Nos dois modos, a confirmação ("dado às 18h05 pelo Pedro") entra na passagem de turno, no resumo do dia e no relatório para o médico.

---

**Pergunta para a mentoria:** mostrar o onboarding por IA na demo vale os 15 segundos, ou é melhor começar com a avó já cadastrada?

## Fontes

- Prevalência de úlcera por pressão em serviço de atendimento domiciliar (194 idosos acamados): https://dialnet.unirioja.es/descarga/articulo/8801901.pdf
- Prevalência de úlcera por pressão e contexto do cuidado domiciliar após a alta: https://scielo.br/j/ean/a/JFTPmsk5kfZLVTfbXNWMBCm/?lang=en
