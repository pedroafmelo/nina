"""O cérebro da Nina, igual no Telegram e no navegador.
Recebe o que alguém disse ou tocou e devolve "envios": mensagens para cada cuidador (com botões, se houver).
O Telegram (bot.py) e o navegador (app.py) só mostram esses envios."""
import logging
import re
from datetime import datetime, timedelta

from . import calendario, ia, mensagens, rotina
from .relatorio_pdf import gerar_pdf

log = logging.getLogger("nina.conversa")
FMT = "%Y-%m-%d %H:%M"
ERRO = "Tive um probleminha para entender agora 😕 Pode tentar de novo em um minuto?"
BOTOES = {"cheguei": "✅ Cheguei", "saindo": "👋 Saindo", "como": "💛 Como está",
          "agenda": "📅 Agenda", "relatorio": "📄 Relatório"}


def envio(para, texto, botoes=None, eu=False, doc=None, voz=False):
    """para: id do cuidador. eu=True: resposta para quem falou (só no aparelho de origem).
    voz=True: a tela também manda essa resposta em áudio (quando a pessoa falou por áudio)."""
    return {"para": para, "texto": texto, "botoes": botoes or [], "eu": eu, "doc": doc, "voz": voz}


def bt(texto, acao):
    return {"t": texto, "cb": acao}


def link(texto, url):
    return {"t": texto, "url": url}


def _estado(conn, agora):
    e = rotina.resumo_estado(conn, agora)
    e["remedios"]["app"] = rotina.pessoa(conn)["app_remedio"]
    return e


# ---------- proteções na resposta livre da IA ----------
_DOSE = re.compile(r"\b(aument|diminu|suspend|troqu|troc|dobr|tir[ae]|pare de|parar de)\w*\b.{0,60}\b(dose|mg|rem[eé]dio|comprimido)",
                   re.IGNORECASE | re.DOTALL)


def proteger(resposta: str) -> str:
    r = (resposta or "").strip()
    if _DOSE.search(r):
        return mensagens.SOBRE_DOSE
    return r[:700]


# ---------- o que a pessoa disse (texto ou áudio) ----------
def entrada(conn, eu, texto=None, audio=None, mime="audio/ogg"):
    """Quem fala por áudio recebe a resposta principal também em áudio."""
    out = _entrada(conn, eu, texto, audio, mime)
    if audio:
        minhas = [e for e in out if e["eu"]]
        if minhas:
            minhas[-1]["voz"] = True
    return out


def _entrada(conn, eu, texto=None, audio=None, mime="audio/ogg"):
    p = rotina.pessoa(conn)
    agora = rotina.agora(conn)
    try:
        r = ia.conversar(_estado(conn, agora), eu, texto=texto, audio=audio, mime=mime)
    except ia.ForaDoRoteiro as e:
        return [envio(eu["id"], str(e), eu=True)]
    except Exception as e:
        log.exception("conversa: %s", e)
        return [envio(eu["id"], ERRO, eu=True)]

    fala = (r.get("resumo_fala") or texto or "").strip()
    reg = r.get("registro") or {}
    urgente = r["tipo"] == "emergencia" or rotina.nivel_por_palavra(texto or "") or rotina.nivel_por_palavra(fala)
    if urgente and rotina.benigno(texto or fala):   # "caiu no sono": a IA às vezes alarma; a regra fixa desfaz
        urgente = False
        r["tipo"], r["resposta"] = "registro", ""   # descarta o texto de emergência que a IA escreveu
        reg["observacoes"] = [{**o, "nivel": "rotina"} for o in reg.get("observacoes") or []] or [{"texto": fala, "nivel": "rotina"}]
    if urgente and not any(o.get("nivel") == "urgente" for o in reg.get("observacoes") or []):
        reg["observacoes"] = (reg.get("observacoes") or []) + [{"texto": fala or "Relato de urgência", "nivel": "urgente"}]
    tem_registro = any([reg.get("posicao"), reg.get("agua_ml"), reg.get("refeicao"), reg.get("remedios_dados"),
                        reg.get("observacoes")])

    out = []
    if tem_registro:
        feitos = rotina.salvar_relato(conn, reg, eu["id"], agora, origem="audio" if audio else "texto",
                                      texto_original=texto or "")
        if urgente:
            out.append(envio(eu["id"], mensagens.EMERGENCIA, eu=True))
        out.append(envio(eu["id"], mensagens.relato_registrado(eu, feitos, conn, agora), eu=True))
        if r["tipo"] == "registro" and (r.get("resposta") or "").strip():   # pergunta sobre o que faltou
            out.append(envio(eu["id"], proteger(r["resposta"]), eu=True))
        out += _avisos_dose(conn, eu, feitos, agora)
        princ = rotina.principal(conn)
        for tipo, valor, nivel in feitos:
            if tipo == "observacao" and nivel == "urgente" and princ["id"] != eu["id"]:
                out.append(envio(princ["id"], mensagens.urgente_para_principal(eu["nome"], valor)))
        return out + _responder_perguntas(conn, eu, fala, p)
    if r["tipo"] == "registro":
        return [envio(eu["id"], proteger(r.get("resposta") or "") or mensagens.relato_registrado(eu, [], conn, agora), eu=True)]
    if r["tipo"] == "fora_do_tema" or not r.get("resposta"):
        return [envio(eu["id"], mensagens.fora_do_tema(p), eu=True)]
    out = [envio(eu["id"], proteger(r["resposta"]), eu=True)]
    if r["tipo"] == "pergunta":   # se alguém está com ela agora, oferece perguntar
        out[0]["botoes"] = _botao_perguntar(conn, eu, agora)
    return out


def _avisos_dose(conn, eu, feitos, agora):
    """Regra fixa de dose dupla (rotina.dose_anterior): avisa quem deu e a coordenadora."""
    out = []
    princ = rotina.principal(conn)
    for tipo, valor, detalhe in feitos:
        if tipo != "remedio" or not str(detalhe).startswith("repetida|"):
            continue
        _, hora, quem = detalhe.split("|", 2)
        avisa = princ["id"] != eu["id"]
        out.append(envio(eu["id"], mensagens.dose_repetida_para_quem_deu(valor, hora, quem, avisa), eu=True))
        if avisa:
            out.append(envio(princ["id"], mensagens.dose_repetida_para_principal(eu["nome"], valor, agora.strftime("%H:%M"),
                                                                                  hora, quem)))
    return out


def _responder_perguntas(conn, eu, fala, p):
    """Se alguém tinha perguntado a esta pessoa como está, repassa a resposta."""
    out = []
    for q in conn.execute("SELECT * FROM pergunta WHERE para_id=? AND respondida=0", (eu["id"],)).fetchall():
        out.append(envio(q["de_id"], mensagens.resposta_da_pergunta(eu["nome"], fala, p)))
        conn.execute("UPDATE pergunta SET respondida=1 WHERE id=?", (q["id"],))
    conn.commit()
    return out


def _botao_perguntar(conn, eu, agora):
    quem = rotina.com_ela_agora(conn, agora)
    if quem and quem["id"] != eu["id"]:
        p = rotina.pessoa(conn)
        return [[bt(f"💬 Perguntar pra {quem['nome']} (com {ap(p)} agora)", f"ask:{quem['id']}")]]
    return []


# ---------- botões ----------
def acao(conn, eu, a: str):
    p = rotina.pessoa(conn)
    agora = rotina.agora(conn)
    partes = a.split(":")
    try:
        if a == "cheguei":
            return _cheguei(conn, eu, p, agora)
        if a == "saindo":
            pend = rotina.pendencias_turno(conn, agora)
            if not rotina.presenca_aberta(conn, eu["id"]):
                rotina.checkin(conn, eu["id"], agora)
            if not pend:
                return _finalizar(conn, eu, agora)
            botoes = [[bt(f"Dei o {x['nome']} das {x['hora']} ✅", f"rem:{x['nome']}:{x['hora']}")] if x["tipo"] == "remedio"
                      else [bt(f"Virei agora ({rotina.rotulo(x['lado'])}) ✅", f"pos:{x['lado']}")] for x in pend]
            botoes.append([bt("Encerrar turno 👋", "fim")])
            return [envio(eu["id"], mensagens.checkout_pendencias(eu, pend), botoes, eu=True)]
        if a == "fim":
            return _finalizar(conn, eu, agora)
        if partes[0] == "rem":
            feitos = rotina.salvar_relato(conn, {"remedios_dados": [partes[1]]}, eu["id"], agora, origem="texto")
            return ([envio(eu["id"], f"Anotado: {partes[1]} das {':'.join(partes[2:])} dado ✅", eu=True)]
                    + _avisos_dose(conn, eu, feitos, agora))
        if partes[0] == "pos":
            rotina.salvar_relato(conn, {"posicao": partes[1]}, eu["id"], agora, origem="texto")
            return [envio(eu["id"], f"Anotado: posição {rotina.rotulo(partes[1])} ✅", eu=True)]
        if a == "como":
            txt = ia.passagem(_estado(conn, agora), eu["papel"], eu["nome"])
            return [envio(eu["id"], txt, _botao_perguntar(conn, eu, agora), eu=True)]
        if partes[0] == "ask":
            alvo = rotina.cuidador(conn, int(partes[1]))
            conn.execute("INSERT INTO pergunta (de_id, para_id, ts) VALUES (?,?,?)", (eu["id"], alvo["id"], agora.strftime(FMT)))
            conn.commit()
            return [envio(eu["id"], mensagens.pergunta_feita(alvo["nome"]), eu=True),
                    envio(alvo["id"], mensagens.pergunta_para_quem_cuida(alvo["nome"], eu["nome"], p))]
        if a == "agenda":
            return _agenda(conn, eu, agora)
        if a == "relatorio":
            txt = ia.relatorio_medico(rotina.historico(conn, agora))
            pdf = gerar_pdf(f"Relatório - {p['nome']}", txt)
            return [envio(eu["id"], "Pronto! Leve na consulta 💛 (não substitui avaliação médica)", eu=True,
                          doc=(pdf, "relatorio_nina.pdf"))]
        if partes[0] in ("perg", "sim", "nao"):
            return _consulta(conn, eu, p, agora, partes[0], int(partes[1]), int(partes[2]))
    except Exception as e:
        log.exception("acao %s: %s", a, e)
        return [envio(eu["id"], ERRO, eu=True)]
    return []


def _cheguei(conn, eu, p, agora):
    pres, novo = rotina.checkin(conn, eu["id"], agora)
    tarefas = rotina.tarefas_ate(conn, agora, rotina.fim_do_turno(conn, eu["id"], agora))
    out = [envio(eu["id"], mensagens.checkin(eu, tarefas, pres["entrada"], novo, p), eu=True)]
    if novo:
        try:
            out.append(envio(eu["id"], "📋 " + ia.passagem(_estado(conn, agora), eu["papel"], eu["nome"]), eu=True))
        except Exception as e:
            log.exception("passagem: %s", e)
        princ = rotina.principal(conn)
        if princ["id"] != eu["id"]:
            out.append(envio(princ["id"], f"✅ {eu['nome']} chegou às {agora.strftime('%H:%M')} e está com {ap(p)} agora."))
    return out


def ap(p):
    return mensagens.ap(p)


def _finalizar(conn, eu, agora):
    rotina.checkout(conn, eu["id"], agora)
    prox = rotina.proximo_turno(conn, agora, exceto_id=eu["id"])
    prox_c = rotina.cuidador(conn, prox["cuidador_id"]) if prox else None
    out = []
    if prox_c:
        try:
            txt = ia.passagem(_estado(conn, agora), prox_c["papel"], prox_c["nome"])
            out.append(envio(prox_c["id"], mensagens.passagem_para_proximo(eu, txt)))
        except Exception as e:
            log.exception("passagem para o próximo: %s", e)
            prox_c = None
    out.insert(0, envio(eu["id"], mensagens.checkout_ok(eu, prox_c), eu=True))
    princ = rotina.principal(conn)
    if princ["id"] != eu["id"]:
        pend = rotina.pendencias_turno(conn, agora)
        extra = f" Ficou pendente: {', '.join(x['texto'] for x in pend)}." if pend else " Tudo registrado ✅"
        out.append(envio(princ["id"], f"👋 {eu['nome']} encerrou o turno às {agora.strftime('%H:%M')}.{extra}"))
    return out


def _botao_consulta(conn, a):
    if not a.get("sugestao"):
        return []
    sug = next(c for c in rotina.cuidadores(conn) if c["nome"] == a["sugestao"])
    return [[bt(f"Sim, pergunta pro {sug['nome']}", f"perg:{a['compromisso_id']}:{sug['id']}")]]


def _agenda(conn, eu, agora):
    out = []
    evs = [e for e in calendario.eventos(conn, agora) if e["tipo"] == "consulta"]
    if not evs:
        out.append(envio(eu["id"], "Nenhuma consulta nos próximos 7 dias 🙂", eu=True))
    for ev in evs:
        out.append(envio(eu["id"], f"📅 {ev['inicio'].strftime('%d/%m às %H:%M')}\n{ev['titulo']}\n{ev['local']}",
                         [[link("📅 Adicionar ao Google Agenda", calendario.link_google(ev))]], eu=True))
    for a in rotina.alertas_agenda(conn, agora):
        out.append(envio(eu["id"], "🟡 " + a["texto"], _botao_consulta(conn, a) if eu["papel"] == "principal" else [], eu=True))
    return out


def _consulta(conn, eu, p, agora, acao_, comp_id, cuid_id):
    c = rotina.cuidador(conn, cuid_id)
    princ = rotina.principal(conn)
    comp = conn.execute("SELECT * FROM compromisso WHERE id=?", (comp_id,)).fetchone()
    dt = datetime.strptime(f"{comp['dia']} {comp['hora']}", FMT)
    if acao_ == "perg":
        return [envio(eu["id"], mensagens.pergunta_enviada(c["nome"]), eu=True),
                envio(cuid_id, mensagens.pergunta_acompanhante(c["nome"], princ["nome"], comp["tipo"], dt, p),
                      [[bt("Posso levar 🚗", f"sim:{comp_id}:{cuid_id}"), bt("Dessa vez não dá", f"nao:{comp_id}:{cuid_id}")]])]
    if acao_ == "sim":
        calendario.definir_acompanhante(conn, comp_id, cuid_id)
        ev = next(e for e in calendario.eventos(conn, agora, dias=30) if e["id"] == f"comp-{comp_id}")
        lk = [[link("📅 Adicionar ao Google Agenda", calendario.link_google(ev))]]
        return [envio(eu["id"], mensagens.aceitou_para_ele(c["nome"], dt, p), lk, eu=True),
                envio(princ["id"], mensagens.aceitou_para_principal(c["nome"], dt, p), lk)]
    return [envio(eu["id"], mensagens.recusou_para_ele(c["nome"]), eu=True),
            envio(princ["id"], mensagens.recusou_para_principal(c["nome"], dt))]


# ---------- verificação periódica: lembretes e avisos ----------
# Por assunto: (minutos até poder lembrar de novo, máximo de vezes). Cada vez volta com outro texto.
POLITICA = {"posicao": (45, 3), "escala": (120, 2), "remedio": (90, 2), "agua": (180, 2), "consulta": (24 * 60, 2)}


def _pode_lembrar(conn, chave, agora, tipo):
    """Devolve (pode, vez). Primeira vez: na hora. Depois, só passado o intervalo e até o limite de vezes."""
    espera, maximo = POLITICA.get(tipo, (120, 1))
    r = conn.execute("SELECT ultimo, vezes FROM lembrete WHERE chave=?", (chave,)).fetchone()
    if r and (r["vezes"] >= maximo or agora < datetime.strptime(r["ultimo"], FMT) + timedelta(minutes=espera)):
        return False, 0
    vez = r["vezes"] if r else 0
    conn.execute("INSERT OR REPLACE INTO lembrete VALUES (?,?,?)", (chave, agora.strftime(FMT), vez + 1))
    conn.commit()
    return True, vez


def _ja_enviado(conn, chave):
    if conn.execute("SELECT 1 FROM aviso_enviado WHERE chave=?", (chave,)).fetchone():
        return True
    conn.execute("INSERT INTO aviso_enviado VALUES (?, datetime('now'))", (chave,)); conn.commit()
    return False


def verificar(conn, canal="telegram", tem_aparelho=None):
    """Lembretes e avisos que a Nina manda sozinha, sem repetir: cada assunto volta só bem depois, com outro texto.
    tem_aparelho(cuidador_id): se ninguém entrou como essa pessoa, o aviso espera (não conta como enviado)."""
    alcanca = (lambda cid: True) if tem_aparelho is None else tem_aparelho
    out = []
    p = rotina.pessoa(conn)
    agora = rotina.agora(conn)
    pos = rotina.estado_posicao(conn, agora)
    quem = rotina.com_ela_agora(conn, agora)
    quando = pos["quando"].strftime(FMT)
    por_nome = {c["nome"]: c["id"] for c in rotina.cuidadores(conn)}
    # mudança de posição: um lembrete só, para quem está com ela (o aviso de "atrasada" é o mesmo assunto)
    if quem and pos["status"] in ("agora", "atrasada") and alcanca(quem["id"]):
        pode, vez = _pode_lembrar(conn, f"{canal}|posicao:{quando}|{quem['id']}", agora, "posicao")
        if pode:
            out.append(envio(quem["id"], mensagens.lembrete_posicao(quem, pos, p, vez)))
    if agora.hour >= 18:
        amanha = (agora + timedelta(days=1)).date().isoformat()
        for comp in conn.execute("SELECT * FROM compromisso WHERE dia=? AND responsavel_id IS NOT NULL", (amanha,)).fetchall():
            if alcanca(comp["responsavel_id"]) and not _ja_enviado(conn, f"{canal}|vespera|{comp['id']}|{comp['responsavel_id']}"):
                r = rotina.cuidador(conn, comp["responsavel_id"])
                dt = datetime.strptime(f"{comp['dia']} {comp['hora']}", FMT)
                out.append(envio(r["id"], mensagens.lembrete_vespera(r["nome"], comp["tipo"], dt, comp["local"], p)))
    for a in rotina.avisos(conn, agora):
        if a["tipo"] == "urgente":                       # já foi avisado na hora, quando a pessoa contou
            continue
        if a["tipo"] == "posicao" and quem:              # já coberto pelo lembrete acima
            continue
        para = por_nome.get(a["para"])
        if para is None or not alcanca(para):
            continue
        pode, vez = _pode_lembrar(conn, f"{canal}|{a['id']}|{para}", agora, a["tipo"])
        if not pode:
            continue
        botoes = []
        if a["tipo"] == "consulta":
            botoes = _botao_consulta(conn, a)
        elif a["tipo"] == "escala" and vez >= 1 and a.get("quem_id"):
            botoes = [[bt(f"💬 Perguntar pra {a['quem']}", f"ask:{a['quem_id']}")]]
        out.append(envio(para, mensagens.aviso(a, vez, p), botoes))
    return out
