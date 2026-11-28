"""Cria uma família nova (banco próprio) a partir do que a IA extraiu na conversa e o humano confirmou."""
import secrets
import time
from datetime import date, timedelta

from . import contas, rotina
from .db import conectar, criar_tabelas

DIAS = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]


def criar_familia(dados: dict, criador_idx: int, criador_chat: int, nome_telegram: str = None):
    """dados = {"pessoa": {...}, "equipe": {"cuidadores": [...]}, "remedios": {...}, "rotina": {...}}.
    criador_idx: posição do criador na lista de cuidadores (ou -1 se ele não estava na lista)."""
    banco = f"familia_{int(time.time())}_{secrets.token_hex(3)}"   # único mesmo se duas famílias se cadastrarem juntas
    conn = conectar(contas.caminho(banco))
    criar_tabelas(conn)
    p, rot, rem = dados["pessoa"], dados.get("rotina") or {}, dados.get("remedios") or {}
    condicoes = p.get("condicoes") or ""
    if p.get("acamado") and "acamad" not in condicoes.lower():
        condicoes = ("Acamada · " if p.get("genero", "f") == "f" else "Acamado · ") + condicoes
    if p.get("alergias"):
        condicoes += f" · Alergias: {p['alergias']}"
    conn.execute("""INSERT INTO pessoa (id, nome, idade, condicoes, meta_agua_ml, intervalo_posicao_min, modo_remedio,
                    app_remedio, apelido, genero, criado_em) VALUES (1,?,?,?,?,?,?,?,?,?,?)""",
                 (p["nome"], p.get("idade"), condicoes.strip(" ·"), rot.get("meta_agua_ml") or 1500,
                  rot.get("intervalo_posicao_min") if rot.get("intervalo_posicao_min") is not None
                  else (120 if p.get("acamado") else 0),
                  "app" if rem.get("usa_app") else "nina", rem.get("nome_app"),
                  p.get("apelido") or p["nome"], p.get("genero") or "f", rotina.agora_real().strftime("%Y-%m-%d %H:%M")))

    cuidadores = list((dados.get("equipe") or {}).get("cuidadores") or [])
    if criador_idx < 0:
        cuidadores.insert(0, {"nome": nome_telegram or "Eu", "papel": "familia", "descricao": "família, coordena o cuidado",
                              "tem_carro": None, "dias": [], "inicio": None, "fim": None})
        criador_idx = 0
    ids = []
    for i, c in enumerate(cuidadores):
        papel = "principal" if i == criador_idx else c.get("papel", "familia")
        cur = conn.execute("INSERT INTO cuidador (nome, papel, descricao, tem_carro, pode_acompanhar) VALUES (?,?,?,?,1)",
                           (c["nome"], papel, c.get("descricao") or papel, 1 if c.get("tem_carro") else 0))
        ids.append(cur.lastrowid)
        if c.get("inicio") and c.get("fim"):
            dias = c.get("dias") or DIAS
            for k in range(0, 21):
                d = date.today() + timedelta(days=k)
                if DIAS[d.weekday()] in dias:
                    conn.execute("INSERT INTO turno (cuidador_id, dia, inicio, fim) VALUES (?,?,?,?)",
                                 (ids[-1], d.isoformat(), c["inicio"], c["fim"]))
    for r in rem.get("remedios") or []:
        conn.execute("INSERT INTO remedio (nome, dose, horarios, instrucao, confirmado) VALUES (?,?,?,?,1)",
                     (r["nome"], r.get("dose") or "", ",".join(r.get("horarios") or []), r.get("instrucao") or ""))
    conn.execute("INSERT INTO relogio VALUES (1, 'real', NULL)")
    conn.commit()
    conn.close()

    contas.vincular(criador_chat, banco, ids[criador_idx], nome_telegram)
    convites = [(cuidadores[i]["nome"], contas.criar_convite(banco, ids[i])) for i in range(len(ids)) if i != criador_idx]
    return banco, convites
