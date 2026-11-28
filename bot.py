"""Bot do Telegram da Nina. Rodar: make bot (precisa de TELEGRAM_BOT_TOKEN no .env).
Cada família tem o próprio banco; a demonstração (Dona Maria) é o banco "demo", o mesmo do painel (app.py)."""
import json
import logging
import re
from datetime import datetime, timedelta

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler,
                          filters)

from nina import cadastro, calendario, contas, ia, mensagens, rotina
from nina.config import TELEGRAM_BOT_TOKEN
from nina.relatorio_pdf import gerar_pdf

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("nina.bot")

B_CHECKIN, B_CHECKOUT = "✅ Cheguei", "👋 Saindo"
B_PASSAGEM, B_PAINEL, B_AGENDA, B_RELATORIO, B_TROCAR = (
    "📋 Passagem de turno", "📊 Como está", "📅 Agenda", "📄 Relatório pro médico", "🔄 Trocar")
TECLADO = ReplyKeyboardMarkup([[B_CHECKIN, B_CHECKOUT], [B_PASSAGEM, B_PAINEL], [B_AGENDA, B_RELATORIO], [B_TROCAR]],
                              resize_keyboard=True)
ERRO_IA = "Tive um probleminha para entender agora 😕 Pode tentar de novo em um minuto?"
FMT = "%Y-%m-%d %H:%M"


# ---------- quem é quem ----------
class Sessao:
    """Família (banco) + conexão + quem está falando."""
    def __init__(self, banco, conn, eu):
        self.banco, self.conn, self.eu = banco, conn, eu
        self.p = rotina.pessoa(conn)


def sessao(chat_id):
    v = contas.vinculo(chat_id)
    if not v:
        return None
    try:
        conn = contas.conectar_banco(v["banco"])
        r = conn.execute("SELECT * FROM cuidador WHERE id=?", (v["cuidador_id"],)).fetchone()
    except Exception:
        return None
    return Sessao(v["banco"], conn, dict(r)) if r else None


async def enviar(ctx, chat_ids, texto, **kw):
    for cid in chat_ids:
        try:
            await ctx.bot.send_message(cid, texto, **kw)
        except Exception as e:
            log.warning("falha ao enviar para %s: %s", cid, e)


def menu_inicial():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👀 Ver a demonstração (Dona Maria)", callback_data="menu:demo")],
        [InlineKeyboardButton("✨ Cadastrar minha família do zero", callback_data="menu:novo")],
    ])


def teclado_papeis(banco):
    conn = contas.conectar_banco(banco)
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"{c['nome']} · {c['descricao']}", callback_data=f"papel:{banco}:{c['id']}")]
                                 for c in rotina.cuidadores(conn)])


async def precisa_papel(update: Update):
    await update.effective_message.reply_text("Antes, me diz como você quer usar a Nina 🙂", reply_markup=menu_inicial())


# ---------- início, demonstração e convites ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    if ctx.args:   # link de convite: t.me/<bot>?start=<codigo>
        r = contas.usar_convite(ctx.args[0], chat, update.effective_user.first_name)
        if r:
            s = sessao(chat)
            await update.message.reply_text(mensagens.boas_vindas(s.eu, s.p), reply_markup=TECLADO)
            princ = rotina.principal(s.conn)
            if princ["id"] != s.eu["id"]:
                await enviar(ctx, contas.chats(s.banco, princ["id"]), f"💛 {s.eu['nome']} entrou na Nina pelo seu convite.")
            return
        await update.message.reply_text("Esse convite não funcionou 😕 Peça um novo link para quem te convidou.")
    contas.encerrar_cadastro(chat)
    await update.message.reply_text(
        "Oi! Eu sou a Nina 💛 Organizo o cuidado de quem a gente ama, entre todo mundo que cuida.\n\n"
        "Você quer ver uma demonstração pronta, ou cadastrar a sua família?", reply_markup=menu_inicial())


async def menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "menu:demo":
        await q.edit_message_text("Demonstração: a Dona Maria, 84 anos, acamada, cuidada pela filha Cláudia, "
                                  "pela cuidadora Joana e pelo neto Pedro.\n\nQuem você quer ser?",
                                  reply_markup=teclado_papeis("demo"))
    else:
        await q.edit_message_reply_markup(None)
        await iniciar_cadastro(q.message.chat_id, ctx)


async def escolher_papel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    _, banco, cid = q.data.split(":")
    contas.vincular(q.message.chat_id, banco, int(cid), q.from_user.first_name if q.from_user else None)
    s = sessao(q.message.chat_id)
    await q.edit_message_text(f"Combinado: aqui você é {s.eu['nome']} ({s.eu['descricao']}).")
    await ctx.bot.send_message(q.message.chat_id, mensagens.boas_vindas(s.eu, s.p), reply_markup=TECLADO)


async def ajuda(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(mensagens.AJUDA, reply_markup=TECLADO)


# ---------- cadastro do zero, por conversa ----------
BOTOES_CONFIRMA = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Está certo", callback_data="cad:ok"),
                                         InlineKeyboardButton("✏️ Corrigir", callback_data="cad:corrigir")]])
RESUMO = {"pessoa": mensagens.resumo_pessoa, "equipe": mensagens.resumo_equipe,
          "remedios": mensagens.resumo_remedios, "rotina": mensagens.resumo_rotina}


async def iniciar_cadastro(chat_id, ctx):
    contas.salvar_cadastro(chat_id, "pessoa", {})
    await ctx.bot.send_message(chat_id, mensagens.CAD_PERGUNTA["pessoa"])


async def cmd_cadastrar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await iniciar_cadastro(update.effective_chat.id, ctx)


async def cadastro_entrada(update: Update, ctx, est, texto=None, midia=None, mime=None):
    """Recebe a resposta (texto, áudio, foto ou PDF) da etapa atual e mostra o que a IA entendeu."""
    chat = update.effective_chat.id
    etapa = est["etapa"].replace("_confirmar", "")
    if etapa == "quem_sou":
        return await update.message.reply_text("Toque no seu nome aqui em cima 🙂")
    await ctx.bot.send_chat_action(chat, "typing")
    contexto = json.dumps({k: v for k, v in est["dados"].items() if k != etapa}, ensure_ascii=False)[:1500]
    try:
        d = ia.extrair_cadastro(etapa, texto=texto, midia=midia, mime=mime, contexto=contexto)
    except ia.ForaDoRoteiro as e:
        return await update.message.reply_text(str(e))
    except Exception as e:
        log.exception("cadastro: %s", e)
        return await update.message.reply_text(ERRO_IA)
    if etapa == "rotina":   # ajuste parcial: mantém o que não foi dito
        d = {**est["dados"].get("rotina", {}), **{k: v for k, v in d.items() if v is not None}}
    est["dados"][etapa] = d
    contas.salvar_cadastro(chat, f"{etapa}_confirmar", est["dados"])
    await update.message.reply_text(RESUMO[etapa](d), reply_markup=BOTOES_CONFIRMA)


async def botoes_cadastro(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    chat = q.message.chat_id
    est = contas.cadastro(chat)
    if not est:
        return await q.edit_message_reply_markup(None)
    etapa = est["etapa"].replace("_confirmar", "")
    dados = est["dados"]
    if q.data == "cad:corrigir":
        contas.salvar_cadastro(chat, etapa, dados)
        await q.edit_message_reply_markup(None)
        return await ctx.bot.send_message(chat, "Sem problema! Me manda de novo, do seu jeito 🙂")
    if q.data.startswith("cad:eu:"):
        dados["criador_idx"] = int(q.data.split(":")[2])
        contas.salvar_cadastro(chat, "remedios", dados)
        await q.edit_message_reply_markup(None)
        return await ctx.bot.send_message(chat, mensagens.CAD_PERGUNTA["remedios"])
    await q.edit_message_reply_markup(None)   # cad:ok
    if etapa == "pessoa":
        contas.salvar_cadastro(chat, "equipe", dados)
        await ctx.bot.send_message(chat, mensagens.CAD_PERGUNTA["equipe"])
    elif etapa == "equipe":
        cuid = (dados.get("equipe") or {}).get("cuidadores") or []
        botoes = [[InlineKeyboardButton(f"Sou eu: {c['nome']}", callback_data=f"cad:eu:{i}")] for i, c in enumerate(cuid)]
        botoes.append([InlineKeyboardButton("Não estou na lista (eu coordeno)", callback_data="cad:eu:-1")])
        contas.salvar_cadastro(chat, "quem_sou", dados)
        await ctx.bot.send_message(chat, "E quem é você nessa lista? Você vai receber os avisos importantes 💛",
                                   reply_markup=InlineKeyboardMarkup(botoes))
    elif etapa == "remedios":
        acamado = (dados.get("pessoa") or {}).get("acamado")
        dados["rotina"] = {"intervalo_posicao_min": 120 if acamado else 0, "meta_agua_ml": 1500}
        contas.salvar_cadastro(chat, "rotina_confirmar", dados)
        await ctx.bot.send_message(chat, mensagens.resumo_rotina(dados["rotina"]), reply_markup=BOTOES_CONFIRMA)
    elif etapa == "rotina":
        try:
            banco, convites = cadastro.criar_familia(dados, dados.get("criador_idx", -1), chat,
                                                     q.from_user.first_name if q.from_user else None)
        except Exception as e:
            log.exception("criar família: %s", e)
            return await ctx.bot.send_message(chat, ERRO_IA)
        contas.encerrar_cadastro(chat)
        await ctx.bot.send_message(chat, mensagens.cadastro_pronto(dados["pessoa"]["nome"], convites, ctx.bot.username),
                                   reply_markup=TECLADO, disable_web_page_preview=True)


# ---------- passagem, painel, agenda, relatório ----------
def texto_passagem(s: Sessao, papel, nome):
    agora = rotina.agora(s.conn)
    estado = rotina.resumo_estado(s.conn, agora)
    estado["remedios"]["app"] = s.p["app_remedio"]
    return ia.passagem(estado, papel, nome)


async def passagem(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    s = sessao(update.effective_chat.id)
    if not s:
        return await precisa_papel(update)
    await ctx.bot.send_chat_action(update.effective_chat.id, "typing")
    try:
        txt = texto_passagem(s, s.eu["papel"], s.eu["nome"])
    except Exception as e:
        log.exception("passagem: %s", e); txt = ERRO_IA
    await update.message.reply_text(txt, reply_markup=TECLADO)


async def painel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    s = sessao(update.effective_chat.id)
    if not s:
        return await precisa_papel(update)
    await update.message.reply_text(mensagens.painel(s.conn, rotina.agora(s.conn)), reply_markup=TECLADO)


def teclado_pergunta(conn, a):
    if not a.get("sugestao"):
        return None
    sug = next(c for c in rotina.cuidadores(conn) if c["nome"] == a["sugestao"])
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"Sim, pergunta pro {sug['nome']}",
                                                       callback_data=f"perg:{a['compromisso_id']}:{sug['id']}")]])


async def agenda(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    s = sessao(update.effective_chat.id)
    if not s:
        return await precisa_papel(update)
    agora = rotina.agora(s.conn)
    evs = [e for e in calendario.eventos(s.conn, agora) if e["tipo"] == "consulta"]
    if not evs:
        await update.message.reply_text("Nenhuma consulta nos próximos 7 dias 🙂", reply_markup=TECLADO)
    for ev in evs:
        botoes = [[InlineKeyboardButton("📅 Adicionar ao Google Agenda", url=calendario.link_google(ev))]]
        await update.message.reply_text(f"📅 {ev['inicio'].strftime('%d/%m às %H:%M')}\n{ev['titulo']}\n{ev['local']}",
                                        reply_markup=InlineKeyboardMarkup(botoes))
    for a in rotina.alertas_agenda(s.conn, agora):
        await update.message.reply_text("🟡 " + a["texto"],
                                        reply_markup=teclado_pergunta(s.conn, a) if s.eu["papel"] == "principal" else None)


async def relatorio(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    s = sessao(update.effective_chat.id)
    if not s:
        return await precisa_papel(update)
    await update.message.reply_text("Organizando o histórico dos últimos 7 dias… 📄")
    await ctx.bot.send_chat_action(update.effective_chat.id, "upload_document")
    try:
        txt = ia.relatorio_medico(rotina.historico(s.conn, rotina.agora(s.conn)))
        pdf = gerar_pdf(f"Relatório - {s.p['nome']}", txt)
        await ctx.bot.send_document(update.effective_chat.id, document=pdf, filename="relatorio_nina.pdf",
                                    caption="Pronto! Leve na consulta 💛 (não substitui avaliação médica)")
    except Exception as e:
        log.exception("relatorio: %s", e)
        await update.message.reply_text(ERRO_IA)


async def avancar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """/avancar 120 -> adianta o relógio da demo (o painel vê a mesma hora)."""
    s = sessao(update.effective_chat.id)
    if not s:
        return await precisa_papel(update)
    if rotina.modo_relogio(s.conn) != "demo":
        return await update.message.reply_text("Aqui o relógio é a hora real 🙂 (/avancar só funciona na demonstração)")
    minutos = int(ctx.args[0]) if ctx.args and ctx.args[0].lstrip("-").isdigit() else 30
    rotina.avancar_relogio(s.conn, minutos)
    await update.message.reply_text(f"🕑 Relógio da demo: {rotina.agora(s.conn).strftime('%d/%m %H:%M')}")
    await verificar(ctx)


# ---------- check-in / check-out ----------
async def cheguei(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    s = sessao(update.effective_chat.id)
    if not s:
        return await precisa_papel(update)
    agora = rotina.agora(s.conn)
    pres, novo = rotina.checkin(s.conn, s.eu["id"], agora)
    tarefas = rotina.tarefas_ate(s.conn, agora, rotina.fim_do_turno(s.conn, s.eu["id"], agora))
    await update.message.reply_text(mensagens.checkin(s.eu, tarefas, pres["entrada"], novo, s.p), reply_markup=TECLADO)
    if novo:
        await ctx.bot.send_chat_action(update.effective_chat.id, "typing")
        try:
            await update.message.reply_text("📋 Como foi até agora:\n\n" + texto_passagem(s, s.eu["papel"], s.eu["nome"]))
        except Exception as e:
            log.exception("passagem no check-in: %s", e)
        princ = rotina.principal(s.conn)
        if s.eu["id"] != princ["id"]:
            await enviar(ctx, contas.chats(s.banco, princ["id"]),
                         f"✅ {s.eu['nome']} chegou às {agora.strftime('%H:%M')} e assumiu o cuidado.")


async def saindo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    s = sessao(update.effective_chat.id)
    if not s:
        return await precisa_papel(update)
    agora = rotina.agora(s.conn)
    if not rotina.presenca_aberta(s.conn, s.eu["id"]):
        rotina.checkin(s.conn, s.eu["id"], agora)
    pend = rotina.pendencias_turno(s.conn, agora)
    if not pend:
        return await finalizar_turno(ctx, update.effective_chat.id, s)
    botoes = []
    for x in pend:
        if x["tipo"] == "remedio":
            botoes.append([InlineKeyboardButton(f"Dei o {x['nome']} das {x['hora']} ✅", callback_data=f"rem:{x['nome']}:{x['hora']}")])
        else:
            botoes.append([InlineKeyboardButton(f"Virei agora ({rotina.rotulo(x['lado'])}) ✅", callback_data=f"pos:{x['lado']}")])
    botoes.append([InlineKeyboardButton("Encerrar turno 👋", callback_data="fim")])
    await update.message.reply_text(mensagens.checkout_pendencias(s.eu, pend), reply_markup=InlineKeyboardMarkup(botoes))


async def finalizar_turno(ctx, chat_id, s: Sessao):
    agora = rotina.agora(s.conn)
    rotina.checkout(s.conn, s.eu["id"], agora)
    prox = rotina.proximo_turno(s.conn, agora, exceto_id=s.eu["id"])
    prox_c = rotina.cuidador(s.conn, prox["cuidador_id"]) if prox else None
    enviado = None
    if prox_c and contas.chats(s.banco, prox_c["id"]):
        try:
            txt = texto_passagem(s, prox_c["papel"], prox_c["nome"])
            await enviar(ctx, contas.chats(s.banco, prox_c["id"]), mensagens.passagem_para_proximo(s.eu, txt))
            enviado = prox_c
        except Exception as e:
            log.exception("passagem para o próximo: %s", e)
    await ctx.bot.send_message(chat_id, mensagens.checkout_ok(s.eu, enviado), reply_markup=TECLADO)
    if prox_c and not enviado:
        await ctx.bot.send_message(chat_id, f"{prox_c['nome']} ainda não está no Telegram da Nina; a passagem fica no painel.")
    princ = rotina.principal(s.conn)
    if s.eu["id"] != princ["id"]:
        pend = rotina.pendencias_turno(s.conn, agora)
        extra = f" Ficou pendente: {', '.join(x['texto'] for x in pend)}." if pend else " Tudo registrado ✅"
        await enviar(ctx, contas.chats(s.banco, princ["id"]),
                     f"👋 {s.eu['nome']} encerrou o turno às {agora.strftime('%H:%M')}.{extra}")


async def botoes_checkout(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    s = sessao(q.message.chat_id)
    if not s:
        return
    agora = rotina.agora(s.conn)
    partes = q.data.split(":")
    if partes[0] == "rem":
        rotina.salvar_relato(s.conn, {"remedios_dados": [partes[1]]}, s.eu["id"], agora, origem="texto")
        await ctx.bot.send_message(q.message.chat_id, f"Anotado: {partes[1]} das {partes[2]} dado ✅")
    elif partes[0] == "pos":
        rotina.salvar_relato(s.conn, {"posicao": partes[1]}, s.eu["id"], agora, origem="texto")
        await ctx.bot.send_message(q.message.chat_id, f"Anotado: posição {rotina.rotulo(partes[1])} ✅")
    elif partes[0] == "fim":
        await q.edit_message_reply_markup(None)
        await finalizar_turno(ctx, q.message.chat_id, s)


# ---------- relato por áudio, texto ou mídia ----------
async def relato(update: Update, ctx: ContextTypes.DEFAULT_TYPE, texto=None, audio=None, mime=None):
    chat = update.effective_chat.id
    est = contas.cadastro(chat)
    if est:
        return await cadastro_entrada(update, ctx, est, texto=texto, midia=audio, mime=mime)
    s = sessao(chat)
    if not s:
        return await precisa_papel(update)
    await ctx.bot.send_chat_action(chat, "typing")
    agora = rotina.agora(s.conn)
    contexto = json.dumps({"ultima_posicao": rotina.estado_posicao(s.conn, agora)["ultima"],
                           "hora": agora.strftime("%H:%M")}, ensure_ascii=False)
    try:
        dados = ia.relato_para_json(texto=texto, audio=audio, mime=mime or "audio/ogg", contexto=contexto)
    except ia.ForaDoRoteiro as e:
        return await update.message.reply_text(str(e))
    except Exception as e:
        log.exception("relato: %s", e)
        return await update.message.reply_text(ERRO_IA)
    feitos = rotina.salvar_relato(s.conn, dados, s.eu["id"], agora, origem="audio" if audio else "texto",
                                  texto_original=texto or "")
    await update.message.reply_text(mensagens.relato_registrado(s.eu, feitos, s.conn, agora), reply_markup=TECLADO)
    princ = rotina.principal(s.conn)
    for tipo, valor, nivel in feitos:
        if tipo == "observacao" and nivel == "urgente":
            await enviar(ctx, [c for c in contas.chats(s.banco, princ["id"]) if c != chat],
                         mensagens.urgente_para_principal(s.eu["nome"], valor))


async def voz(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    midia = update.message.voice or update.message.audio
    arq = await midia.get_file()
    dados = bytes(await arq.download_as_bytearray())
    await relato(update, ctx, audio=dados, mime=getattr(midia, "mime_type", None) or "audio/ogg")


async def foto_ou_documento(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    est = contas.cadastro(update.effective_chat.id)
    if not est:
        return await update.message.reply_text(
            "Por enquanto eu leio fotos e documentos no cadastro (receita, laudo) 📄 "
            "No dia a dia, me conta por áudio o que aconteceu 🙂")
    if update.message.photo:
        arq, mime = await update.message.photo[-1].get_file(), "image/jpeg"
    else:
        doc = update.message.document
        arq, mime = await doc.get_file(), doc.mime_type or "application/pdf"
    dados = bytes(await arq.download_as_bytearray())
    await cadastro_entrada(update, ctx, est, texto=update.message.caption, midia=dados, mime=mime)


async def texto(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    t = update.message.text.strip()
    rotas = {B_CHECKIN: cheguei, B_CHECKOUT: saindo, B_PASSAGEM: passagem, B_PAINEL: painel,
             B_AGENDA: agenda, B_RELATORIO: relatorio}
    if t in rotas and not contas.cadastro(update.effective_chat.id):
        return await rotas[t](update, ctx)
    if t == B_TROCAR:
        contas.encerrar_cadastro(update.effective_chat.id)
        return await update.message.reply_text("O que você quer fazer? 🙂", reply_markup=menu_inicial())
    await relato(update, ctx, texto=t)


# ---------- consulta: quem acompanha ----------
async def botoes_consulta(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    s = sessao(q.message.chat_id)
    if not s:
        return
    acao, comp_id, cuid_id = q.data.split(":")
    comp_id, cuid_id = int(comp_id), int(cuid_id)
    c = rotina.cuidador(s.conn, cuid_id)
    princ = rotina.principal(s.conn)
    comp = s.conn.execute("SELECT * FROM compromisso WHERE id=?", (comp_id,)).fetchone()
    dt = datetime.strptime(f"{comp['dia']} {comp['hora']}", FMT)
    if acao == "perg":
        destinos = contas.chats(s.banco, cuid_id)
        if not destinos:
            calendario.definir_acompanhante(s.conn, comp_id, cuid_id)
            return await q.edit_message_text(f"{c['nome']} ainda não entrou no Telegram da Nina. Marquei como acompanhante mesmo assim ✅")
        await q.edit_message_text(mensagens.pergunta_enviada(c["nome"]))
        botoes = InlineKeyboardMarkup([[InlineKeyboardButton("Posso levar 🚗", callback_data=f"sim:{comp_id}:{cuid_id}"),
                                        InlineKeyboardButton("Dessa vez não dá", callback_data=f"nao:{comp_id}:{cuid_id}")]])
        await enviar(ctx, destinos, mensagens.pergunta_acompanhante(c["nome"], princ["nome"], comp["tipo"], dt, s.p),
                     reply_markup=botoes)
    elif acao == "sim":
        calendario.definir_acompanhante(s.conn, comp_id, cuid_id)
        ev = next(e for e in calendario.eventos(s.conn, rotina.agora(s.conn), dias=30) if e["id"] == f"comp-{comp_id}")
        link = InlineKeyboardMarkup([[InlineKeyboardButton("📅 Adicionar ao Google Agenda", url=calendario.link_google(ev))]])
        await q.edit_message_text(mensagens.aceitou_para_ele(c["nome"], dt, s.p))
        await ctx.bot.send_message(q.message.chat_id, "Quer colocar na sua agenda?", reply_markup=link)
        await enviar(ctx, contas.chats(s.banco, princ["id"]), mensagens.aceitou_para_principal(c["nome"], dt, s.p),
                     reply_markup=link)
    elif acao == "nao":
        await q.edit_message_text(mensagens.recusou_para_ele(c["nome"]))
        await enviar(ctx, contas.chats(s.banco, princ["id"]), mensagens.recusou_para_principal(c["nome"], dt))


# ---------- verificação periódica: lembretes e avisos (todas as famílias) ----------
def ja_enviado(conn, chave):
    if conn.execute("SELECT 1 FROM aviso_enviado WHERE chave=?", (chave,)).fetchone():
        return True
    conn.execute("INSERT INTO aviso_enviado VALUES (?, datetime('now'))", (chave,)); conn.commit()
    return False


async def verificar_familia(ctx, banco):
    conn = contas.conectar_banco(banco)
    p = rotina.pessoa(conn)
    agora = rotina.agora(conn)
    pos = rotina.estado_posicao(conn, agora)
    turno = rotina.no_turno(conn, agora)
    quando = pos["quando"].strftime(FMT)
    por_nome = {c["nome"]: c["id"] for c in rotina.cuidadores(conn)}
    if turno and pos["status"] in ("agora", "atrasada") and not ja_enviado(conn, f"lembrete|{quando}|{turno['id']}"):
        await enviar(ctx, contas.chats(banco, turno["id"]), mensagens.lembrete_posicao(turno, pos, p))
    if agora.hour >= 18:
        amanha = (agora + timedelta(days=1)).date().isoformat()
        for comp in conn.execute("SELECT * FROM compromisso WHERE dia=? AND responsavel_id IS NOT NULL", (amanha,)):
            if not ja_enviado(conn, f"vespera|{comp['id']}|{comp['responsavel_id']}"):
                r = rotina.cuidador(conn, comp["responsavel_id"])
                dt = datetime.strptime(f"{comp['dia']} {comp['hora']}", FMT)
                await enviar(ctx, contas.chats(banco, r["id"]), mensagens.lembrete_vespera(r["nome"], comp["tipo"], dt, comp["local"], p))
    for a in rotina.avisos(conn, agora):
        norm = re.sub(r"\d+ min", "", a["texto"])
        chave = f"aviso|{a['para']}|{norm}|" + (quando if "posição" in a["texto"] else agora.date().isoformat())
        if ja_enviado(conn, chave):
            continue
        markup = teclado_pergunta(conn, a) if a.get("compromisso_id") else None
        await enviar(ctx, contas.chats(banco, por_nome.get(a["para"], -1)), mensagens.aviso(a), reply_markup=markup)


async def verificar(ctx: ContextTypes.DEFAULT_TYPE):
    for banco in contas.bancos_ativos():
        try:
            await verificar_familia(ctx, banco)
        except Exception as e:
            log.exception("verificar %s: %s", banco, e)


def main():
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("Defina TELEGRAM_BOT_TOKEN no .env (crie o bot no @BotFather).")
    contas.migrar_demo()
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler(["start", "quem"], start))
    app.add_handler(CommandHandler("ajuda", ajuda))
    app.add_handler(CommandHandler("cadastrar", cmd_cadastrar))
    app.add_handler(CommandHandler("turno", passagem))
    app.add_handler(CommandHandler("cheguei", cheguei))
    app.add_handler(CommandHandler("saindo", saindo))
    app.add_handler(CommandHandler("painel", painel))
    app.add_handler(CommandHandler("agenda", agenda))
    app.add_handler(CommandHandler("relatorio", relatorio))
    app.add_handler(CommandHandler("avancar", avancar))
    app.add_handler(CallbackQueryHandler(menu, pattern=r"^menu:"))
    app.add_handler(CallbackQueryHandler(escolher_papel, pattern=r"^papel:"))
    app.add_handler(CallbackQueryHandler(botoes_cadastro, pattern=r"^cad:"))
    app.add_handler(CallbackQueryHandler(botoes_checkout, pattern=r"^(rem|pos|fim)"))
    app.add_handler(CallbackQueryHandler(botoes_consulta, pattern=r"^(perg|sim|nao):"))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, voz))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, foto_ou_documento))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texto))
    app.job_queue.run_repeating(verificar, interval=20, first=5)
    log.info("Nina no Telegram: rodando (Ctrl+C para parar)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
