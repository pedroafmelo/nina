"""Nina no navegador: teste da conexão com o Gemini, sem Telegram (com cara de Telegram).
É a mesma Nina (nina/conversa.py): mesmas respostas, mesmos avisos. A experiência completa é no Telegram (make bot)."""
import base64
import html
import json
from datetime import datetime
from pathlib import Path

import streamlit as st

import asyncio

from nina import contas, conversa, ia, mensagens, rotina, seed, voz
from nina.config import HORA_INICIAL_DEMO, TELEGRAM_BOT_TOKEN

st.set_page_config(page_title="Nina · quem cuida de quem cuida", page_icon="assets/nina-icone.png", layout="centered")
ICONE = "data:image/png;base64," + base64.b64encode(Path("assets/nina-icone.png").read_bytes()).decode()

st.markdown(f"""
<style>
  .stApp {{ background: #e7edf3; }}
  .block-container {{ max-width: 760px; padding-top: 3.2rem; }}
  .tg-aviso {{ background:#fff7ec; border:1px solid #f3d3b5; border-radius:14px; padding:12px 16px; margin-bottom:12px;
              font-size:0.92rem; color:#5a4636; }}
  .tg-aviso b {{ color:#b8553f; }}
  .tg-topo {{ display:flex; align-items:center; gap:12px; background:#fff; border-radius:14px 14px 0 0; padding:10px 14px;
             border-bottom:1px solid #e3e3e3; }}
  .tg-topo img {{ width:42px; height:42px; border-radius:50%; background:#fff8f0; }}
  .tg-topo .n {{ font-weight:700; font-size:1.05rem; color:#222; }}
  .tg-topo .s {{ font-size:0.8rem; color:#7b8a97; }}
  .st-key-chat {{ background:linear-gradient(160deg,#d9e6ee,#cadccf); padding:14px 12px; border-radius:0 0 14px 14px; }}
  .lin {{ display:flex; margin:6px 0; }}
  .lin.eu {{ justify-content:flex-end; }}
  .bolha {{ max-width:82%; padding:8px 12px 6px; border-radius:14px; font-size:0.95rem; line-height:1.38; color:#1f2a33;
           box-shadow:0 1px 1px rgba(0,0,0,.08); white-space:normal; }}
  .nina .bolha {{ background:#fff; border-bottom-left-radius:4px; }}
  .eu .bolha {{ background:#e3f7d3; border-bottom-right-radius:4px; }}
  .hora {{ font-size:0.7rem; color:#8aa0ad; text-align:right; margin-top:2px; }}
  div[data-testid="stButton"] button {{ border-radius:10px; }}
</style>""", unsafe_allow_html=True)

# ---------- família e pessoa ----------
opcoes = [("demo", "Exemplo · Dona Maria")] + [(b, f"Família · {n}") for b, n in contas.familias()]
with st.sidebar:
    st.image("assets/nina-logo.png")
    i_fam = st.selectbox("Família", range(len(opcoes)), format_func=lambda i: opcoes[i][1])
banco = opcoes[i_fam][0]
conn = contas.conectar_banco(banco)
cuidadores = rotina.cuidadores(conn)
p = rotina.pessoa(conn)

with st.sidebar:
    idx = st.radio("Você é", range(len(cuidadores)), index=min(1, len(cuidadores) - 1),
                   format_func=lambda i: f"{cuidadores[i]['nome']} · {cuidadores[i]['descricao']}")
    eu = cuidadores[idx]
    if rotina.modo_relogio(conn) == "demo":
        st.divider()
        st.caption(f"🕑 Relógio do exemplo: **{rotina.agora(conn).strftime('%d/%m %H:%M')}**")
        c1, c2 = st.columns(2)
        if c1.button("+30 min", use_container_width=True):
            rotina.avancar_relogio(conn, 30); st.rerun()
        if c2.button("+2 h", use_container_width=True):
            rotina.avancar_relogio(conn, 120); st.rerun()
        if st.button("↺ Recomeçar o exemplo", use_container_width=True):
            seed.main(); st.rerun()
        st.caption("Troque o **Você é** para ver o que chega no celular de cada pessoa.")


# ---------- histórico do chat (tabela mensagem) ----------
def guardar(envios):
    agora = rotina.agora(conn).strftime("%H:%M")
    for e in envios:
        if e.get("voz") and not e["doc"]:   # resposta em áudio, como no Telegram
            fala = asyncio.run(voz.sintetizar(e["texto"]))
            if fala:
                e = {**e, "doc": (fala, "nina.mp3")}
        conn.execute("INSERT INTO mensagem (ts, cuidador_id, autor, texto, botoes, doc, doc_nome) VALUES (?,?,?,?,?,?,?)",
                     (agora, e["para"], "nina", e["texto"], json.dumps(e["botoes"], ensure_ascii=False),
                      e["doc"][0] if e["doc"] else None, e["doc"][1] if e["doc"] else None))
    conn.commit()


def eu_disse(texto):
    conn.execute("INSERT INTO mensagem (ts, cuidador_id, autor, texto, botoes) VALUES (?,?,?,?,'[]')",
                 (rotina.agora(conn).strftime("%H:%M"), eu["id"], "eu", texto))
    conn.commit()


def processar(envios):
    guardar(envios)
    guardar(conversa.verificar(conn, "web"))
    st.rerun()


if not conn.execute("SELECT 1 FROM mensagem WHERE cuidador_id=?", (eu["id"],)).fetchone():
    guardar([conversa.envio(eu["id"], mensagens.boas_vindas(eu, p))])
guardar(conversa.verificar(conn, "web"))

# ---------- aviso: a Nina de verdade é no Telegram ----------
tem_ia = ia.modo() == "ao_vivo"
st.markdown(
    "<div class='tg-aviso'>🧪 <b>Teste da Nina no navegador</b>: confere a conexão com o Gemini sem precisar de Telegram. "
    "É a mesma Nina, com as mesmas respostas.<br>📱 <b>Para usar de verdade, use o Telegram:</b> "
    "coloque <code>GEMINI_API_KEY</code> e <code>TELEGRAM_BOT_TOKEN</code> no <code>.env</code> e rode <code>make bot</code>. "
    "Aí cada pessoa usa no próprio celular, com áudio e avisos de verdade."
    + ("" if tem_ia else "<br>⚠️ <b>Sem GEMINI_API_KEY:</b> a Nina usa respostas gravadas do roteiro.")
    + ("" if TELEGRAM_BOT_TOKEN else "") + "</div>", unsafe_allow_html=True)

st.markdown(f"<div class='tg-topo'><img src='{ICONE}'><div><div class='n'>Nina</div>"
            f"<div class='s'>bot · quem cuida de quem cuida · você é {html.escape(eu['nome'])}</div></div></div>",
            unsafe_allow_html=True)

# ---------- conversa ----------
msgs = [dict(r) for r in conn.execute("SELECT * FROM mensagem WHERE cuidador_id=? ORDER BY id DESC LIMIT 14",
                                      (eu["id"],))][::-1]
with st.container(key="chat"):
    for m in msgs:
        lado = "eu" if m["autor"] == "eu" else "nina"
        corpo = html.escape(m["texto"] or "").replace("\n", "<br>")
        st.markdown(f"<div class='lin {lado}'><div class='bolha'>{corpo}<div class='hora'>{m['ts']}</div></div></div>",
                    unsafe_allow_html=True)
        if m["doc"] and (m["doc_nome"] or "").endswith(".mp3"):
            st.audio(m["doc"], format="audio/mp3")
        elif m["doc"]:
            st.download_button(f"📄 {m['doc_nome']}", m["doc"], file_name=m["doc_nome"], mime="application/pdf",
                               key=f"doc{m['id']}")
        if not m["usado"]:
            for linha in json.loads(m["botoes"] or "[]"):
                cols = st.columns(len(linha))
                for col, b in zip(cols, linha):
                    if "url" in b:
                        col.link_button(b["t"], b["url"], use_container_width=True)
                    elif col.button(b["t"], key=f"b{m['id']}{b['cb']}", use_container_width=True):
                        conn.execute("UPDATE mensagem SET usado=1 WHERE id=?", (m["id"],)); conn.commit()
                        eu_disse(b["t"])
                        with st.spinner("A Nina está pensando…"):
                            processar(conversa.acao(conn, eu, b["cb"]))

# ---------- botões fixos (os mesmos do teclado do Telegram) ----------
cols = st.columns(5)
for col, (acao_, rotulo) in zip(cols, conversa.BOTOES.items()):
    if col.button(rotulo, use_container_width=True, key=f"fixo-{acao_}"):
        eu_disse(rotulo)
        with st.spinner("A Nina está pensando…"):
            processar(conversa.acao(conn, eu, acao_))

audio = st.audio_input("🎙️ Mande um áudio para a Nina")
if audio is not None:
    h = hash(audio.getvalue())
    if st.session_state.get("ultimo_audio") != h:
        st.session_state.ultimo_audio = h
        eu_disse("🎙️ áudio")
        with st.spinner("A Nina está ouvindo…"):
            processar(conversa.entrada(conn, eu, audio=audio.getvalue(), mime="audio/wav"))

if banco == "demo":
    with st.expander("Sem ideia do que falar? Exemplos do roteiro"):
        for r in ia.demo()["relatos"]:
            if st.button(r["texto"], key=f"ex-{r['id']}"):
                eu_disse(r["texto"])
                with st.spinner("A Nina está pensando…"):
                    processar(conversa.entrada(conn, eu, texto=r["texto"]))

texto = st.chat_input(f"Escreva para a Nina como {eu['nome']}…")
if texto:
    eu_disse(texto)
    with st.spinner("A Nina está pensando…"):
        processar(conversa.entrada(conn, eu, texto=texto))
