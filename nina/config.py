import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

DB_PATH = RAIZ / "nina.db"
CACHE_DIR = Path(__file__).resolve().parent / "cache"
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Dia fictício da demo: terça-feira. A consulta é na sexta, dia 20.
DIA_DEMO = date(2026, 11, 17)
# 13:50: a Joana está encerrando o turno. O painel mostra o "antes" (posição, água e remédio do
# meio-dia sem registro). O áudio dela resolve tudo, e a passagem vai para o Pedro.
HORA_INICIAL_DEMO = "13:50"

# Ordem de rodízio das posições (regra fixa; o intervalo vem do cadastro)
ROTACAO_POSICOES = ["costas", "direito", "esquerdo"]
TOLERANCIA_ATRASO_MIN = 15    # passou disso, a tarefa fica atrasada
ESCALONAR_APOS_MIN = 30       # passou disso sem resposta, avisa a cuidadora principal

# Palavras que sempre disparam alerta urgente, mesmo que a IA não marque
PALAVRAS_URGENTES = ["caiu", "queda", "falta de ar", "dor no peito", "febre", "desmaio",
                     "desmaiou", "não acorda", "nao acorda", "sangue", "convuls", "engasg"]
