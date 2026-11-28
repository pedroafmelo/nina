"""Dados FICTÍCIOS da demo: Dona Maria, 84, acamada, com 7 dias de histórico.
Padrões plantados de propósito:
- água abaixo da meta nos 2 últimos dias
- comendo pouco 3 dias seguidos
- pele avermelhada no fim das costas observada ontem e hoje
"""
from datetime import date, timedelta

from .config import DB_PATH, HORA_INICIAL_DEMO
from .db import conectar, criar_tabelas


def iso(d):
    return d.isoformat()


def main():
    DIA_DEMO = date.today()   # os dados são sempre relativos a hoje
    # quem já entrou pelo Telegram continua cadastrado depois de recriar os dados
    vinculos = []
    if DB_PATH.exists():
        try:
            velho = conectar()
            vinculos = [tuple(r) for r in velho.execute("SELECT chat_id, cuidador_id, nome_telegram FROM telegram")]  # legado
            velho.close()
        except Exception:
            pass
    for sufixo in ("", "-wal", "-shm"):   # o modo WAL cria arquivos auxiliares
        f = DB_PATH.with_name(DB_PATH.name + sufixo)
        if f.exists():
            f.unlink()
    conn = conectar()
    criar_tabelas(conn)
    c = conn.cursor()

    c.execute("INSERT INTO pessoa (id, nome, idade, condicoes, meta_agua_ml, intervalo_posicao_min, modo_remedio, "
              "app_remedio, apelido, genero) VALUES (1, 'Dona Maria', 84, 'Acamada · Hipertensão · Diabetes tipo 2', "
              "1500, 120, 'nina', NULL, 'a vó', 'f')")

    cuidadores = [
        (1, "Cláudia", "principal", "filha, coordena o cuidado", 1, 1),
        (2, "Joana", "profissional", "cuidadora, manhãs", 0, 1),
        (3, "Pedro", "familia", "neto, tardes", 1, 1),
    ]
    c.executemany("INSERT INTO cuidador VALUES (?,?,?,?,?,?)", cuidadores)

    c.executemany("INSERT INTO remedio (nome, dose, horarios, instrucao, confirmado) VALUES (?,?,?,?,1)", [
        ("Losartana", "50 mg", "08:00", "em jejum"),
        ("Metformina", "850 mg", "12:00,18:00", "junto com a refeição"),
    ])

    # Escala: 7 dias para trás até 4 dias à frente
    turnos = []
    for k in range(-7, 5):
        d = iso(DIA_DEMO + timedelta(days=k))
        turnos += [(2, d, "07:00", "14:00"), (3, d, "14:00", "19:00"), (1, d, "19:00", "23:59")]
    c.executemany("INSERT INTO turno (cuidador_id, dia, inicio, fim) VALUES (?,?,?,?)", turnos)

    # Daqui a 3 dias: a Joana fica até as 16h. A consulta é às 14h e ela não tem carro.
    sexta = iso(DIA_DEMO + timedelta(days=3))
    c.execute("UPDATE turno SET fim='16:00' WHERE cuidador_id=2 AND dia=?", (sexta,))
    c.execute("UPDATE turno SET inicio='16:00' WHERE cuidador_id=3 AND dia=?", (sexta,))
    c.execute("INSERT INTO compromisso (dia, hora, tipo, local, precisa_acompanhante, precisa_carro) "
              "VALUES (?, '14:00', 'Cardiologista', 'Clínica São Lucas (fictícia)', 1, 1)", (sexta,))

    regs = []

    def reg(dia, hora, quem, tipo, valor, detalhe=""):
        regs.append((f"{iso(dia)} {hora}", quem, tipo, str(valor), detalhe, "seed"))

    posicoes = ["costas", "direito", "esquerdo"]
    for k in range(-7, 0):
        d = DIA_DEMO + timedelta(days=k)
        dias_ate_hoje = -k
        # mudança de posição a cada 2h (de vez em quando atrasa)
        for i, h in enumerate(range(6, 23, 2)):
            quem = 2 if h < 14 else (3 if h < 19 else 1)
            atraso = 40 if (h == 16 and k in (-3, -1)) else 0
            reg(d, f"{h:02d}:{atraso:02d}", quem, "posicao", posicoes[i % 3])
        agua = [250, 250, 300, 250, 300, 250] if dias_ate_hoje > 2 else [200, 150, 250, 150, 200]
        for j, ml in enumerate(agua):
            h = 8 + j * 2
            reg(d, f"{h:02d}:10", 2 if h < 14 else 3, "agua", ml)
        comida = "tudo" if dias_ate_hoje > 3 else "pouco"
        reg(d, "07:30", 2, "refeicao", "tudo" if dias_ate_hoje > 3 else "metade", "café da manhã")
        reg(d, "12:00", 2, "refeicao", comida, "almoço")
        reg(d, "18:00", 3, "refeicao", comida, "jantar")
        reg(d, "08:00", 2, "remedio", "Losartana")
        reg(d, "12:05", 2, "remedio", "Metformina")
        if k != -2:   # um esquecimento: 20 de 21 doses
            reg(d, "18:05", 3, "remedio", "Metformina")
    reg(DIA_DEMO - timedelta(days=1), "10:00", 2, "observacao", "Pele avermelhada na região sacral", "atencao")

    # Manhã de hoje (turno da Joana, até 12h). O relato das 14h vem pelo áudio na demo.
    hoje = DIA_DEMO
    for h, p in [(6, "direito"), (8, "esquerdo"), (10, "costas")]:  # próxima: direito às 12h
        reg(hoje, f"{h:02d}:00", 2, "posicao", p)
    reg(hoje, "07:30", 2, "refeicao", "metade", "café da manhã")
    reg(hoje, "08:00", 2, "remedio", "Losartana")
    reg(hoje, "08:10", 2, "agua", 200)
    reg(hoje, "10:10", 2, "agua", 200)

    c.executemany("INSERT INTO registro (ts, cuidador_id, tipo, valor, detalhe, origem) VALUES (?,?,?,?,?,?)", regs)
    c.execute("INSERT INTO relogio VALUES (1, 'demo', ?)", (f"{iso(DIA_DEMO)} {HORA_INICIAL_DEMO}",))
    c.executemany("INSERT INTO telegram VALUES (?,?,?)", vinculos)
    conn.commit()
    print(f"Seed OK: {len(regs)} registros em {DB_PATH.name} · {len(vinculos)} contato(s) do Telegram mantido(s)")


if __name__ == "__main__":
    main()
