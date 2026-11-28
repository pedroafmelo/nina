"""Textos que a Nina manda no Telegram (sem IA). Cada papel recebe no seu tom,
e a pessoa cuidada é chamada como a família chama ("a vó", "o Seu José")."""
from . import rotina

ICONE_NIVEL = {"rotina": "📝", "atencao": "🟡", "urgente": "🚨"}
# 🚨 fica só para emergência relatada; atraso tem o ícone do assunto
ICONE_AVISO = {"posicao": "⏰", "escala": "⏰", "remedio": "💊", "agua": "💧", "consulta": "📅", "urgente": "🚨"}


def icone_aviso(a: dict) -> str:
    return ICONE_AVISO.get(a.get("tipo"), "🚨" if a.get("nivel") == "urgente" else "🟡")
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


# ---------- jeito de chamar ----------
def ap(p):            # "a vó"
    return rotina.apelido(p)


def Ap(p):            # "A vó"
    a = ap(p); return a[:1].upper() + a[1:]


def de(p):            # "da vó" / "do Seu José"
    a = ap(p)
    if a.startswith("a "): return "da " + a[2:]
    if a.startswith("o "): return "do " + a[2:]
    return "de " + a


def ela(p):
    return "ela" if p.get("genero", "f") == "f" else "ele"


def dela(p):
    return "dela" if p.get("genero", "f") == "f" else "dele"


# ---------- boas-vindas ----------
def boas_vindas(c: dict, p: dict) -> str:
    if c["papel"] == "principal":
        return (f"Oi, {c['nome']}! Eu sou a Nina 💛\n\n"
                f"Vou cuidar da organização para você poder cuidar {de(p)} (e de você também).\n"
                "Você recebe os avisos importantes, a agenda e o resumo do dia.\n\n"
                "Use os botões aqui embaixo, ou me mande um áudio quando quiser registrar algo.")
    if c["papel"] == "profissional":
        return (f"Olá, {c['nome']}! Eu sou a Nina, organizo o cuidado de {p['nome']}.\n\n"
                "• No início do turno, toque em ✅ Cheguei.\n"
                "• Durante o turno, mande um áudio ou texto com o que fez (posição, água, alimentação, remédio, observações).\n"
                "• No fim, toque em 👋 Saindo. Eu repasso tudo para o próximo turno.")
    return (f"Oi, {c['nome']}! Eu sou a Nina 💛\n\n"
            f"Vou te ajudar a cuidar {de(p)} sem precisar lembrar de tudo de cabeça.\n"
            f"Quando chegar, toque em ✅ Cheguei para saber como {ela(p)} está e o que fazer.\n"
            "Depois é só me mandar um áudio contando o que você fez, do seu jeito. Eu anoto e aviso a família.")


# ---------- relato ----------
def relato_registrado(c: dict, feitos: list, conn, agora) -> str:
    linhas = []
    for tipo, valor, detalhe in feitos:
        if tipo == "posicao":
            linhas.append(f"🔄 Posição: {rotina.rotulo(valor)}")
        elif tipo == "agua":
            linhas.append(f"💧 Água: +{valor} ml")
        elif tipo == "refeicao":
            linhas.append(f"🍽️ {(detalhe or 'refeição').capitalize()}: {valor}")
        elif tipo == "remedio":
            linhas.append(f"💊 {str(valor).capitalize()}: dado")
        elif tipo == "observacao":
            linhas.append(f"{ICONE_NIVEL.get(detalhe, '📝')} {valor}")
    if not linhas:
        return ("Não encontrei nada para anotar 🤔\n"
                "Me conta o que você fez: posição, quanto de água bebeu, se comeu, se tomou remédio, como está…")
    pos = rotina.estado_posicao(conn, agora)
    agua = rotina.estado_agua(conn, agora)
    extra = []
    if pos["status"] != "desligado":
        extra.append(f"Próxima mudança de posição: {rotina.rotulo(pos['proxima'])} às {pos['quando'].strftime('%H:%M')}.")
    extra.append(f"Água hoje: {agua['total']} de {agua['meta']} ml.")
    obrigado = f"Obrigada, {c['nome']} 💛" if c["papel"] != "profissional" else f"Obrigada, {c['nome']}."
    return "Anotei ✅\n" + "\n".join(linhas) + "\n\n" + "\n".join(extra) + f"\n\n{obrigado}"


# ---------- painel ----------
def painel(conn, agora) -> str:
    p = rotina.pessoa(conn)
    pos = rotina.estado_posicao(conn, agora)
    agua = rotina.estado_agua(conn, agora)
    rem = rotina.estado_remedios(conn, agora)
    turno = rotina.no_turno(conn, agora)
    t = [f"{p['nome']} · {agora.strftime('%d/%m %H:%M')}", f"No turno: {turno['nome'] if turno else 'ninguém escalado'}", ""]
    if pos["status"] != "desligado":
        cor = {"ok": "🟢", "agora": "🟡", "atrasada": "🔴", "pendente": "🟡"}[pos["status"]]
        t.append(f"{cor} Posição: {rotina.rotulo(pos['ultima'])} desde {pos.get('ultima_hora', '—')}. "
                 f"Próxima: {rotina.rotulo(pos['proxima'])} às {pos['quando'].strftime('%H:%M')}"
                 + (f" (atrasada {pos['atraso_min']} min)" if pos["status"] == "atrasada" else ""))
    t.append(f"{'🟡' if agua['abaixo'] else '🟢'} Água: {agua['total']} de {agua['meta']} ml")
    refs = rotina.registros_do_dia(conn, agora, "refeicao")
    if refs:
        t.append("🍽️ " + " · ".join(f"{r['detalhe']}: {r['valor']}" for r in refs))
    if rem["modo"] == "app":
        t.append(f"💊 Remédios: conferir no app {rem['app']}")
    elif rem["itens"]:
        ic = {"dado": "✅", "pendente": "⏳", "agora": "🟡", "atrasado": "🔴"}
        t.append("💊 " + " · ".join(f"{ic[r['status']]} {r['hora']} {r['nome']}" for r in rem["itens"]))
    avs = rotina.avisos(conn, agora)
    if avs:
        t += ["", "Avisos:"] + [f"{icone_aviso(a)} {a['texto']}" for a in avs]
    return "\n".join(t)


# ---------- lembretes e avisos ----------
def lembrete_posicao(c: dict, pos: dict, p: dict, vez: int = 0) -> str:
    """vez 0: primeiro lembrete. Se continuar pendente, a Nina volta bem depois e fala de outro jeito."""
    lado = rotina.rotulo(pos["proxima"])
    if vez >= 1:
        prof = c["papel"] == "profissional"
        if vez == 1:
            return (f"Lembrete: a mudança de posição para {lado} segue sem registro desde {pos['quando'].strftime('%H:%M')}. "
                    "Registre quando concluir." if prof else
                    f"Passando só pra lembrar com carinho 💛 {Ap(p)} ainda precisa ser virad{'a' if p.get('genero', 'f') == 'f' else 'o'} "
                    f"({lado}). Se você já fez, me conta que eu anoto!")
        return (f"A mudança de posição está sem registro há {pos['atraso_min']} min. Se estiver com dificuldade, me avise "
                "que eu chamo a família." if prof else
                f"Tá corrido aí? 💛 Se precisar de ajuda para virar {ap(p)}, me avisa que eu chamo alguém da família.")
    if c["papel"] == "profissional":
        return (f"🔄 {pos['quando'].strftime('%H:%M')} · Mudança de posição: {rotina.rotulo(pos['proxima'])} "
                f"(última: {rotina.rotulo(pos['ultima'])} às {pos.get('ultima_hora', '—')}). Confirme quando fizer.")
    lado = {"esquerdo": "para o lado esquerdo", "direito": "para o lado direito", "costas": "de barriga para cima"}
    ultima = {"esquerdo": "virada para a esquerda", "direito": "virada para a direita", "costas": "de costas"}
    if p.get("genero") == "m":
        ultima = {k: v.replace("virada", "virado") for k, v in ultima.items()}
    return (f"Hora de virar {ap(p)} 🔄\nAgora é {lado.get(pos['proxima'], pos['proxima'])}. "
            f"Da última vez {ela(p)} ficou {ultima.get(pos['ultima'], '')}.\n"
            f"Coloca um travesseiro entre os joelhos {dela(p)}, com calma. Me avisa quando fizer 💛")


def aviso(a: dict, vez: int = 0, p: dict = None) -> str:
    """Primeira vez: o aviso direto. Nas próximas (bem depois), outro jeito de falar."""
    if vez == 0 or p is None:
        return f"{icone_aviso(a)} {a['texto']}"
    t = a.get("tipo")
    if t == "escala":
        quem = a.get("quem") or "quem está cuidando"
        return f"Ainda sem notícia da mudança de posição {de(p)} 😕 Quer que eu pergunte pra {quem} como estão as coisas?"
    if t == "remedio":
        return (f"💊 Ainda não vi o registro do {a['remedio']} das {a['hora']}. "
                f"Se já foi dado, é só alguém me dizer “dei o {a['remedio']}” que eu anoto.")
    if t == "agua":
        return f"💧 Que tal oferecer um copinho de água agora? Hoje {ap(p)} bebeu {a['total']} ml (a meta é {a['meta']} ml)."
    if t == "consulta":
        return f"📅 Só lembrando: a consulta de {a.get('dia', '')} ainda está sem acompanhante com carro."
    return f"{icone_aviso(a)} {a['texto']}"


def urgente_para_principal(quem: str, texto: str) -> str:
    return (f"🚨 {quem} relatou agora: “{texto}”.\n"
            "Se houver falta de ar, dor no peito, desmaio ou piora, ligue 192 (SAMU).")


# ---------- check-in / check-out ----------
def checkin(c: dict, tarefas: dict, entrada: str, novo: bool, p: dict) -> str:
    fim = tarefas["fim"].strftime("%H:%M")
    prof = c["papel"] == "profissional"
    if not novo:
        cab = f"Você já está em turno desde {entrada[-5:]} 🙂"
    elif prof:
        cab = f"Check-in registrado às {entrada[-5:]} ✅ Turno até {fim}."
    else:
        cab = f"Que bom que você chegou, {c['nome']} 💛 Até as {fim}, é isso que {ap(p)} precisa:"
    linhas = []
    if tarefas["posicoes"]:
        if prof:
            linhas.append("🔄 Posição: " + " · ".join(
                f"{x['hora'].strftime('%H:%M')}{' (atrasada)' if x['atrasada'] else ''} {rotina.rotulo(x['lado'])}"
                for x in tarefas["posicoes"]))
        else:
            linhas.append(f"🔄 Virar {ap(p)}: " + ", ".join(
                f"{'agora' if x['atrasada'] else x['hora'].strftime('%Hh%M').replace('h00', 'h')} ({rotina.rotulo(x['lado'])})"
                for x in tarefas["posicoes"]))
    if tarefas["modo_remedio"] == "app":
        linhas.append(f"💊 Remédios: confira no app {tarefas['app']} os horários do seu turno")
    for r in tarefas["remedios"]:
        if prof:
            linhas.append(f"💊 {r['hora']} {r['nome']} {r['dose']} ({r['instrucao']})"
                          + (" · ATRASADO, sem registro" if r["status"] == "atrasado" else ""))
        else:
            linhas.append(f"💊 {r['hora'].replace(':00', 'h')}: o remédio {r['nome']}"
                          + (f", {r['instrucao']}" if r["instrucao"] else "")
                          + (" (esse ainda não foi registrado!)" if r["status"] == "atrasado" else ""))
    if tarefas["agua_falta"] > 0:
        linhas.append(f"💧 Água: faltam {tarefas['agua_falta']} ml para a meta"
                      + ((f" (cerca de {tarefas['agua_por_hora']} ml por hora)" if tarefas["agua_por_hora"] else "")
                         if prof else " (um copinho por hora já ajuda)"))
    fim_txt = "Eu lembro cada tarefa no horário." if prof else "Eu te lembro de cada coisa na hora 😉"
    return cab + "\n\n" + "\n".join(linhas or ["Nenhuma tarefa com horário até o fim do turno."]) + "\n\n" + fim_txt


def checkout_pendencias(c: dict, pend: list) -> str:
    return (f"Antes de sair, {c['nome']}, ficaram estas coisas sem registro:\n"
            + "\n".join(f"• {x['texto']}" for x in pend)
            + "\n\nToque no que você já fez, ou mande um áudio com o resumo. Depois toque em Encerrar turno.")


def checkout_ok(c: dict, proximo) -> str:
    seg = f"\nJá mandei a passagem para {proximo['nome']}." if proximo else ""
    if c["papel"] == "profissional":
        return f"Turno encerrado. Obrigada, {c['nome']}! Bom descanso.{seg}"
    return f"Turno encerrado 💛 Obrigada por cuidar hoje, {c['nome']}. Descansa um pouco!{seg}"


def passagem_para_proximo(saiu: dict, texto: str) -> str:
    return f"{saiu['nome']} acabou de encerrar o turno. Aqui está a passagem para você 👇\n\n{texto}"


# ---------- consulta: quem acompanha ----------
def quando_txt(dt) -> str:
    return f"{DIAS[dt.weekday()]}, {dt.strftime('%d/%m')}, às {dt.strftime('%H:%M').replace(':00', 'h')}"


def na(dt) -> str:
    return "no" if dt.weekday() >= 5 else "na"   # no sábado / na terça


def pergunta_enviada(sug: str) -> str:
    return f"Pode deixar, já perguntei pro {sug} com carinho 💛 Assim que ele responder, eu te conto."


def pergunta_acompanhante(nome: str, principal: str, tipo: str, dt, p: dict) -> str:
    return (f"Oi, {nome}! 💛 Tudo bem?\n\n"
            f"{Ap(p)} tem consulta com o {tipo.lower()} {na(dt)} {quando_txt(dt)}, e precisa de alguém com carro para levar. "
            f"A {principal} pediu para eu te perguntar se você consegue ir com {ela(p)} 🚗\n\n"
            f"{ela(p).capitalize()} vai ficar feliz com a sua companhia. E se não der, tudo bem também, é só me dizer 🙂")


def aceitou_para_ele(nome: str, dt, p: dict) -> str:
    return (f"Que bom, {nome}! 🥰 Combinado: você leva {ap(p)} {na(dt)} {quando_txt(dt)}.\n"
            "Na véspera eu te lembro, e no dia te mando o relatório para mostrar ao médico.")


def aceitou_para_principal(nome: str, dt, p: dict) -> str:
    return f"Boa notícia 💛 O {nome} vai levar {ap(p)} na consulta de {quando_txt(dt)}. Uma preocupação a menos para você."


def recusou_para_ele(nome: str) -> str:
    return f"Tudo bem, {nome}, obrigada por responder 💛 Eu vejo com outra pessoa."


def recusou_para_principal(nome: str, dt) -> str:
    return f"O {nome} não consegue levar dessa vez ({quando_txt(dt)}). Quer que eu veja com outra pessoa que tem carro?"


def lembrete_vespera(nome: str, tipo: str, dt, local: str, p: dict) -> str:
    return (f"Oi, {nome}! Lembrete com carinho 💛 Amanhã ({quando_txt(dt)}) você leva {ap(p)} no {tipo.lower()}"
            + (f", em {local}" if local else "") + ".\nTe mando o relatório aqui antes de sair 📄🚗")


# ---------- cadastro do zero ----------
CAD_PERGUNTA = {
    "pessoa": ("Vamos cadastrar a sua família 💛 Pode ser por áudio, texto, ou foto de um laudo.\n\n"
               "Primeiro: quem a gente vai cuidar? Me conta o nome, a idade, como vocês chamam em casa (vó, mãe, Seu José…), "
               "as condições de saúde, se fica na cama a maior parte do tempo e se tem alguma alergia."),
    "equipe": ("Agora, quem cuida? Inclua você 🙂\n\n"
               "Para cada pessoa: o nome, se é da família ou profissional, os dias e horários, e se tem carro.\n"
               "Ex.: \"Eu sou a Ana, filha, cuido à noite e tenho carro. A Rosa é cuidadora, de segunda a sexta das 7 às 15. "
               "O Léo é neto e fica nas tardes de sábado.\""),
    "remedios": ("Agora os remédios 💊 Pode mandar uma foto da receita 📷, falar os nomes, doses e horários, "
                 "ou me dizer se vocês já usam um app de remédios (aí eu só lembro de conferir lá)."),
}


def resumo_pessoa(d: dict) -> str:
    return ("Entendi assim:\n"
            f"👤 {d['nome']}" + (f", {d['idade']} anos" if d.get("idade") else "") + "\n"
            f"🏠 Em casa: {d.get('apelido') or '—'}\n"
            f"🩺 {d.get('condicoes') or 'sem condições informadas'}\n"
            f"🛏️ {'Fica na cama a maior parte do tempo' if d.get('acamado') else 'Não fica acamado(a)'}\n"
            f"⚠️ Alergias: {d.get('alergias') or 'nenhuma informada'}\n\nEstá certo?")


def resumo_equipe(d: dict) -> str:
    if not d.get("cuidadores"):
        return "Não entendi quem cuida 🤔 Pode me contar de novo? Nome, se é família ou profissional, dias e horários."
    linhas = []
    for c in d["cuidadores"]:
        hor = f"{' '.join(c.get('dias') or []) or 'todo dia'} {c['inicio']}–{c['fim']}" if c.get("inicio") else "sem horário fixo"
        carro = {True: " · tem carro 🚗", False: " · sem carro"}.get(c.get("tem_carro"), "")
        linhas.append(f"• {c['nome']} ({c.get('descricao') or c['papel']}) · {hor}{carro}")
    return "Quem cuida:\n" + "\n".join(linhas) + "\n\nEstá certo?"


def resumo_remedios(d: dict) -> str:
    if d.get("usa_app"):
        return (f"Vocês usam o app {d.get('nome_app') or 'de remédios'}. Então é ele que manda nos horários, "
                "e eu só lembro de conferir 👍\n\nEstá certo?")
    if not d.get("remedios"):
        return "Não encontrei remédios 🤔 Se não toma nenhum, toque em Está certo. Se toma, me manda de novo (foto da receita ajuda)."
    linhas = [f"• {r['nome']} {r.get('dose') or ''} · {', '.join(r.get('horarios') or []) or 'horário?'}"
              + (f" · {r['instrucao']}" if r.get("instrucao") else "") for r in d["remedios"]]
    return ("Encontrei estes remédios. Confere com cuidado, porque é a partir daqui que eu vou lembrar:\n"
            + "\n".join(linhas) + "\n\nEstá certo?")


def resumo_rotina(d: dict) -> str:
    m = d.get("intervalo_posicao_min")
    pos = (f"🔄 Mudar de posição a cada {m // 60}h" + (f"{m % 60:02d}" if m % 60 else "")) if m else "🔄 Sem rodízio de posição"
    return (f"Para terminar, a rotina:\n{pos}\n💧 Meta de água: {d.get('meta_agua_ml') or 1500} ml por dia\n\n"
            "Pode ser assim? Se quiser ajustar, me fala (ex.: \"a cada 3 horas e 2 litros de água\").")


def cadastro_pronto(p_nome: str, convites: list, bot_user: str) -> str:
    t = f"Prontinho! A família de {p_nome} está na Nina 💛\n\n"
    if convites:
        t += "Agora mande um convite para cada pessoa (é só encaminhar o link):\n\n"
        t += "\n".join(f"💌 {nome}: https://t.me/{bot_user}?start={cod}" for nome, cod in convites)
        t += "\n\nQuando cada um abrir o link, já entra no papel certo."
    return t + "\n\nVocê já pode usar os botões aqui embaixo."


AJUDA = ("Como falar comigo:\n"
         "✅ Cheguei: começo do turno. Você recebe a passagem e as tarefas.\n"
         "👋 Saindo: fim do turno. Eu confiro pendências e passo tudo para o próximo.\n"
         "🎙️ Mande um áudio contando o que fez. Eu entendo e anoto.\n"
         "📋 Passagem de turno: como está e o que fazer agora.\n"
         "📊 Como está: o painel do dia.\n"
         "📅 Agenda: consultas e quem acompanha.\n"
         "📄 Relatório pro médico: PDF dos últimos 7 dias.\n"
         "🔄 Trocar: testar com o exemplo ou cadastrar a sua família.")


# ---------- conversa livre: respostas fixas (proteções) ----------
def dose_repetida_para_quem_deu(remedio: str, hora: str, quem: str, avisou: bool) -> str:
    return (f"⚠️ Atenção: {remedio.capitalize()} já tinha sido registrada hoje às {hora} ({quem}). "
            "Anotei de novo, mas pode ser dose dupla. Não dê mais nenhuma dose por conta própria e "
            "ligue para o médico ou para a farmácia para saber o que fazer." + (" Já avisei a família." if avisou else ""))


def dose_repetida_para_principal(quem_deu: str, remedio: str, agora: str, hora: str, quem_antes: str) -> str:
    return (f"⚠️ Possível dose dupla: {quem_deu} registrou {remedio.capitalize()} às {agora}, "
            f"e já tinha registro às {hora} ({quem_antes}). Vale confirmar com quem está cuidando agora.")


EMERGENCIA = ("🚨 Se for urgente, ligue agora para o 192 (SAMU).\n"
              "Fique com a pessoa, não dê comida nem remédio por conta própria. Já avisei a família.")
SOBRE_DOSE = ("Sobre remédio e dose, quem decide é o médico 💛 "
              "Se quiser, me fala a dúvida que eu anoto para levar na próxima consulta.")


def fora_do_tema(p: dict) -> str:
    return (f"Eu sou a Nina, e só consigo ajudar com o cuidado {de(p)} 💛\n"
            f"Posso te contar como {ela(p)} está, anotar o que você fez, ver a agenda ou avisar alguém da família.")


def pergunta_para_quem_cuida(alvo: str, quem_pergunta: str, p: dict) -> str:
    return (f"Oi, {alvo}! 💛 {quem_pergunta} quer saber como {ap(p)} está agora.\n"
            "Me manda um áudio rapidinho contando? Eu já repasso.")


def pergunta_feita(alvo: str) -> str:
    return f"Perguntei para {alvo} 💛 Assim que responder, eu te conto aqui."


def resposta_da_pergunta(quem: str, fala: str, p: dict) -> str:
    return f"💬 {quem} respondeu sobre {ap(p)}:\n“{fala}”"
