import os
from datetime import timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

# Tudo que é dado fica em dados/ (fora do Git): o exemplo (nina.db), as famílias e o registro de contas.
DADOS_DIR = Path(os.getenv("NINA_DADOS", RAIZ / "dados"))
DADOS_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DADOS_DIR / "nina.db"
CACHE_DIR = Path(__file__).resolve().parent / "cache"
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
DEMO_DIR = Path(__file__).resolve().parent / "demo"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# Fuso de João Pessoa (America/Recife), sem horário de verão
FUSO = timezone(timedelta(hours=-3))

# O relógio da demo fica no banco (tabela relogio), compartilhado entre o painel e o bot.
# Os dados fictícios são gerados a partir da data de hoje (veja seed.py).
# 13:50: a Joana está encerrando o turno. O painel mostra o "antes" (posição, água e remédio do
# meio-dia sem registro). O áudio dela resolve tudo, e a passagem vai para o Pedro.
HORA_INICIAL_DEMO = "13:50"

# Ordem de rodízio das posições (regra fixa; o intervalo vem do cadastro)
ROTACAO_POSICOES = ["costas", "direito", "esquerdo"]
TOLERANCIA_ATRASO_MIN = 15    # passou disso, a tarefa fica atrasada
ESCALONAR_APOS_MIN = 30       # passou disso sem resposta, avisa a cuidadora principal

# Sinais graves que sempre disparam alerta urgente, mesmo que a IA não marque (expressões regulares).
# Não disparam quando vêm negados ("não teve febre") nem em expressões comuns ("caiu no sono", "exame de sangue").
PALAVRAS_URGENTES = [r"\bca[ií]u\b", r"\bqueda\b", r"\btombo\b", "falta de ar", "dor no peito", r"\bfebre",
                     "desmai", r"n[aã]o acorda", "sangu", "sangr", "convuls", "engasg"]
EXPRESSOES_COMUNS = [r"ca[ií]u no sono", r"(exames?|coleta|colh\w*|tir\w*)\s+(de\s+)?sangue"]
