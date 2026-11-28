PY ?= .venv/bin/python

.PHONY: setup seed testar app bot perfil teste-ia

setup:
	python3 -m venv .venv
	.venv/bin/pip install -q -r requirements.txt
	@test -f .env || cp .env.example .env
	@echo "Coloque sua GEMINI_API_KEY no arquivo .env"

seed:
	$(PY) -m nina.seed

# testa a Nina no navegador (conexão com o Gemini, sem Telegram), com o exemplo da Dona Maria do zero
testar: seed
	.venv/bin/streamlit run app.py

# navegador sem recriar os dados
app:
	.venv/bin/streamlit run app.py

# bot do Telegram (precisa de TELEGRAM_BOT_TOKEN no .env); rode em outro terminal
bot:
	$(PY) bot.py

# Teste rápido do Gemini: texto (ou áudio) -> JSON do relato
teste-ia:
	$(PY) -m nina.ia "virei ela pro lado direito ao meio-dia, bebeu uns 600 de água, almoçou metade e dei a metformina no almoço. A pele embaixo das costas tá meio vermelha"

# nome, foto, descrição e comandos do bot (rodar uma vez)
perfil:
	$(PY) perfil_bot.py
