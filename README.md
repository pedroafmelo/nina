# nina: quem cuida de quem cuida

[![testes](https://github.com/pedroafmelo/nina/actions/workflows/testes.yml/badge.svg)](https://github.com/pedroafmelo/nina/actions/workflows/testes.yml)

**Hack IA Brasil 2026 · Track Saúde**

A Nina coordena o cuidado domiciliar de idosos acamados quando **várias pessoas revezam o cuidado**. O cuidador fala um áudio no fim do turno, a IA entende e atualiza o painel do dia (posição, água, alimentação, remédios), e a **passagem de turno** chega para o próximo cuidador **do jeito certo para cada um**: objetiva para a cuidadora profissional, simples e carinhosa para o neto.

> Outros apps organizam a informação do idoso. **A Nina organiza as pessoas que cuidam dele.**

## Como rodar
**A Nina de verdade mora no Telegram** (melhor experiência: cada pessoa no próprio celular, com áudio e avisos):
```bash
make setup        # cria .venv, instala dependências e cria o .env
# no .env: GEMINI_API_KEY (grátis em aistudio.google.com) e TELEGRAM_BOT_TOKEN (crie um bot no @BotFather)
make bot          # e fale com o seu bot no Telegram: /start
```
**Só quer testar a conexão com o Gemini, sem Telegram?** (mesma Nina, no navegador):
```bash
make testar       # abre http://localhost:8501: testa o Gemini sem Telegram (sem chave, usa respostas gravadas)
```
**Com Docker** (sem instalar Python):
```bash
docker compose up                       # teste no navegador: http://localhost:8501
docker compose --profile telegram up    # navegador + bot do Telegram (chaves no .env)
```

**Testes:** `make test` roda 20 testes, sem internet nem chaves: regras, proteções, cadastro, agenda e leitura da IA. Eles também rodam no GitHub a cada push.

Requer Python 3.10+ (ou Docker).

## Telegram: @nina_hack_ai_bot
```bash
make bot       # precisa de TELEGRAM_BOT_TOKEN no .env
make perfil    # (uma vez) nome, foto, descrição e comandos do bot
```
- **Testar com um exemplo (Dona Maria):** escolha ser Cláudia (filha), Joana (cuidadora) ou Pedro (neto).
- **Cadastrar a sua família do zero:** por texto, áudio, foto da receita ou PDF. A Nina gera links de convite para cada cuidador.
- No dia a dia: ✅ Cheguei · áudio com o que fez · 👋 Saindo (a passagem vai sozinha para o próximo) · avisos automáticos · consulta com quem tem carro.

## Roteiro da demo
1. Às **13:50** a Joana (cuidadora) está encerrando o turno. O painel mostra posição atrasada, pouca água e o remédio do meio-dia sem registro.
2. Ela grava: *"virei ela pro lado direito ao meio-dia, bebeu uns 600 de água, almoçou metade e dei a metformina no almoço. A pele embaixo das costas tá meio vermelha."*
3. O painel se atualiza sozinho. Na aba **Passagem de turno**, as duas versões aparecem lado a lado.
4. **+2 h** no relógio: a mudança de posição atrasa e **a Cláudia (filha) é avisada**. Aparece também o alerta da **consulta de sexta sem acompanhante com carro**.
5. Aba **Agenda**: um clique em "Pedro vai acompanhar", depois **"Adicionar ao Google Agenda"** ou baixar o `.ics` (Google, iPhone, Outlook), com lembrete na véspera e 2h antes.
6. **Relatório médico** dos últimos 7 dias, em PDF.

## Onde está a IA (e onde não está, de propósito)
| IA (Gemini) | Regras fixas (`nina/rotina.py`) |
|---|---|
| Áudio ou texto livre → JSON estruturado (posição, água, refeição, remédio, observações) | Próxima posição e horário, atraso, meta de água |
| Passagem de turno escrita para o papel de quem lê | Aviso à cuidadora principal (escalonamento) |
| Relatório médico com tendências e perguntas | Remédio só vira tarefa com confirmação humana. Palavras de alerta (queda, febre…) sempre disparam alerta urgente |

- **Remédios em dois modos:** se a família já usa um app de remédio, ele é a única fonte de horários e doses, e a Nina só lembra de conferir e registra. Sem app, a Nina usa os remédios cadastrados e confirmados.
- A IA **não diagnostica, não prescreve e não define dose**.

## Ferramentas e modelos
- Google Gemini (`google-genai`), modelo configurável em `GEMINI_MODEL`: entende áudio e devolve JSON estruturado.
- Streamlit, SQLite e fpdf2.
- Desenvolvido com apoio de ferramentas de código com IA (Claude Code), como permitido pelo regulamento.

## Dados e privacidade
Todos os dados da demo são **fictícios**. Num uso real, dados de saúde são sensíveis (LGPD art. 11): exigem consentimento do idoso ou do responsável legal, e cada papel vê só o que precisa.

## Limitações
Sem login, sem WhatsApp real, um idoso por instalação, sem integração com apps de remédio (não há API pública). Telegram fica como próximo passo.
