"""REGRAS FIXAS (sem IA): estado do dia, próxima posição, atrasos, escalonamento e agenda.
Tudo que é crítico mora aqui. A IA só extrai dados do relato e escreve textos."""
import re
from datetime import datetime, timedelta

from .config import (ESCALONAR_APOS_MIN, EXPRESSOES_COMUNS, FUSO, PALAVRAS_URGENTES, ROTACAO_POSICOES,
                     TOLERANCIA_ATRASO_MIN)

FMT = "%Y-%m-%d %H:%M"


def _dt(s):
    return datetime.strptime(s, FMT)


# ---------- relógio compartilhado (painel + bot) ----------
def agora(conn) -> datetime:
    r = conn.execute("SELECT modo, valor FROM relogio WHERE id=1").fetchone()
    if r and r["modo"] == "demo":
        return _dt(r["valor"])
    return datetime.now(FUSO).replace(tzinfo=None, second=0, microsecond=0)


def agora_real() -> datetime:
    return datetime.now(FUSO).replace(tzinfo=None, second=0, microsecond=0)


def _criado_em(conn):
    r = conn.execute("SELECT criado_em FROM pessoa WHERE id=1").fetchone()
    return _dt(r["criado_em"]) if r and r["criado_em"] else None


def definir_relogio(conn, modo: str, valor: datetime = None):
    conn.execute("INSERT OR REPLACE INTO relogio VALUES (1, ?, ?)", (modo, valor.strftime(FMT) if valor else None))
    conn.commit()


def avancar_relogio(conn, minutos: int):
    definir_relogio(conn, "demo", agora(conn) + timedelta(minutes=minutos))


def modo_relogio(conn) -> str:
    r = conn.execute("SELECT modo FROM relogio WHERE id=1").fetchone()
    return r["modo"] if r else "real"


def pessoa(conn):
    return dict(conn.execute("SELECT * FROM pessoa WHERE id=1").fetchone())


def cuidadores(conn):
    return [dict(r) for r in conn.execute("SELECT * FROM cuidador ORDER BY id")]


def cuidador(conn, cid):
    return dict(conn.execute("SELECT * FROM cuidador WHERE id=?", (cid,)).fetchone())


def principal(conn):
    return dict(conn.execute("SELECT * FROM cuidador WHERE papel='principal' LIMIT 1").fetchone())


def no_turno(conn, agora: datetime):
    r = conn.execute("""SELECT c.* FROM turno t JOIN cuidador c ON c.id=t.cuidador_id
                        WHERE t.dia=? AND t.inicio<=? AND t.fim>? LIMIT 1""",
                     (agora.date().isoformat(), agora.strftime("%H:%M"), agora.strftime("%H:%M"))).fetchone()
    return dict(r) if r else None


def registros_do_dia(conn, agora: datetime, tipo=None):
    q = "SELECT r.*, c.nome AS autor FROM registro r LEFT JOIN cuidador c ON c.id=r.cuidador_id WHERE ts LIKE ? AND ts<=?"
    args = [agora.date().isoformat() + "%", agora.strftime(FMT)]
    if tipo:
        q += " AND tipo=?"; args.append(tipo)
    return [dict(r) for r in conn.execute(q + " ORDER BY ts", args)]


# ---------- posição ----------
ROTULO = {"costas": "de costas", "direito": "lado direito", "esquerdo": "lado esquerdo"}


def rotulo(pos):
    return ROTULO.get(pos, pos or "—")


def apelido(p: dict) -> str:
    return p.get("apelido") or p["nome"]


def proxima_posicao(atual):
    i = ROTACAO_POSICOES.index(atual) if atual in ROTACAO_POSICOES else -1
    return ROTACAO_POSICOES[(i + 1) % len(ROTACAO_POSICOES)]


def estado_posicao(conn, agora):
    p = pessoa(conn)
    if not p["intervalo_posicao_min"]:   # não é acamado: sem rodízio de posição
        return {"ultima": None, "proxima": None, "quando": agora, "status": "desligado", "atraso_min": 0}
    ult = conn.execute("SELECT * FROM registro WHERE tipo='posicao' AND ts<=? ORDER BY ts DESC LIMIT 1",
                       (agora.strftime(FMT),)).fetchone()
    if not ult:
        return {"ultima": None, "proxima": "costas", "quando": agora, "status": "pendente", "atraso_min": 0}
    quando = _dt(ult["ts"]) + timedelta(minutes=p["intervalo_posicao_min"])
    atraso = int((agora - quando).total_seconds() // 60)
    status = "atrasada" if atraso > TOLERANCIA_ATRASO_MIN else ("agora" if atraso >= 0 else "ok")
    return {"ultima": ult["valor"], "ultima_hora": ult["ts"][-5:], "proxima": proxima_posicao(ult["valor"]),
            "quando": quando, "status": status, "atraso_min": max(0, atraso)}


# ---------- água / refeições / remédios ----------
def estado_agua(conn, agora):
    meta = pessoa(conn)["meta_agua_ml"]
    total = sum(int(r["valor"]) for r in registros_do_dia(conn, agora, "agua"))
    # meta proporcional ao horário (6h–22h)
    frac = min(1.0, max(0.0, (agora.hour + agora.minute / 60 - 6) / 16))
    esperado = int(meta * frac)
    criado = _criado_em(conn)
    if criado and criado.date() == agora.date():   # cadastrou hoje: a meta conta a partir do cadastro
        frac_criado = min(1.0, max(0.0, (criado.hour + criado.minute / 60 - 6) / 16))
        esperado = int(meta * max(0.0, frac - frac_criado))
    return {"total": total, "meta": meta, "esperado_agora": esperado, "abaixo": esperado >= 300 and total < esperado * 0.75}   # logo cedo (ou logo após o cadastro) não cobra


def estado_remedios(conn, agora):
    p = pessoa(conn)
    if p["modo_remedio"] == "app":
        dados = registros_do_dia(conn, agora, "remedio")
        return {"modo": "app", "app": p["app_remedio"], "confirmados": dados, "itens": []}
    dados = registros_do_dia(conn, agora, "remedio")
    criado = _criado_em(conn)
    itens = []
    for r in conn.execute("SELECT * FROM remedio WHERE confirmado=1"):
        for h in r["horarios"].split(","):
            alvo = datetime.combine(agora.date(), datetime.strptime(h, "%H:%M").time())
            if criado and alvo < criado:   # dose de antes do cadastro: não cobra
                continue
            dado = any(d["valor"].lower() == r["nome"].lower() and abs((_dt(d["ts"]) - alvo).total_seconds()) < 3 * 3600
                       for d in dados)
            if dado: st = "dado"
            elif agora < alvo: st = "pendente"
            elif (agora - alvo).total_seconds() / 60 > TOLERANCIA_ATRASO_MIN: st = "atrasado"
            else: st = "agora"
            itens.append({"nome": r["nome"], "dose": r["dose"], "hora": h, "instrucao": r["instrucao"], "status": st})
    itens.sort(key=lambda x: x["hora"])
    return {"modo": "nina", "itens": itens}


def observacoes_recentes(conn, agora, dias=2):
    desde = (agora - timedelta(days=dias)).strftime(FMT)
    return [dict(r) for r in conn.execute(
        "SELECT * FROM registro WHERE tipo='observacao' AND ts>=? AND ts<=? ORDER BY ts", (desde, agora.strftime(FMT)))]


def _ml(v):
    return f"{int(v):,}".replace(",", ".")


# ---------- avisos e escalonamento ----------
def avisos(conn, agora):
    out = []
    pos = estado_posicao(conn, agora)
    resp = no_turno(conn, agora)
    princ = principal(conn)
    # "tipo" e "id" identificam o ASSUNTO (não o texto): é por eles que a Nina controla quando lembrar de novo
    quando = pos["quando"].strftime(FMT)
    dia = agora.date().isoformat()
    if pos["status"] == "atrasada":
        out.append({"tipo": "posicao", "id": f"posicao:{quando}", "nivel": "atencao",
                    "para": resp["nome"] if resp else princ["nome"],
                    "texto": f"Mudança de posição atrasada {pos['atraso_min']} min (virar para: {rotulo(pos['proxima'])})."})
        if pos["atraso_min"] >= ESCALONAR_APOS_MIN:
            quem = resp["nome"] if resp else "ninguém no turno"
            out.append({"tipo": "escala", "id": f"escala:{quando}", "nivel": "urgente", "para": princ["nome"],
                        "quem": resp["nome"] if resp else None, "quem_id": resp["id"] if resp else None,
                        "texto": f"Sem confirmação de {quem}: mudança de posição atrasada {pos['atraso_min']} min."})
    for r in estado_remedios(conn, agora)["itens"]:
        if r["status"] == "atrasado":
            out.append({"tipo": "remedio", "id": f"remedio:{r['nome']}:{r['hora']}:{dia}", "nivel": "urgente",
                        "para": princ["nome"], "remedio": r["nome"], "hora": r["hora"],
                        "texto": f"Dose de {r['nome']} das {r['hora']} ainda não foi confirmada."})
    agua = estado_agua(conn, agora)
    if agua["abaixo"]:
        out.append({"tipo": "agua", "id": f"agua:{dia}", "nivel": "atencao", "para": resp["nome"] if resp else princ["nome"],
                    "total": agua["total"], "meta": agua["meta"],
                    "texto": f"Água abaixo do esperado: {_ml(agua['total'])} ml até agora. A esta hora, o esperado era uns "
                            f"{_ml(round(agua['esperado_agora'] / 50) * 50)} ml (a meta do dia é {_ml(agua['meta'])} ml)."})
    for o in observacoes_recentes(conn, agora, dias=1):
        if o["detalhe"] == "urgente":
            out.append({"tipo": "urgente", "id": f"urgente:{o['id']}", "nivel": "urgente", "para": princ["nome"],
                        "texto": o["valor"]})
    out += alertas_agenda(conn, agora)
    return out


def alertas_agenda(conn, agora, dias=7):
    out = []
    ate = (agora + timedelta(days=dias)).date().isoformat()
    for comp in conn.execute("SELECT * FROM compromisso WHERE dia>=? AND dia<=?", (agora.date().isoformat(), ate)):
        if comp["responsavel_id"]:
            continue
        quando = datetime.strptime(f"{comp['dia']} {comp['hora']}", FMT)
        escalado = no_turno(conn, quando)
        if comp["precisa_carro"] and (not escalado or not escalado["tem_carro"]):
            livres = [c for c in cuidadores(conn) if c["tem_carro"] and c["pode_acompanhar"]
                      and (not escalado or c["id"] != escalado["id"])]
            livres.sort(key=lambda c: c["papel"] == "principal")   # quem coordena é o último recurso
            sug = livres[0]["nome"] if livres else None
            dia_fmt = quando.strftime("%d/%m")
            texto = (f"Dia {dia_fmt}, {comp['hora']}: {comp['tipo']}. "
                     f"Quem está escalado ({escalado['nome'] if escalado else 'ninguém'}) não tem carro.")
            if sug:
                texto += f" {sug} tem carro e pode acompanhar. Pergunto?"
            out.append({"tipo": "consulta", "id": f"consulta:{comp['id']}", "nivel": "atencao",
                        "para": principal(conn)["nome"], "texto": texto, "dia": dia_fmt,
                        "compromisso_id": comp["id"], "sugestao": sug})
    return out


# ---------- salvar o relato extraído pela IA ----------
_URGENTE = re.compile("|".join(PALAVRAS_URGENTES))
_COMUM = re.compile("|".join(EXPRESSOES_COMUNS))
_NEGACAO = re.compile(r"\b(n[aã]o(?!\s+sei)|sem|nem|nenhum\w*)\b")   # "não sei se é febre" continua urgente
_CLAUSULA = re.compile(r"[,.;!?]|\be\b|\bmas\b|\bporém\b")
_COISA = re.compile(r"\b(o|a|os|as|um|uma)\s+(\w+)\s*$")               # "a colher caiu"
_GENTE = {"vó", "vo", "avó", "avo", "vô", "vovó", "vovô", "mãe", "mae", "pai", "paciente", "senhora", "senhor",
          "idosa", "idoso", "dona", "seu"}


def nivel_por_palavra(texto):
    """Regra fixa: sinal grave vira urgente, a não ser que venha negado na mesma frase ou seja algo que caiu (não alguém)."""
    t = _COMUM.sub(" ", (texto or "").lower())
    for m in _URGENTE.finditer(t):
        antes = _CLAUSULA.split(t[:m.start()])[-1]
        if _NEGACAO.search(antes):
            continue
        coisa = _COISA.search(antes)
        if m.group().startswith("ca") and coisa and coisa.group(2) not in _GENTE:
            continue
        return "urgente"
    return None


_LIGACAO = {"o", "a", "os", "as", "um", "uma", "da", "do", "de", "das", "dos", "remédio", "remedio", "comprimido"}


def benigno(texto):
    """Expressão comum ("caiu no sono", "exame de sangue") sem nenhum sinal grave: não é emergência, mesmo se a IA achar."""
    t = (texto or "").lower()
    return bool(_COMUM.search(t)) and nivel_por_palavra(t) is None


def _base(nome):
    """Nome-chave do remédio: "Metformina 850mg" -> "metformina"; "o da pressão" -> "pressão"."""
    palavras = [w for w in (nome or "").lower().split() if w not in _LIGACAO]
    return palavras[0] if palavras else ""


def dose_anterior(conn, nome, agora):
    """Regra fixa de dose dupla: o mesmo remédio já registrado antes da próxima dose prevista.
    A janela é 3/4 do menor intervalo entre as doses cadastradas (1x ao dia: 18h; sem cadastro: 4h)."""
    base = _base(nome)
    if not base:
        return None
    horas = next((r["horarios"].split(",") for r in conn.execute("SELECT nome, horarios FROM remedio")
                  if _base(r["nome"]) == base), [])
    mins = sorted(int(h.strip()[:2]) * 60 + int(h.strip()[3:5]) for h in horas if h.strip())
    if len(mins) > 1:
        janela = 0.75 * min([b - a for a, b in zip(mins, mins[1:])] + [mins[0] + 1440 - mins[-1]])
    else:
        janela = 18 * 60 if mins else 4 * 60
    desde = (agora - timedelta(minutes=janela)).strftime(FMT)
    for r in conn.execute("""SELECT r.ts, r.valor, c.nome AS quem FROM registro r JOIN cuidador c ON c.id=r.cuidador_id
                             WHERE r.tipo='remedio' AND r.ts>=? AND r.ts<=? ORDER BY r.ts DESC""",
                          (desde, agora.strftime(FMT))):
        if _base(r["valor"]) == base:
            return dict(r)
    return None


def salvar_relato(conn, relato: dict, cuidador_id: int, agora: datetime, origem="audio", texto_original=""):
    """relato = saída da IA (ver ia.Relato). Retorna a lista do que foi registrado."""
    ts = agora.strftime(FMT)
    feitos = []

    def ins(tipo, valor, detalhe="", hora=None):
        t = f"{agora.date().isoformat()} {hora}" if hora else ts
        conn.execute("INSERT INTO registro (ts, cuidador_id, tipo, valor, detalhe, origem) VALUES (?,?,?,?,?,?)",
                     (t, cuidador_id, tipo, str(valor), detalhe, origem))
        feitos.append((tipo, valor, detalhe))

    if relato.get("posicao"):
        ins("posicao", relato["posicao"], hora=relato.get("posicao_hora"))
    if relato.get("agua_ml"):
        ins("agua", int(relato["agua_ml"]))
    if relato.get("refeicao"):
        ins("refeicao", relato["refeicao"], relato.get("refeicao_qual") or "")
    for nome in relato.get("remedios_dados") or []:
        antes = dose_anterior(conn, nome, agora)
        ins("remedio", nome, f"repetida|{antes['ts'][-5:]}|{antes['quem']}" if antes else "")
    for o in relato.get("observacoes") or []:
        nivel = nivel_por_palavra(o["texto"]) or ("rotina" if benigno(o["texto"]) else o.get("nivel", "rotina"))
        ins("observacao", o["texto"], nivel)
    if texto_original and nivel_por_palavra(texto_original) and not any(f[2] == "urgente" for f in feitos):
        ins("observacao", texto_original, "urgente")
    conn.commit()
    return feitos


def ultimo_registro(conn, agora):
    r = conn.execute("""SELECT r.*, c.nome AS autor FROM registro r LEFT JOIN cuidador c ON c.id=r.cuidador_id
                        WHERE r.ts<=? ORDER BY r.ts DESC, r.id DESC LIMIT 1""", (agora.strftime(FMT),)).fetchone()
    return {"hora": r["ts"][-5:], "dia": r["ts"][:10], "autor": r["autor"], "tipo": r["tipo"], "valor": r["valor"]} if r else None


def _presenca_vale(conn, cuidador_id, entrada, agora):
    """Check-in vale até 1h depois do fim do turno em que a pessoa entrou (sem turno: 4h). Quem esquece o check-out não fica preso."""
    t = conn.execute("SELECT fim FROM turno WHERE cuidador_id=? AND dia=? AND inicio<=? AND fim>? LIMIT 1",
                     (cuidador_id, entrada.date().isoformat(), (entrada + timedelta(minutes=30)).strftime("%H:%M"),
                      entrada.strftime("%H:%M"))).fetchone()
    fim = datetime.combine(entrada.date(), datetime.strptime(t["fim"], "%H:%M").time()) if t else entrada + timedelta(hours=4)
    return agora <= fim + timedelta(hours=1)


def com_ela_agora(conn, agora):
    """Quem está cuidando agora: quem fez check-in (e ainda está no horário), senão quem está na escala."""
    for r in conn.execute("""SELECT c.*, p.entrada AS _entrada FROM presenca p JOIN cuidador c ON c.id=p.cuidador_id
                             WHERE p.saida IS NULL ORDER BY p.entrada DESC"""):
        c = dict(r)
        if _presenca_vale(conn, c["id"], _dt(c.pop("_entrada")), agora):
            return c
    return no_turno(conn, agora)


def resumo_estado(conn, agora):
    """Dicionário com tudo que a IA precisa para escrever a passagem de turno."""
    agora_com = com_ela_agora(conn, agora)
    return {
        "ultimo_registro": ultimo_registro(conn, agora),
        "com_ela_agora": agora_com["nome"] if agora_com else None,
        "pessoa": pessoa(conn),
        "agora": agora.strftime("%d/%m %H:%M"),
        "no_turno": no_turno(conn, agora),
        "posicao": {**estado_posicao(conn, agora), "quando": estado_posicao(conn, agora)["quando"].strftime("%H:%M")},
        "agua": estado_agua(conn, agora),
        "refeicoes": [{"hora": r["ts"][-5:], "valor": r["valor"], "qual": r["detalhe"]}
                      for r in registros_do_dia(conn, agora, "refeicao")],
        "remedios": estado_remedios(conn, agora),
        "observacoes": [{"hora": o["ts"][5:], "texto": o["valor"], "nivel": o["detalhe"]}
                        for o in observacoes_recentes(conn, agora)],
        "avisos": avisos(conn, agora),
    }


def historico(conn, agora, dias=7):
    """Agregado por dia para o relatório médico."""
    out = []
    for k in range(dias, -1, -1):
        d = (agora - timedelta(days=k)).date().isoformat()
        rows = [dict(r) for r in conn.execute("SELECT * FROM registro WHERE ts LIKE ?", (d + "%",))]
        out.append({
            "dia": d,
            "agua_ml": sum(int(r["valor"]) for r in rows if r["tipo"] == "agua"),
            "refeicoes": [r["valor"] for r in rows if r["tipo"] == "refeicao"],
            "remedios_dados": len([r for r in rows if r["tipo"] == "remedio"]),
            "mudancas_posicao": len([r for r in rows if r["tipo"] == "posicao"]),
            "observacoes": [r["valor"] for r in rows if r["tipo"] == "observacao"],
        })
    return {"pessoa": pessoa(conn), "dias": out}


# ---------- check-in / check-out ----------
def presenca_aberta(conn, cuidador_id):
    r = conn.execute("SELECT * FROM presenca WHERE cuidador_id=? AND saida IS NULL ORDER BY id DESC LIMIT 1",
                     (cuidador_id,)).fetchone()
    return dict(r) if r else None


def em_turno_agora(conn):
    return [dict(r) for r in conn.execute("""SELECT p.*, c.nome FROM presenca p JOIN cuidador c ON c.id=p.cuidador_id
                                             WHERE p.saida IS NULL ORDER BY p.entrada""")]


def checkin(conn, cuidador_id, agora):
    aberta = presenca_aberta(conn, cuidador_id)
    if aberta:
        return aberta, False
    conn.execute("INSERT INTO presenca (cuidador_id, entrada) VALUES (?, ?)", (cuidador_id, agora.strftime(FMT)))
    conn.commit()
    return presenca_aberta(conn, cuidador_id), True


def checkout(conn, cuidador_id, agora):
    conn.execute("UPDATE presenca SET saida=? WHERE cuidador_id=? AND saida IS NULL", (agora.strftime(FMT), cuidador_id))
    conn.commit()


def fim_do_turno(conn, cuidador_id, agora):
    r = conn.execute("SELECT fim FROM turno WHERE cuidador_id=? AND dia=? AND inicio<=? AND fim>? LIMIT 1",
                     (cuidador_id, agora.date().isoformat(), (agora + timedelta(minutes=30)).strftime("%H:%M"),
                      agora.strftime("%H:%M"))).fetchone()
    if r:
        return datetime.combine(agora.date(), datetime.strptime(r["fim"], "%H:%M").time())
    return agora + timedelta(hours=4)


def proximo_turno(conn, agora, exceto_id=None):
    """Quem assume depois: o próximo turno da escala que começa a partir de agora."""
    r = conn.execute("""SELECT t.*, c.nome FROM turno t JOIN cuidador c ON c.id=t.cuidador_id
                        WHERE (t.dia > ? OR (t.dia = ? AND t.inicio >= ?)) AND t.cuidador_id != ?
                        ORDER BY t.dia, t.inicio LIMIT 1""",
                     (agora.date().isoformat(), agora.date().isoformat(),
                      (agora - timedelta(minutes=30)).strftime("%H:%M"), exceto_id or -1)).fetchone()
    return dict(r) if r else None


def tarefas_ate(conn, agora, fim):
    """Tarefas do turno, calculadas por regra fixa: posições, remédios e água."""
    p = pessoa(conn)
    pos = estado_posicao(conn, agora)
    posicoes, t, lado = [], pos["quando"], pos["proxima"]
    while pos["status"] != "desligado" and t <= fim and len(posicoes) < 8:
        posicoes.append({"hora": t, "lado": lado, "atrasada": t < agora - timedelta(minutes=TOLERANCIA_ATRASO_MIN)})
        lado = proxima_posicao(lado)
        t += timedelta(minutes=p["intervalo_posicao_min"])
    rem = estado_remedios(conn, agora)
    remedios = [r for r in rem["itens"] if r["status"] in ("atrasado", "agora")
                or (r["status"] == "pendente" and r["hora"] <= fim.strftime("%H:%M"))]
    agua = estado_agua(conn, agora)
    falta = max(0, agua["meta"] - agua["total"])
    horas = (fim - agora).total_seconds() / 3600
    return {"posicoes": posicoes, "remedios": remedios, "modo_remedio": rem["modo"], "app": rem.get("app"),
            "agua_falta": falta, "agua_por_hora": int(round(falta / horas, -1)) if horas >= 1.5 else None, "fim": fim}


def pendencias_turno(conn, agora):
    """O que ficou em aberto, para perguntar antes do check-out."""
    out = []
    pos = estado_posicao(conn, agora)
    if pos["status"] in ("atrasada", "agora"):
        out.append({"tipo": "posicao", "lado": pos["proxima"], "texto": f"Mudança de posição das {pos['quando'].strftime('%H:%M')}"})
    for r in estado_remedios(conn, agora)["itens"]:
        if r["status"] in ("atrasado", "agora"):
            out.append({"tipo": "remedio", "nome": r["nome"], "hora": r["hora"], "texto": f"{r['nome']} das {r['hora']}"})
    return out
