"""Registro central: qual celular (chat do Telegram) está em qual família, convites e cadastro em andamento.
Cada família tem o próprio banco SQLite. A demonstração (Dona Maria) é o banco "demo" (nina.db)."""
import json
import os
import secrets
import sqlite3

from .config import DADOS_DIR, DB_PATH
from .db import conectar, criar_tabelas

DADOS = DADOS_DIR
CONTAS = DADOS / "contas.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS vinculo (chat_id INTEGER PRIMARY KEY, banco TEXT, cuidador_id INTEGER, nome_telegram TEXT);
CREATE TABLE IF NOT EXISTS convite (codigo TEXT PRIMARY KEY, banco TEXT, cuidador_id INTEGER, usado_por INTEGER);
CREATE TABLE IF NOT EXISTS cadastro (chat_id INTEGER PRIMARY KEY, etapa TEXT, dados TEXT);
"""

_c = sqlite3.connect(CONTAS, check_same_thread=False)
_c.row_factory = sqlite3.Row
_c.executescript(SCHEMA)
_c.commit()

_bancos = {}   # banco -> (conn, inode)


def caminho(banco: str):
    return DB_PATH if banco == "demo" else DADOS / f"{banco}.db"


def conectar_banco(banco: str):
    """Conexão por família. Reconecta se o arquivo for recriado (ex.: make demo)."""
    p = caminho(banco)
    if not p.exists():
        if banco == "demo":
            from . import seed
            seed.main()
        else:
            raise FileNotFoundError(p)
    ino = os.stat(p).st_ino
    atual = _bancos.get(banco)
    if not atual or atual[1] != ino:
        conn = conectar(p)
        criar_tabelas(conn)
        _bancos[banco] = (conn, ino)
    return _bancos[banco][0]


# ---------- vínculo celular -> família/cuidador ----------
def vincular(chat_id, banco, cuidador_id, nome_telegram=None):
    _c.execute("INSERT OR REPLACE INTO vinculo VALUES (?,?,?,?)", (chat_id, banco, cuidador_id, nome_telegram))
    _c.commit()


def desvincular(chat_id):
    _c.execute("DELETE FROM vinculo WHERE chat_id=?", (chat_id,)); _c.commit()


def vinculo(chat_id):
    r = _c.execute("SELECT * FROM vinculo WHERE chat_id=?", (chat_id,)).fetchone()
    return dict(r) if r else None


def chats(banco, cuidador_id):
    return [r["chat_id"] for r in _c.execute("SELECT chat_id FROM vinculo WHERE banco=? AND cuidador_id=?",
                                            (banco, cuidador_id))]


def bancos_ativos():
    return [r["banco"] for r in _c.execute("SELECT DISTINCT banco FROM vinculo")]


def migrar_demo():
    """Traz quem entrou pela versão antiga (tabela telegram do nina.db) para o registro central."""
    try:
        conn = conectar_banco("demo")
        for r in conn.execute("SELECT chat_id, cuidador_id, nome_telegram FROM telegram"):
            if not vinculo(r["chat_id"]):
                vincular(r["chat_id"], "demo", r["cuidador_id"], r["nome_telegram"])
    except Exception:
        pass


def familias():
    """Famílias cadastradas do zero: [(banco, nome da pessoa cuidada)]."""
    out = []
    for f in sorted(DADOS.glob("familia_*.db")):
        try:
            conn = conectar_banco(f.stem)
            out.append((f.stem, conn.execute("SELECT nome FROM pessoa WHERE id=1").fetchone()["nome"]))
        except Exception:
            pass
    return out


# ---------- convites ----------
def criar_convite(banco, cuidador_id):
    codigo = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")
    _c.execute("INSERT INTO convite VALUES (?,?,?,NULL)", (codigo, banco, cuidador_id)); _c.commit()
    return codigo


def usar_convite(codigo, chat_id, nome_telegram=None):
    r = _c.execute("SELECT * FROM convite WHERE codigo=?", (codigo,)).fetchone()
    if not r or (r["usado_por"] and r["usado_por"] != chat_id):   # vale uma vez: link encaminhado não entra
        return None
    _c.execute("UPDATE convite SET usado_por=? WHERE codigo=?", (chat_id, codigo)); _c.commit()
    vincular(chat_id, r["banco"], r["cuidador_id"], nome_telegram)
    return r["banco"], r["cuidador_id"]


# ---------- cadastro em andamento ----------
def cadastro(chat_id):
    r = _c.execute("SELECT * FROM cadastro WHERE chat_id=?", (chat_id,)).fetchone()
    return {"etapa": r["etapa"], "dados": json.loads(r["dados"] or "{}")} if r else None


def salvar_cadastro(chat_id, etapa, dados):
    _c.execute("INSERT OR REPLACE INTO cadastro VALUES (?,?,?)", (chat_id, etapa, json.dumps(dados, ensure_ascii=False)))
    _c.commit()


def encerrar_cadastro(chat_id):
    _c.execute("DELETE FROM cadastro WHERE chat_id=?", (chat_id,)); _c.commit()
