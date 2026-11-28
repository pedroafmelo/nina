"""Os testes rodam sem internet e sem chaves: pasta de dados temporária e IA em modo de respostas gravadas."""
import os
import sys
import tempfile
from pathlib import Path

# precisa ser antes de importar o pacote nina (a configuração é lida na importação)
os.environ["NINA_DADOS"] = tempfile.mkdtemp(prefix="nina-testes-")
os.environ["GEMINI_API_KEY"] = ""
os.environ["TELEGRAM_BOT_TOKEN"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from nina import contas, rotina, seed  # noqa: E402


@pytest.fixture
def conn():
    """Exemplo da Dona Maria recriado do zero, com o relógio em 13:50."""
    seed.main()
    return contas.conectar_banco("demo")


@pytest.fixture
def gente(conn):
    return {c["nome"]: c for c in rotina.cuidadores(conn)}
