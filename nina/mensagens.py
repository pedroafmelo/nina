"""Textos que a Nina manda no Telegram (sem IA): cada papel recebe no seu tom."""
from . import rotina

ICONE_NIVEL = {"rotina": "📝", "atencao": "🟡", "urgente": "🚨"}


def boas_vindas(c: dict) -> str:
    if c["papel"] == "principal":
        return (f"Oi, {c['nome']}! Eu sou a Nina 💛\n\n"
                "Vou cuidar da organização para você poder cuidar da sua mãe (e de você também).\n"
                "Você recebe os avisos importantes, a agenda e o resumo do dia.\n\n"
                "Use os botões aqui embaixo, ou me mande um áudio quando quiser registrar algo.")
    if c["papel"] == "profissional":
        return (f"Olá, {c['nome']}! Eu sou a Nina, organizo o cuidado da Dona Maria.\n\n"
                "• No início do turno, toque em 📋 Passagem de turno.\n"
                "• Durante o turno, mande um áudio ou texto com o que fez (posição, água, alimentação, remédio, observações).\n"
                "• Eu lembro das tarefas no horário e repasso tudo para o próximo turno.")
    return (f"Oi, {c['nome']}! Eu sou a Nina 💛\n\n"
            "Vou te ajudar a cuidar da vó sem precisar lembrar de tudo de cabeça.\n"
            "Quando chegar, toque em 📋 Passagem de turno para saber como ela está.\n"
            "Depois é só me mandar um áudio contando o que você fez, do seu jeito. Eu anoto e aviso a família.")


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
                "Me conta o que você fez: em que posição ela ficou, quanto de água bebeu, se comeu, se tomou remédio…")
    pos = rotina.estado_posicao(conn, agora)
    agua = rotina.estado_agua(conn, agora)
    prox = f"Próxima mudança de posição: {rotina.rotulo(pos['proxima'])} às {pos['quando'].strftime('%H:%M')}."
    agua_txt = f"Água hoje: {agua['total']} de {agua['meta']} ml."
    obrigado = f"Obrigada, {c['nome']} 💛" if c["papel"] != "profissional" else f"Obrigada, {c['nome']}."
    return "Anotei ✅\n" + "\n".join(linhas) + f"\n\n{prox}\n{agua_txt}\n\n{obrigado}"


def painel(conn, agora) -> str:
    p = rotina.pessoa(conn)
    pos = rotina.estado_posicao(conn, agora)
    agua = rotina.estado_agua(conn, agora)
    rem = rotina.estado_remedios(conn, agora)
    turno = rotina.no_turno(conn, agora)
    cor = {"ok": "🟢", "agora": "🟡", "atrasada": "🔴", "pendente": "🟡"}[pos["status"]]
    t = [f"{p['nome']} · {agora.strftime('%d/%m %H:%M')}",
         f"No turno: {turno['nome'] if turno else 'ninguém'}", "",
         f"{cor} Posição: {rotina.rotulo(pos['ultima'])} desde {pos.get('ultima_hora', '—')}. "
         f"Próxima: {rotina.rotulo(pos['proxima'])} às {pos['quando'].strftime('%H:%M')}"
         + (f" (atrasada {pos['atraso_min']} min)" if pos["status"] == "atrasada" else ""),
         f"{'🟡' if agua['abaixo'] else '🟢'} Água: {agua['total']} de {agua['meta']} ml"]
    refs = rotina.registros_do_dia(conn, agora, "refeicao")
    if refs:
        t.append("🍽️ " + " · ".join(f"{r['detalhe']}: {r['valor']}" for r in refs))
    if rem["modo"] == "app":
        t.append(f"💊 Remédios: conferir no app {rem['app']}")
    else:
        ic = {"dado": "✅", "pendente": "⏳", "agora": "🟡", "atrasado": "🔴"}
        t.append("💊 " + " · ".join(f"{ic[r['status']]} {r['hora']} {r['nome']}" for r in rem["itens"]))
    avs = rotina.avisos(conn, agora)
    if avs:
        t += ["", "Avisos:"] + [f"{'🚨' if a['nivel'] == 'urgente' else '🟡'} {a['texto']}" for a in avs]
    return "\n".join(t)


def lembrete_posicao(c: dict, pos: dict) -> str:
    if c["papel"] == "profissional":
        return (f"🔄 {pos['quando'].strftime('%H:%M')} · Mudança de posição: {rotina.rotulo(pos['proxima'])} "
                f"(última: {rotina.rotulo(pos['ultima'])} às {pos.get('ultima_hora', '—')}). Confirme quando fizer.")
    lado = {"esquerdo": "para o lado esquerdo", "direito": "para o lado direito", "costas": "de barriga para cima"}
    ultima = {"esquerdo": "para a esquerda", "direito": "para a direita", "costas": "de costas"}
    return (f"Hora de virar a vó 🔄\nAgora é {lado.get(pos['proxima'], pos['proxima'])}. "
            f"Da última vez ela ficou {ultima.get(pos['ultima'], '')}.\n"
            "Coloca um travesseiro entre os joelhos dela, com calma. Me avisa quando fizer 💛")


def aviso(a: dict) -> str:
    return f"{'🚨' if a['nivel'] == 'urgente' else '🟡'} {a['texto']}"


def urgente_para_principal(quem: str, texto: str) -> str:
    return (f"🚨 {quem} relatou agora: “{texto}”.\n"
            "Se houver falta de ar, dor no peito, desmaio ou piora, ligue 192 (SAMU).")


def checkin(c: dict, tarefas: dict, entrada: str, novo: bool) -> str:
    fim = tarefas["fim"].strftime("%H:%M")
    prof = c["papel"] == "profissional"
    if not novo:
        cab = f"Você já está em turno desde {entrada[-5:]} 🙂"
    elif prof:
        cab = f"Check-in registrado às {entrada[-5:]} ✅ Turno até {fim}."
    else:
        cab = f"Que bom que você chegou, {c['nome']} 💛 Hoje, até as {fim}, é isso que a vó precisa:"
    linhas = []
    if tarefas["posicoes"]:
        if prof:
            linhas.append("🔄 Posição: " + " · ".join(
                f"{p['hora'].strftime('%H:%M')}{' (atrasada)' if p['atrasada'] else ''} {rotina.rotulo(p['lado'])}"
                for p in tarefas["posicoes"]))
        else:
            linhas.append("🔄 Virar a vó: " + ", ".join(
                f"{'agora' if p['atrasada'] else p['hora'].strftime('%Hh%M').replace('h00', 'h')} ({rotina.rotulo(p['lado'])})"
                for p in tarefas["posicoes"]))
    if tarefas["modo_remedio"] == "app":
        linhas.append(f"💊 Remédios: confira no app {tarefas['app']} os horários do seu turno")
    for r in tarefas["remedios"]:
        if prof:
            linhas.append(f"💊 {r['hora']} {r['nome']} {r['dose']} ({r['instrucao']})"
                          + (" · ATRASADO, sem registro" if r["status"] == "atrasado" else ""))
        else:
            linhas.append(f"💊 {r['hora'].replace(':00', 'h')}: o remédio {r['nome']}, {r['instrucao']}"
                          + (" (esse ainda não foi registrado!)" if r["status"] == "atrasado" else ""))
    if tarefas["agua_falta"] > 0:
        linhas.append(f"💧 Água: faltam {tarefas['agua_falta']} ml para a meta"
                      + ((f" (cerca de {tarefas['agua_por_hora']} ml por hora)" if tarefas["agua_por_hora"] else "")
                         if prof else " (um copinho por hora já ajuda)"))
    fim_txt = "Eu lembro cada tarefa no horário." if prof else "Eu te lembro de cada coisa na hora 😉"
    return cab + "\n\n" + "\n".join(linhas) + "\n\n" + fim_txt


def checkout_pendencias(c: dict, pend: list) -> str:
    return (f"Antes de sair, {c['nome']}, ficaram estas coisas sem registro:\n"
            + "\n".join(f"• {p['texto']}" for p in pend)
            + "\n\nToque no que você já fez, ou mande um áudio com o resumo. Depois toque em Encerrar turno.")


def checkout_ok(c: dict, proximo) -> str:
    seg = f"\nJá mandei a passagem para {proximo['nome']}." if proximo else ""
    if c["papel"] == "profissional":
        return f"Turno encerrado. Obrigada, {c['nome']}! Bom descanso.{seg}"
    return f"Turno encerrado 💛 Obrigada por cuidar dela hoje, {c['nome']}. Descansa um pouco!{seg}"


def passagem_para_proximo(saiu: dict, texto: str) -> str:
    return f"{saiu['nome']} acabou de encerrar o turno. Aqui está a passagem para você 👇\n\n{texto}"


DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def quando_txt(dt) -> str:
    return f"{DIAS[dt.weekday()]}, {dt.strftime('%d/%m')}, às {dt.strftime('%H:%M').replace(':00', 'h')}"


def na(dt) -> str:
    return "no" if dt.weekday() >= 5 else "na"   # no sábado / na terça


def pergunta_enviada(sug: str) -> str:
    return f"Pode deixar, já perguntei pro {sug} com carinho 💛 Assim que ele responder, eu te conto."


def pergunta_acompanhante(nome: str, principal: str, tipo: str, dt) -> str:
    return (f"Oi, {nome}! 💛 Tudo bem?\n\n"
            f"A vó tem consulta com o {tipo.lower()} {na(dt)} {quando_txt(dt)}, e precisa de alguém com carro para levar. "
            f"A {principal} pediu para eu te perguntar se você consegue ir com ela 🚗\n\n"
            "Ela vai ficar feliz com a sua companhia. E se não der, tudo bem também, é só me dizer 🙂")


def aceitou_para_ele(nome: str, dt) -> str:
    return (f"Que bom, {nome}! 🥰 Combinado: você leva a vó {na(dt)} {quando_txt(dt)}.\n"
            "Na véspera eu te lembro, e no dia te mando o relatório para mostrar ao médico.")


def aceitou_para_principal(nome: str, dt) -> str:
    return f"Boa notícia 💛 O {nome} vai levar a sua mãe na consulta de {quando_txt(dt)}. Uma preocupação a menos para você."


def recusou_para_ele(nome: str) -> str:
    return f"Tudo bem, {nome}, obrigada por responder 💛 Eu vejo com outra pessoa."


def recusou_para_principal(nome: str, dt) -> str:
    return f"O {nome} não consegue levar dessa vez ({quando_txt(dt)}). Quer que eu veja com outra pessoa que tem carro?"


def lembrete_vespera(nome: str, tipo: str, dt, local: str) -> str:
    return (f"Oi, {nome}! Lembrete com carinho 💛 Amanhã ({quando_txt(dt)}) você leva a vó no {tipo.lower()}"
            + (f", em {local}" if local else "") + ".\nTe mando o relatório aqui antes de sair 📄🚗")


AJUDA = ("Como falar comigo:\n"
         "✅ Cheguei: começo do turno. Você recebe a passagem e as tarefas.\n"
         "👋 Saindo: fim do turno. Eu confiro pendências e passo tudo para o próximo.\n"
         "🎙️ Mande um áudio contando o que fez. Eu entendo e anoto.\n"
         "📋 Passagem de turno: como ela está e o que fazer agora.\n"
         "📊 Como ela está: o painel do dia.\n"
         "📅 Agenda: consultas e quem acompanha.\n"
         "📄 Relatório pro médico: PDF dos últimos 7 dias.\n"
         "🔄 Trocar quem sou: escolher outro papel.")
