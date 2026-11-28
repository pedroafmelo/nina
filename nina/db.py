import sqlite3

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS pessoa (
    id INTEGER PRIMARY KEY,
    nome TEXT, idade INTEGER, condicoes TEXT,
    meta_agua_ml INTEGER,
    intervalo_posicao_min INTEGER,
    modo_remedio TEXT CHECK (modo_remedio IN ('nina', 'app')),
    app_remedio TEXT,
    apelido TEXT,      -- como a família chama: "a vó", "o Seu José"
    genero TEXT DEFAULT 'f',
    criado_em TEXT     -- YYYY-MM-DD HH:MM: nada antes disso conta como atrasado
);
CREATE TABLE IF NOT EXISTS cuidador (
    id INTEGER PRIMARY KEY,
    nome TEXT,
    papel TEXT CHECK (papel IN ('principal', 'profissional', 'familia')),
    descricao TEXT,
    tem_carro INTEGER DEFAULT 0,
    pode_acompanhar INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS turno (
    id INTEGER PRIMARY KEY,
    cuidador_id INTEGER REFERENCES cuidador(id),
    dia TEXT,          -- YYYY-MM-DD
    inicio TEXT,       -- HH:MM
    fim TEXT           -- HH:MM
);
CREATE TABLE IF NOT EXISTS remedio (
    id INTEGER PRIMARY KEY,
    nome TEXT, dose TEXT,
    horarios TEXT,     -- "08:00,18:00"
    instrucao TEXT,
    confirmado INTEGER DEFAULT 0   -- só vira tarefa depois do ✅ humano
);
CREATE TABLE IF NOT EXISTS registro (
    id INTEGER PRIMARY KEY,
    ts TEXT,           -- YYYY-MM-DD HH:MM
    cuidador_id INTEGER REFERENCES cuidador(id),
    tipo TEXT CHECK (tipo IN ('posicao', 'agua', 'refeicao', 'remedio', 'observacao')),
    valor TEXT,        -- posicao: costas|direito|esquerdo · agua: ml · refeicao: tudo|metade|pouco|recusou · remedio: nome
    detalhe TEXT,      -- texto livre / nível da observação (rotina|atencao|urgente)
    origem TEXT DEFAULT 'texto'   -- audio|texto|seed
);
CREATE TABLE IF NOT EXISTS relogio (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    modo TEXT CHECK (modo IN ('demo', 'real')),
    valor TEXT          -- YYYY-MM-DD HH:MM (só no modo demo)
);
CREATE TABLE IF NOT EXISTS telegram (
    chat_id INTEGER PRIMARY KEY,
    cuidador_id INTEGER REFERENCES cuidador(id),
    nome_telegram TEXT
);
CREATE TABLE IF NOT EXISTS presenca (
    id INTEGER PRIMARY KEY,
    cuidador_id INTEGER REFERENCES cuidador(id),
    entrada TEXT,      -- YYYY-MM-DD HH:MM (check-in)
    saida TEXT         -- YYYY-MM-DD HH:MM (check-out), NULL enquanto está no turno
);
CREATE TABLE IF NOT EXISTS pergunta (
    id INTEGER PRIMARY KEY,
    de_id INTEGER, para_id INTEGER, ts TEXT,
    respondida INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS mensagem (      -- histórico do chat no navegador (versão de teste sem Telegram)
    id INTEGER PRIMARY KEY,
    ts TEXT, cuidador_id INTEGER,
    autor TEXT,          -- nina | eu
    texto TEXT, botoes TEXT, usado INTEGER DEFAULT 0,
    doc BLOB, doc_nome TEXT
);
CREATE TABLE IF NOT EXISTS lembrete (    -- controle de repetição por ASSUNTO
    chave TEXT PRIMARY KEY,
    ultimo TEXT,        -- YYYY-MM-DD HH:MM (relógio da família)
    vezes INTEGER
);
CREATE TABLE IF NOT EXISTS aviso_enviado (
    chave TEXT PRIMARY KEY,
    ts TEXT
);
CREATE TABLE IF NOT EXISTS compromisso (
    id INTEGER PRIMARY KEY,
    dia TEXT, hora TEXT, tipo TEXT, local TEXT,
    precisa_acompanhante INTEGER DEFAULT 1,
    precisa_carro INTEGER DEFAULT 0,
    responsavel_id INTEGER REFERENCES cuidador(id)
);
"""


def conectar(path=None):
    conn = sqlite3.connect(path or DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")   # painel e bot usam o mesmo banco
    return conn


def criar_tabelas(conn):
    conn.executescript(SCHEMA)
    conn.commit()
