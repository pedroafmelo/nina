"""Nina no Telegram. Rodar: make bot (precisa de TELEGRAM_BOT_TOKEN e GEMINI_API_KEY no .env).
Este arquivo só conversa com o Telegram: o que a Nina entende e responde está em nina/conversa.py."""
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler,
                          filters)

from nina import cadastro, contas, conversa, ia, mensagens, rotina, voz
from nina.config import TELEGRAM_BOT_TOKEN

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("nina.bot")

B = conversa.BOTOES
B_TROCAR = "🔄 Trocar"
TECLADO = ReplyKeyboardMarkup([[B["cheguei"], B["saindo"]], [B["como"], B["agenda"]], [B["relatorio"], B_TROCAR]],
                              resize_keyboard=True)
ACAO_POR_BOTAO = {v: k for k, v in B.items()}


def bloqueio_cadastro(est, texto):
    """No meio do cadastro, os botões do teclado não viram dado do cadastro."""
    if est and texto in ACAO_POR_BOTAO:
        return "Estamos no meio do cadastro 🙂 Me responde a última pergunta, ou toque em 🔄 Trocar para sair."
    return None


# ---------- quem é quem ----------
def sessao(chat_id):
    v = contas.vinculo(chat_id)
    if not v:
        return None
    try:
        conn = contas.conectar_banco(v["banco"])
        r = conn.execute("SELECT * FROM cuidador WHERE id=?", (v["cuidador_id"],)).fetchone()
    except Exception:
        return None
    return (v["banco"], conn, dict(r)) if r else None


def markup(botoes):
    if not botoes:
        return None
    return InlineKeyboardMarkup([[InlineKeyboardButton(b["t"], url=b["url"]) if "url" in b
                                  else InlineKeyboardButton(b["t"], callback_data=b["cb"]) for b in linha]
                                 for linha in botoes])


async def despachar(ctx, banco, chat_origem, envios):
    """Manda cada envio: resposta para quem falou vai só para o aparelho de origem; o resto, para todos os aparelhos da pessoa."""
    for e in envios:
        destinos = [chat_origem] if e["eu"] and chat_origem else contas.chats(banco, e["para"])
        kw = {"reply_markup": markup(e["botoes"]) or (TECLADO if e["eu"] else None)}
        for cid in destinos:
            try:
                if e["doc"]:
                    await ctx.bot.send_document(cid, document=e["doc"][0], filename=e["doc"][1], caption=e["texto"])
                else:
                    await ctx.bot.send_message(cid, e["texto"], disable_web_page_preview=True, **kw)
                    if e.get("voz"):   # falou por áudio? a Nina responde em áudio também
                        await ctx.bot.send_chat_action(cid, "record_voice")
                        fala = await voz.sintetizar(e["texto"])
                        if fala:
                            await ctx.bot.send_voice(cid, voice=fala, filename="nina.mp3")
            except Exception as ex:
                log.warning("falha ao enviar para %s: %s", cid, ex)


def menu_inicial():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👀 Testar com um exemplo (Dona Maria)", callback_data="menu:demo")],
        [InlineKeyboardButton("✨ Cadastrar minha família do zero", callback_data="menu:novo")],
    ])


async def precisa_papel(update: Update):
    await update.effective_message.reply_text("Antes, me diz como você quer usar a Nina 🙂", reply_markup=menu_inicial())


# ---------- início, demonstração e convites ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat.id
    if ctx.args:   # link de convite: t.me/<bot>?start=<codigo>
        if contas.usar_convite(ctx.args[0], chat, update.effective_user.first_name):
            banco, conn, eu = sessao(chat)
            await update.message.reply_text(mensagens.boas_vindas(eu, rotina.pessoa(conn)), reply_markup=TECLADO)
            princ = rotina.principal(conn)
            if princ["id"] != eu["id"]:
                await despachar(ctx, banco, None, [conversa.envio(princ["id"], f"💛 {eu['nome']} entrou na Nina pelo seu convite.")])
            return
        await update.message.reply_text("Esse convite não funcionou 😕 Peça um novo link para quem te convidou.")
    contas.encerrar_cadastro(chat)
    await update.message.reply_text(
        "Oi! Eu sou a Nina 💛 Ajudo a organizar o cuidado de quem a gente ama, entre todo mundo que cuida.\n\n"
        "Você quer testar com um exemplo pronto, ou cadastrar a sua família?", reply_markup=menu_inicial())


async def menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "menu:demo":
        conn = contas.conectar_banco("demo")
        papeis = InlineKeyboardMarkup([[InlineKeyboardButton(f"{c['nome']} · {c['descricao']}", callback_data=f"papel:demo:{c['id']}")]
                                       for c in rotina.cuidadores(conn)])
        await q.edit_message_text("Exemplo: a Dona Maria, 84 anos, acamada, cuidada pela filha Cláudia, "
                                  "pela cuidadora Joana e pelo neto Pedro.\n\nQuem você quer ser?", reply_markup=papeis)
    else:
        await q.edit_message_reply_markup(None)
        contas.salvar_cadastro(q.message.chat_id, "pessoa", {})
        await ctx.bot.send_message(q.message.chat_id, mensagens.CAD_PERGUNTA["pessoa"])


async def escolher_papel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    _, banco, cid = q.data.split(":")
    contas.vincular(q.message.chat_id, banco, int(cid), q.from_user.first_name if q.from_user else None)
    _, conn, eu = sessao(q.message.chat_id)
    await q.edit_message_text(f"Combinado: aqui você é {eu['nome']} ({eu['descricao']}).")
    await ctx.bot.send_message(q.message.chat_id, mensagens.boas_vindas(eu, rotina.pessoa(conn)), reply_markup=TECLADO)


async def ajuda(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(mensagens.AJUDA, reply_markup=TECLADO)


async def avancar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """/avancar 120 -> adianta o relógio da demonstração."""
    s = sessao(update.effective_chat.id)
    if not s:
        return await precisa_papel(update)
    if rotina.modo_relogio(s[1]) != "demo":
        return await update.message.reply_text("Aqui o relógio é a hora real 🙂 (/avancar só funciona no exemplo)")
    minutos = int(ctx.args[0]) if ctx.args and ctx.args[0].lstrip("-").isdigit() else 30
    rotina.avancar_relogio(s[1], minutos)
    await update.message.reply_text(f"🕑 Relógio do exemplo: {rotina.agora(s[1]).strftime('%d/%m %H:%M')}")
    await verificar(ctx)


# ---------- cadastro do zero, por conversa ----------
CONFIRMA = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Está certo", callback_data="cad:ok"),
                                  InlineKeyboardButton("✏️ Corrigir", callback_data="cad:corrigir")]])
RESUMO = {"pessoa": mensagens.resumo_pessoa, "equipe": mensagens.resumo_equipe,
          "remedios": mensagens.resumo_remedios, "rotina": mensagens.resumo_rotina}


async def cmd_cadastrar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    contas.salvar_cadastro(update.effective_chat.id, "pessoa", {})
    await update.message.reply_text(mensagens.CAD_PERGUNTA["pessoa"])


async def cadastro_entrada(update: Update, ctx, est, texto=None, midia=None, mime=None):
    chat = update.effective_chat.id
    etapa = est["etapa"].replace("_confirmar", "")
    if etapa == "quem_sou":
        return await update.message.reply_text("Toque no seu nome aqui em cima 🙂")
    await ctx.bot.send_chat_action(chat, "typing")
    try:
        d = ia.extrair_cadastro(etapa, texto=texto, midia=midia, mime=mime,
                                contexto=(f"Quem está falando: {update.effective_user.first_name}. " if update.effective_user else "")
                                + str({k: v for k, v in est["dados"].items() if k != etapa})[:1500])
    except ia.ForaDoRoteiro as e:
        return await update.message.reply_text(str(e))
    except Exception as e:
        log.exception("cadastro: %s", e)
        return await update.message.reply_text(conversa.ERRO)
    if etapa == "rotina":   # ajuste parcial: mantém o que não foi dito
        d = {**est["dados"].get("rotina", {}), **{k: v for k, v in d.items() if v is not None}}
    est["dados"][etapa] = d
    contas.salvar_cadastro(chat, f"{etapa}_confirmar", est["dados"])
    await update.message.reply_text(RESUMO[etapa](d), reply_markup=CONFIRMA)


async def botoes_cadastro(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    chat = q.message.chat_id
    est = contas.cadastro(chat)
    await q.edit_message_reply_markup(None)
    if not est:
        return
    if q.data == "cad:sair":
        contas.encerrar_cadastro(chat)
        return await ctx.bot.send_message(chat, "Cadastro cancelado. O que você quer fazer? 🙂", reply_markup=menu_inicial())
    if q.data == "cad:seguir":
        return await ctx.bot.send_message(chat, "Combinado, seguimos de onde paramos 🙂")
    etapa, dados = est["etapa"].replace("_confirmar", ""), est["dados"]
    if q.data == "cad:corrigir":
        contas.salvar_cadastro(chat, etapa, dados)
        return await ctx.bot.send_message(chat, "Sem problema! Me manda de novo, do seu jeito 🙂")
    if q.data.startswith("cad:eu:"):
        dados["criador_idx"] = int(q.data.split(":")[2])
        contas.salvar_cadastro(chat, "remedios", dados)
        return await ctx.bot.send_message(chat, mensagens.CAD_PERGUNTA["remedios"])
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
        await ctx.bot.send_message(chat, mensagens.resumo_rotina(dados["rotina"]), reply_markup=CONFIRMA)
    elif etapa == "rotina":
        try:
            _, convites = cadastro.criar_familia(dados, dados.get("criador_idx", -1), chat,
                                                 q.from_user.first_name if q.from_user else None)
        except Exception as e:
            log.exception("criar família: %s", e)
            return await ctx.bot.send_message(chat, conversa.ERRO)
        contas.encerrar_cadastro(chat)
        await ctx.bot.send_message(chat, mensagens.cadastro_pronto(dados["pessoa"]["nome"], convites, ctx.bot.username),
                                   reply_markup=TECLADO, disable_web_page_preview=True)


# ---------- dia a dia: tudo passa pelo cérebro da Nina (nina/conversa.py) ----------
async def falar(update: Update, ctx, texto=None, audio=None, mime=None):
    chat = update.effective_chat.id
    est = contas.cadastro(chat)
    if est:
        aviso = bloqueio_cadastro(est, texto)
        if aviso:
            return await update.effective_message.reply_text(aviso)
        return await cadastro_entrada(update, ctx, est, texto=texto, midia=audio, mime=mime)
    s = sessao(chat)
    if not s:
        return await precisa_papel(update)
    banco, conn, eu = s
    await ctx.bot.send_chat_action(chat, "typing")
    acao = ACAO_POR_BOTAO.get(texto or "")
    envios = conversa.acao(conn, eu, acao) if acao else conversa.entrada(conn, eu, texto=texto, audio=audio, mime=mime)
    await despachar(ctx, banco, chat, envios)


async def texto(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    t = update.message.text.strip()
    if t == B_TROCAR:
        if contas.cadastro(update.effective_chat.id):   # não joga fora o cadastro sem perguntar
            return await update.message.reply_text(
                "Você está no meio do cadastro. Quer sair e perder o que já foi preenchido?",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Sair do cadastro", callback_data="cad:sair"),
                                                    InlineKeyboardButton("Continuar", callback_data="cad:seguir")]]))
        return await update.message.reply_text("O que você quer fazer? 🙂", reply_markup=menu_inicial())
    await falar(update, ctx, texto=t)


async def voz(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    midia = update.message.voice or update.message.audio
    dados = bytes(await (await midia.get_file()).download_as_bytearray())
    await falar(update, ctx, audio=dados, mime=getattr(midia, "mime_type", None) or "audio/ogg")


async def foto_ou_documento(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    est = contas.cadastro(update.effective_chat.id)
    if not est:
        return await update.message.reply_text("Fotos e documentos eu leio no cadastro (receita, laudo) 📄 "
                                               "No dia a dia, me conta por áudio o que aconteceu 🙂")
    if update.message.photo:
        arq, mime = await update.message.photo[-1].get_file(), "image/jpeg"
    else:
        arq, mime = await update.message.document.get_file(), update.message.document.mime_type or "application/pdf"
    dados = bytes(await arq.download_as_bytearray())
    await cadastro_entrada(update, ctx, est, texto=update.message.caption, midia=dados, mime=mime)


async def comando(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """/cheguei, /saindo, /como, /agenda, /relatorio"""
    nome = update.message.text.split()[0].lstrip("/").split("@")[0]
    nome = {"turno": "como", "painel": "como"}.get(nome, nome)
    await falar(update, ctx, texto=B.get(nome))


async def botao(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    s = sessao(q.message.chat_id)
    if not s:
        return
    try:
        await q.edit_message_reply_markup(None)   # botão usado some, para não clicar duas vezes
    except Exception:
        pass
    banco, conn, eu = s
    await despachar(ctx, banco, q.message.chat_id, conversa.acao(conn, eu, q.data))


async def verificar(ctx: ContextTypes.DEFAULT_TYPE):
    for banco in contas.bancos_ativos():
        try:
            envios = conversa.verificar(contas.conectar_banco(banco), "telegram",
                                        tem_aparelho=lambda cid, b=banco: bool(contas.chats(b, cid)))
            await despachar(ctx, banco, None, envios)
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
    app.add_handler(CommandHandler("avancar", avancar))
    app.add_handler(CommandHandler(["cheguei", "saindo", "como", "turno", "painel", "agenda", "relatorio"], comando))
    app.add_handler(CallbackQueryHandler(menu, pattern=r"^menu:"))
    app.add_handler(CallbackQueryHandler(escolher_papel, pattern=r"^papel:"))
    app.add_handler(CallbackQueryHandler(botoes_cadastro, pattern=r"^cad:"))
    app.add_handler(CallbackQueryHandler(botao))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, voz))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, foto_ou_documento))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texto))
    app.job_queue.run_repeating(verificar, interval=20, first=5)
    log.info("Nina no Telegram: rodando (Ctrl+C para parar)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
