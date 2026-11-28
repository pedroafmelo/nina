"""Bot do Telegram da Nina. Rodar: make bot (precisa de TELEGRAM_BOT_TOKEN no .env).
Usa o mesmo banco e o mesmo relógio do painel (app.py)."""
import json
import logging
import os
import re
from datetime import datetime, timedelta

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler,
                          filters)

from nina import calendario, ia, mensagens, rotina
from nina.config import DB_PATH, TELEGRAM_BOT_TOKEN
from nina.db import conectar, criar_tabelas
from nina.relatorio_pdf import gerar_pdf

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("nina.bot")

conn = conectar()
criar_tabelas(conn)
_inode = os.stat(DB_PATH).st_ino


def atualizar_conexao():
    """O `make demo` recria o arquivo do banco: reconecta quando isso acontece."""
    global conn, _inode
    try:
        ino = os.stat(DB_PATH).st_ino
    except FileNotFoundError:
        return
    if ino != _inode:
        conn = conectar(); _inode = ino
        log.info("banco recriado: reconectado")

B_CHECKIN, B_CHECKOUT = "✅ Cheguei", "👋 Saindo"
B_PASSAGEM, B_PAINEL, B_AGENDA, B_RELATORIO, B_TROCAR = (
    "📋 Passagem de turno", "📊 Como ela está", "📅 Agenda", "📄 Relatório pro médico", "🔄 Trocar quem sou")
TECLADO = ReplyKeyboardMarkup([[B_CHECKIN, B_CHECKOUT], [B_PASSAGEM, B_PAINEL], [B_AGENDA, B_RELATORIO], [B_TROCAR]],
                              resize_keyboard=True)
ERRO_IA = "Tive um probleminha para entender agora 😕 Pode tentar de novo em um minuto?"


# ---------- quem é quem ----------
def quem_sou(chat_id):
    atualizar_conexao()
    r = conn.execute("SELECT c.* FROM telegram t JOIN cuidador c ON c.id=t.cuidador_id WHERE t.chat_id=?",
                     (chat_id,)).fetchone()
    return dict(r) if r else None


def chats_de(cuidador_id):
    return [r["chat_id"] for r in conn.execute("SELECT chat_id FROM telegram WHERE cuidador_id=?", (cuidador_id,))]


def chats_por_nome(nome):
    return [r["chat_id"] for r in conn.execute(
        "SELECT t.chat_id FROM telegram t JOIN cuidador c ON c.id=t.cuidador_id WHERE c.nome=?", (nome,))]


async def enviar(ctx, chat_ids, texto, **kw):
    for cid in chat_ids:
        try:
            await ctx.bot.send_message(cid, texto, **kw)
        except Exception as e:
            log.warning("falha ao enviar para %s: %s", cid, e)


def teclado_papeis():
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"{c['nome']} · {c['descricao']}", callback_data=f"papel:{c['id']}")]
                                 for c in rotina.cuidadores(conn)])


# ---------- comandos ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    atualizar_conexao()
    await update.message.reply_text(
        "Oi! Eu sou a Nina 💛 Organizo o cuidado da Dona Maria entre todo mundo que cuida dela.\n\n"
        "Para começar, me diz: quem é você nesta demonstração?", reply_markup=teclado_papeis())


async def ajuda(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(mensagens.AJUDA, reply_markup=TECLADO)


async def escolher_papel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    atualizar_conexao()
    q = update.callback_query
    await q.answer()
    cid = int(q.data.split(":")[1])
    conn.execute("INSERT OR REPLACE INTO telegram VALUES (?,?,?)",
                 (q.message.chat_id, cid, q.from_user.first_name if q.from_user else None))
    conn.commit()
    c = rotina.cuidador(conn, cid)
    await q.edit_message_text(f"Combinado: aqui você é {c['nome']} ({c['descricao']}).")
    await ctx.bot.send_message(q.message.chat_id, mensagens.boas_vindas(c), reply_markup=TECLADO)


async def precisa_papel(update: Update):
    await update.message.reply_text("Antes, me diz quem é você 🙂", reply_markup=teclado_papeis())


async def passagem(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    eu = quem_sou(update.effective_chat.id)
    if not eu:
        return await precisa_papel(update)
    await ctx.bot.send_chat_action(update.effective_chat.id, "typing")
    agora = rotina.agora(conn)
    estado = rotina.resumo_estado(conn, agora)
    estado["remedios"]["app"] = rotina.pessoa(conn)["app_remedio"]
    try:
        txt = ia.passagem(estado, eu["papel"], eu["nome"])
    except Exception as e:
        log.exception("passagem: %s", e); txt = ERRO_IA
    await update.message.reply_text(txt, reply_markup=TECLADO)


def texto_passagem(papel, nome):
    agora = rotina.agora(conn)
    estado = rotina.resumo_estado(conn, agora)
    estado["remedios"]["app"] = rotina.pessoa(conn)["app_remedio"]
    return ia.passagem(estado, papel, nome)


async def cheguei(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    eu = quem_sou(update.effective_chat.id)
    if not eu:
        return await precisa_papel(update)
    agora = rotina.agora(conn)
    pres, novo = rotina.checkin(conn, eu["id"], agora)
    tarefas = rotina.tarefas_ate(conn, agora, rotina.fim_do_turno(conn, eu["id"], agora))
    await update.message.reply_text(mensagens.checkin(eu, tarefas, pres["entrada"], novo), reply_markup=TECLADO)
    if novo:
        await ctx.bot.send_chat_action(update.effective_chat.id, "typing")
        try:
            await update.message.reply_text("📋 Como foi até agora:\n\n" + texto_passagem(eu["papel"], eu["nome"]))
        except Exception as e:
            log.exception("passagem no check-in: %s", e)
        principal = rotina.principal(conn)
        if eu["id"] != principal["id"]:
            await enviar(ctx, chats_de(principal["id"]), f"✅ {eu['nome']} chegou às {agora.strftime('%H:%M')} e assumiu o cuidado.")


async def saindo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    eu = quem_sou(update.effective_chat.id)
    if not eu:
        return await precisa_papel(update)
    agora = rotina.agora(conn)
    if not rotina.presenca_aberta(conn, eu["id"]):
        rotina.checkin(conn, eu["id"], agora)   # saiu sem ter feito check-in: registra mesmo assim
    pend = rotina.pendencias_turno(conn, agora)
    if not pend:
        return await finalizar_turno(ctx, update.effective_chat.id, eu)
    botoes = []
    for p in pend:
        if p["tipo"] == "remedio":
            botoes.append([InlineKeyboardButton(f"Dei o {p['nome']} das {p['hora']} ✅", callback_data=f"rem:{p['nome']}:{p['hora']}")])
        else:
            botoes.append([InlineKeyboardButton(f"Virei agora ({rotina.rotulo(p['lado'])}) ✅", callback_data=f"pos:{p['lado']}")])
    botoes.append([InlineKeyboardButton("Encerrar turno 👋", callback_data="fim")])
    await update.message.reply_text(mensagens.checkout_pendencias(eu, pend), reply_markup=InlineKeyboardMarkup(botoes))


async def finalizar_turno(ctx, chat_id, eu):
    agora = rotina.agora(conn)
    rotina.checkout(conn, eu["id"], agora)
    prox = rotina.proximo_turno(conn, agora, exceto_id=eu["id"])
    prox_c = rotina.cuidador(conn, prox["cuidador_id"]) if prox else None
    enviado = None
    if prox_c and chats_de(prox_c["id"]):
        try:
            txt = texto_passagem(prox_c["papel"], prox_c["nome"])
            await enviar(ctx, chats_de(prox_c["id"]), mensagens.passagem_para_proximo(eu, txt))
            enviado = prox_c
        except Exception as e:
            log.exception("passagem para o próximo: %s", e)
    await ctx.bot.send_message(chat_id, mensagens.checkout_ok(eu, enviado), reply_markup=TECLADO)
    if prox_c and not enviado:
        await ctx.bot.send_message(chat_id, f"{prox_c['nome']} ainda não está no Telegram da Nina; a passagem fica no painel.")
    principal = rotina.principal(conn)
    if eu["id"] != principal["id"]:
        pend = rotina.pendencias_turno(conn, agora)
        extra = f" Ficou pendente: {', '.join(p['texto'] for p in pend)}." if pend else " Tudo registrado ✅"
        await enviar(ctx, chats_de(principal["id"]), f"👋 {eu['nome']} encerrou o turno às {agora.strftime('%H:%M')}.{extra}")


async def botoes_checkout(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    atualizar_conexao()
    q = update.callback_query
    await q.answer()
    eu = quem_sou(q.message.chat_id)
    agora = rotina.agora(conn)
    partes = q.data.split(":")
    if partes[0] == "rem":
        rotina.salvar_relato(conn, {"remedios_dados": [partes[1]]}, eu["id"], agora, origem="texto")
        await ctx.bot.send_message(q.message.chat_id, f"Anotado: {partes[1]} das {partes[2]} dado ✅")
    elif partes[0] == "pos":
        rotina.salvar_relato(conn, {"posicao": partes[1]}, eu["id"], agora, origem="texto")
        await ctx.bot.send_message(q.message.chat_id, f"Anotado: virada para {rotina.rotulo(partes[1])} ✅")
    elif partes[0] == "fim":
        await q.edit_message_reply_markup(None)
        await finalizar_turno(ctx, q.message.chat_id, eu)


async def painel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not quem_sou(update.effective_chat.id):
        return await precisa_papel(update)
    await update.message.reply_text(mensagens.painel(conn, rotina.agora(conn)), reply_markup=TECLADO)


async def agenda(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    eu = quem_sou(update.effective_chat.id)
    if not eu:
        return await precisa_papel(update)
    agora = rotina.agora(conn)
    evs = [e for e in calendario.eventos(conn, agora) if e["tipo"] == "consulta"]
    if not evs:
        await update.message.reply_text("Nenhuma consulta nos próximos 7 dias 🙂", reply_markup=TECLADO)
    for ev in evs:
        botoes = [[InlineKeyboardButton("📅 Adicionar ao Google Agenda", url=calendario.link_google(ev))]]
        await update.message.reply_text(f"📅 {ev['inicio'].strftime('%d/%m às %H:%M')}\n{ev['titulo']}\n{ev['local']}",
                                        reply_markup=InlineKeyboardMarkup(botoes))
    for a in rotina.alertas_agenda(conn, agora):
        await update.message.reply_text("🟡 " + a["texto"], reply_markup=teclado_pergunta(a) if eu["papel"] == "principal" else None)


def teclado_pergunta(a):
    if not a.get("sugestao"):
        return None
    sug = next(c for c in rotina.cuidadores(conn) if c["nome"] == a["sugestao"])
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"Sim, pergunta pro {sug['nome']}",
                                                       callback_data=f"perg:{a['compromisso_id']}:{sug['id']}")]])


async def relatorio(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not quem_sou(update.effective_chat.id):
        return await precisa_papel(update)
    await update.message.reply_text("Organizando o histórico dos últimos 7 dias… 📄")
    await ctx.bot.send_chat_action(update.effective_chat.id, "upload_document")
    try:
        txt = ia.relatorio_medico(rotina.historico(conn, rotina.agora(conn)))
        pdf = gerar_pdf(f"Relatório - {rotina.pessoa(conn)['nome']}", txt)
        await ctx.bot.send_document(update.effective_chat.id, document=pdf, filename="relatorio_nina.pdf",
                                    caption="Pronto! Leve na consulta 💛 (não substitui avaliação médica)")
    except Exception as e:
        log.exception("relatorio: %s", e)
        await update.message.reply_text(ERRO_IA)


async def avancar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """/avancar 120 -> adianta o relógio da demo (o painel vê a mesma hora)."""
    if rotina.modo_relogio(conn) != "demo":
        return await update.message.reply_text("O relógio está na hora real.")
    minutos = int(ctx.args[0]) if ctx.args and ctx.args[0].lstrip("-").isdigit() else 30
    rotina.avancar_relogio(conn, minutos)
    await update.message.reply_text(f"🕑 Relógio da demo: {rotina.agora(conn).strftime('%d/%m %H:%M')}")
    await verificar(ctx)


# ---------- relato por áudio ou texto ----------
async def relato(update: Update, ctx: ContextTypes.DEFAULT_TYPE, texto=None, audio=None, mime=None):
    eu = quem_sou(update.effective_chat.id)
    if not eu:
        return await precisa_papel(update)
    await ctx.bot.send_chat_action(update.effective_chat.id, "typing")
    agora = rotina.agora(conn)
    contexto = json.dumps({"ultima_posicao": rotina.estado_posicao(conn, agora)["ultima"],
                           "hora": agora.strftime("%H:%M")}, ensure_ascii=False)
    try:
        dados = ia.relato_para_json(texto=texto, audio=audio, mime=mime or "audio/ogg", contexto=contexto)
    except ia.ForaDoRoteiro as e:
        return await update.message.reply_text(str(e))
    except Exception as e:
        log.exception("relato: %s", e)
        return await update.message.reply_text(ERRO_IA)
    feitos = rotina.salvar_relato(conn, dados, eu["id"], agora, origem="audio" if audio else "texto",
                                  texto_original=texto or "")
    await update.message.reply_text(mensagens.relato_registrado(eu, feitos, conn, agora), reply_markup=TECLADO)
    principal = rotina.principal(conn)
    for tipo, valor, nivel in feitos:
        if tipo == "observacao" and nivel == "urgente":
            await enviar(ctx, [c for c in chats_de(principal["id"]) if c != update.effective_chat.id],
                         mensagens.urgente_para_principal(eu["nome"], valor))


async def voz(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    midia = update.message.voice or update.message.audio
    arq = await midia.get_file()
    dados = bytes(await arq.download_as_bytearray())
    await relato(update, ctx, audio=dados, mime=getattr(midia, "mime_type", None) or "audio/ogg")


async def texto(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    t = update.message.text.strip()
    rotas = {B_CHECKIN: cheguei, B_CHECKOUT: saindo, B_PASSAGEM: passagem, B_PAINEL: painel,
             B_AGENDA: agenda, B_RELATORIO: relatorio}
    if t in rotas:
        return await rotas[t](update, ctx)
    if t == B_TROCAR:
        return await start(update, ctx)
    await relato(update, ctx, texto=t)


async def midia_nao_suportada(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Por enquanto eu entendo áudio e texto 🙂 Me conta por áudio o que aconteceu?")


# ---------- consulta: quem acompanha ----------
async def botoes_consulta(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    atualizar_conexao()
    q = update.callback_query
    await q.answer()
    acao, comp_id, cuid_id = q.data.split(":")
    comp_id, cuid_id = int(comp_id), int(cuid_id)
    c = rotina.cuidador(conn, cuid_id)
    principal = rotina.principal(conn)
    comp = conn.execute("SELECT * FROM compromisso WHERE id=?", (comp_id,)).fetchone()
    dt = datetime.strptime(f"{comp['dia']} {comp['hora']}", "%Y-%m-%d %H:%M")
    if acao == "perg":
        destinos = chats_de(cuid_id)
        if not destinos:
            calendario.definir_acompanhante(conn, comp_id, cuid_id)
            await q.edit_message_text(f"{c['nome']} ainda não entrou no Telegram da Nina. Marquei como acompanhante mesmo assim ✅")
            return
        await q.edit_message_text(mensagens.pergunta_enviada(c["nome"]))
        botoes = InlineKeyboardMarkup([[InlineKeyboardButton("Posso levar 🚗", callback_data=f"sim:{comp_id}:{cuid_id}"),
                                        InlineKeyboardButton("Dessa vez não dá", callback_data=f"nao:{comp_id}:{cuid_id}")]])
        await enviar(ctx, destinos, mensagens.pergunta_acompanhante(c["nome"], principal["nome"], comp["tipo"], dt),
                     reply_markup=botoes)
    elif acao == "sim":
        calendario.definir_acompanhante(conn, comp_id, cuid_id)
        ev = next(e for e in calendario.eventos(conn, rotina.agora(conn), dias=30) if e["id"] == f"comp-{comp_id}")
        link = InlineKeyboardMarkup([[InlineKeyboardButton("📅 Adicionar ao Google Agenda", url=calendario.link_google(ev))]])
        await q.edit_message_text(mensagens.aceitou_para_ele(c["nome"], dt))
        await ctx.bot.send_message(q.message.chat_id, "Quer colocar na sua agenda?", reply_markup=link)
        await enviar(ctx, chats_de(principal["id"]), mensagens.aceitou_para_principal(c["nome"], dt), reply_markup=link)
    elif acao == "nao":
        await q.edit_message_text(mensagens.recusou_para_ele(c["nome"]))
        await enviar(ctx, chats_de(principal["id"]), mensagens.recusou_para_principal(c["nome"], dt))


# ---------- verificação periódica: lembretes e avisos ----------
def ja_enviado(chave):
    if conn.execute("SELECT 1 FROM aviso_enviado WHERE chave=?", (chave,)).fetchone():
        return True
    conn.execute("INSERT INTO aviso_enviado VALUES (?, datetime('now'))", (chave,)); conn.commit()
    return False


async def verificar(ctx: ContextTypes.DEFAULT_TYPE):
    atualizar_conexao()
    try:
        agora = rotina.agora(conn)
        pos = rotina.estado_posicao(conn, agora)
        turno = rotina.no_turno(conn, agora)
        quando = pos["quando"].strftime("%Y-%m-%d %H:%M")
        # lembrete na hora certa, para quem está no turno
        if turno and pos["status"] in ("agora", "atrasada") and not ja_enviado(f"lembrete|{quando}|{turno['id']}"):
            await enviar(ctx, chats_de(turno["id"]), mensagens.lembrete_posicao(turno, pos))
        amanha = (agora + timedelta(days=1)).date().isoformat()
        if agora.hour >= 18:
            for comp in conn.execute("SELECT * FROM compromisso WHERE dia=? AND responsavel_id IS NOT NULL", (amanha,)):
                if not ja_enviado(f"vespera|{comp['id']}|{comp['responsavel_id']}"):
                    r = rotina.cuidador(conn, comp["responsavel_id"])
                    dt = datetime.strptime(f"{comp['dia']} {comp['hora']}", "%Y-%m-%d %H:%M")
                    await enviar(ctx, chats_de(r["id"]), mensagens.lembrete_vespera(r["nome"], comp["tipo"], dt, comp["local"]))
        for a in rotina.avisos(conn, agora):
            norm = re.sub(r"\d+ min", "", a["texto"])
            chave = f"aviso|{a['para']}|{norm}|" + (quando if "posição" in a["texto"] else agora.date().isoformat())
            if ja_enviado(chave):
                continue
            markup = teclado_pergunta(a) if a.get("compromisso_id") else None
            await enviar(ctx, chats_por_nome(a["para"]), mensagens.aviso(a), reply_markup=markup)
    except Exception as e:
        log.exception("verificar: %s", e)


def main():
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("Defina TELEGRAM_BOT_TOKEN no .env (crie o bot no @BotFather).")
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler(["start", "quem"], start))
    app.add_handler(CommandHandler("ajuda", ajuda))
    app.add_handler(CommandHandler("turno", passagem))
    app.add_handler(CommandHandler("cheguei", cheguei))
    app.add_handler(CommandHandler("saindo", saindo))
    app.add_handler(CallbackQueryHandler(botoes_checkout, pattern=r"^(rem|pos|fim)"))
    app.add_handler(CommandHandler("painel", painel))
    app.add_handler(CommandHandler("agenda", agenda))
    app.add_handler(CommandHandler("relatorio", relatorio))
    app.add_handler(CommandHandler("avancar", avancar))
    app.add_handler(CallbackQueryHandler(escolher_papel, pattern=r"^papel:"))
    app.add_handler(CallbackQueryHandler(botoes_consulta, pattern=r"^(perg|sim|nao):"))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, voz))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texto))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL | filters.VIDEO, midia_nao_suportada))
    app.job_queue.run_repeating(verificar, interval=20, first=5)
    log.info("Nina no Telegram: rodando (Ctrl+C para parar)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
