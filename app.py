"""Nina: quem cuida de quem cuida. Interface Streamlit (esqueleto funcional)."""
import json
from datetime import datetime, timedelta

import streamlit as st

from nina import calendario, ia, rotina
from nina.config import DIA_DEMO, HORA_INICIAL_DEMO
from nina.db import conectar
from nina.relatorio_pdf import gerar_pdf

st.set_page_config(page_title="Nina", page_icon="💛", layout="wide")
conn = conectar()

# ---------- estado da sessão ----------
if "agora" not in st.session_state:
    st.session_state.agora = datetime.combine(DIA_DEMO, datetime.strptime(HORA_INICIAL_DEMO, "%H:%M").time())
if "chat" not in st.session_state:
    st.session_state.chat = []   # [(quem, texto)]
agora = st.session_state.agora
cuidadores = rotina.cuidadores(conn)
pessoa = rotina.pessoa(conn)

# ---------- barra lateral ----------
with st.sidebar:
    st.title("nina")
    st.caption("quem cuida de quem cuida")
    nomes = [f"{c['nome']} ({c['descricao']})" for c in cuidadores]
    idx = st.selectbox("Você é", range(len(cuidadores)), format_func=lambda i: nomes[i], index=1)
    eu = cuidadores[idx]
    st.divider()
    st.subheader(f"🕑 {agora.strftime('%d/%m · %H:%M')}")
    c1, c2 = st.columns(2)
    if c1.button("+30 min"):
        st.session_state.agora += timedelta(minutes=30); st.rerun()
    if c2.button("+2 h"):
        st.session_state.agora += timedelta(hours=2); st.rerun()
    turno = rotina.no_turno(conn, agora)
    st.caption(f"No turno agora: **{turno['nome'] if turno else 'ninguém'}**")
    st.divider()
    modo = st.radio("Remédios", ["nina", "app"], index=0 if pessoa["modo_remedio"] == "nina" else 1,
                    format_func=lambda m: "Pela Nina (receita)" if m == "nina" else "App da família")
    if modo != pessoa["modo_remedio"]:
        conn.execute("UPDATE pessoa SET modo_remedio=?, app_remedio=? WHERE id=1",
                     (modo, "MyTherapy" if modo == "app" else None)); conn.commit(); st.rerun()

st.markdown(f"## {pessoa['nome']}, {pessoa['idade']}  \n{pessoa['condicoes']}")

aba_turno, aba_passagem, aba_agenda, aba_relatorio = st.tabs(
    ["Turno", "Passagem de turno", "Agenda", "Relatório médico"])

# ---------- aba turno: relato por voz + painel ----------
with aba_turno:
    esq, dir_ = st.columns([1, 1], gap="large")
    with esq:
        st.subheader(f"Conversa com a Nina ({eu['nome']})")
        for quem, txt in st.session_state.chat[-8:]:
            with st.chat_message("assistant" if quem == "Nina" else "user"):
                st.markdown(txt)
        audio = st.audio_input("Conte como foi (grave um áudio)")
        texto = st.chat_input("…ou escreva aqui")
        # st.audio_input mantém o mesmo áudio entre reruns: só processa áudio novo
        if audio is not None:
            h = hash(audio.getvalue())
            if st.session_state.get("ultimo_audio") == h:
                audio = None
            else:
                st.session_state.ultimo_audio = h
        if audio is not None or texto:
            ctx = json.dumps({"ultima_posicao": rotina.estado_posicao(conn, agora)["ultima"],
                              "hora": agora.strftime("%H:%M")}, ensure_ascii=False)
            with st.spinner("A Nina está ouvindo…"):
                try:
                    if audio is not None:
                        relato = ia.relato_para_json(audio=audio.getvalue(), mime="audio/wav", contexto=ctx)
                        st.session_state.chat.append((eu["nome"], "🎙️ (áudio)"))
                    else:
                        relato = ia.relato_para_json(texto=texto, contexto=ctx)
                        st.session_state.chat.append((eu["nome"], texto))
                    feitos = rotina.salvar_relato(conn, relato, eu["id"], agora,
                                                  origem="audio" if audio is not None else "texto",
                                                  texto_original=texto or "")
                    linhas = [f"- {t}: **{v}** {('· ' + d) if d else ''}" for t, v, d in feitos]
                    st.session_state.chat.append(("Nina", "Anotei ✅\n" + ("\n".join(linhas) or "_nada novo_")))
                    st.session_state.ultimo_relato = relato
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro na IA: {e}")
        if "ultimo_relato" in st.session_state:
            with st.expander("Por trás: o que a IA extraiu (JSON)"):
                st.json(st.session_state.ultimo_relato)

    with dir_:
        st.subheader("Painel do dia")
        pos = rotina.estado_posicao(conn, agora)
        cor = {"ok": "🟢", "agora": "🟡", "atrasada": "🔴", "pendente": "🟡"}[pos["status"]]
        st.markdown(f"### {cor} Posição\nÚltima: **{rotina.rotulo(pos['ultima'])}** às {pos.get('ultima_hora', '—')}  \n"
                    f"Próxima: **{rotina.rotulo(pos['proxima'])}** às **{pos['quando'].strftime('%H:%M')}**"
                    + (f" · atrasada {pos['atraso_min']} min" if pos["status"] == "atrasada" else ""))
        agua = rotina.estado_agua(conn, agora)
        st.markdown(f"### {'🟡' if agua['abaixo'] else '🟢'} Água · {agua['total']} ml de {agua['meta']} ml")
        st.progress(min(1.0, agua["total"] / agua["meta"]))
        refs = rotina.registros_do_dia(conn, agora, "refeicao")
        st.markdown("### Alimentação\n" + ("\n".join(f"- {r['detalhe']}: **{r['valor']}**" for r in refs) or "—"))
        rem = rotina.estado_remedios(conn, agora)
        st.markdown("### Remédios")
        if rem["modo"] == "app":
            st.info(f"Os horários e doses ficam no app **{rem['app']}**. Confira lá e confirme aqui quando der.")
        for r in rem["itens"]:
            ic = {"dado": "✅", "pendente": "⏳", "agora": "🟡", "atrasado": "🔴"}[r["status"]]
            st.markdown(f"{ic} {r['hora']} · {r['nome']} {r['dose']} · _{r['instrucao']}_")
        avs = rotina.avisos(conn, agora)
        if avs:
            st.markdown("### Avisos")
            for a in avs:
                (st.error if a["nivel"] == "urgente" else st.warning)(f"Para {a['para']}: {a['texto']}")

# ---------- aba passagem: lado a lado ----------
with aba_passagem:
    st.subheader(f"{agora.strftime('%d/%m · %H:%M')} · os mesmos fatos, cada um do seu jeito")
    estado = rotina.resumo_estado(conn, agora)
    estado["remedios"]["app"] = pessoa["app_remedio"]
    prof = next(c for c in cuidadores if c["papel"] == "profissional")
    fam = next(c for c in cuidadores if c["papel"] == "familia")
    if st.button("Gerar passagem de turno", type="primary"):
        with st.spinner("Escrevendo…"):
            try:
                st.session_state.pass_prof = ia.passagem(estado, "profissional", prof["nome"])
                st.session_state.pass_fam = ia.passagem(estado, "familia", fam["nome"])
            except Exception as e:
                st.error(f"Erro na IA: {e}")
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown(f"#### Para a {prof['nome']} · cuidadora profissional")
        st.info(st.session_state.get("pass_prof", "—"))
    with b:
        st.markdown(f"#### Para o {fam['nome']} · neto")
        st.success(st.session_state.get("pass_fam", "—"))

# ---------- aba agenda: consultas, escala e conexão com calendário ----------
with aba_agenda:
    st.subheader("Agenda do cuidado · próximos 7 dias")
    for a in rotina.alertas_agenda(conn, agora):
        st.warning(a["texto"])
        if a.get("sugestao"):
            sug = next(c for c in cuidadores if c["nome"] == a["sugestao"])
            if st.button(f"{sug['nome']} vai acompanhar", key=f"acomp-{a['compromisso_id']}"):
                calendario.definir_acompanhante(conn, a["compromisso_id"], sug["id"]); st.rerun()
    evs = calendario.eventos(conn, agora)
    for ev in [e for e in evs if e["tipo"] == "consulta"]:
        c1, c2 = st.columns([3, 1])
        c1.markdown(f"**{ev['inicio'].strftime('%d/%m %H:%M')}** · {ev['titulo']}  \n{ev['local']}")
        c2.link_button("Adicionar ao Google Agenda", calendario.link_google(ev))
    st.divider()
    so_meus = st.toggle(f"Só os turnos de {eu['nome']}", value=False)
    lista = [e for e in evs if e["tipo"] == "consulta" or not so_meus or e.get("cuidador_id") == eu["id"]]
    st.download_button("Baixar agenda (.ics): Google, iPhone ou Outlook", calendario.gerar_ics(lista),
                       file_name="cuidado_nina.ics", mime="text/calendar")
    with st.expander("Escala de turnos"):
        for e in [e for e in lista if e["tipo"] == "turno"]:
            dia_sem = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"][e["inicio"].weekday()]
            st.markdown(f"- {dia_sem} {e['inicio'].strftime('%d/%m %H:%M')}–{e['fim'].strftime('%H:%M')} · {e['titulo']}")

# ---------- aba relatório ----------
with aba_relatorio:
    st.subheader("Relatório para o médico · últimos 7 dias")
    if st.button("Gerar relatório"):
        with st.spinner("Organizando o histórico…"):
            try:
                st.session_state.relatorio = ia.relatorio_medico(rotina.historico(conn, agora))
            except Exception as e:
                st.error(f"Erro na IA: {e}")
    if "relatorio" in st.session_state:
        st.markdown(st.session_state.relatorio)
        st.download_button("Baixar PDF", gerar_pdf(f"Relatório - {pessoa['nome']}", st.session_state.relatorio),
                           file_name="relatorio_nina.pdf", mime="application/pdf")
