"""O cérebro da Nina (o mesmo do Telegram e do navegador), sem internet: IA com respostas gravadas."""
from nina import conversa, ia

TEXTO_JOANA = ia.demo()["relatos"][0]["texto"]


def textos(envios, para=None):
    return [e["texto"] for e in envios if para is None or e["para"] == para]


def test_relato_da_joana_e_anotado(conn, gente):
    envios = conversa.entrada(conn, gente["Joana"], texto=TEXTO_JOANA)
    assert any(t.startswith("Anotei ✅") for t in textos(envios, gente["Joana"]["id"]))


def test_sem_chave_fora_do_roteiro_explica(conn, gente):
    envios = conversa.entrada(conn, gente["Pedro"], texto="me conta uma piada")
    assert "GEMINI_API_KEY" in envios[0]["texto"]


def test_perguntar_para_quem_esta_cuidando_e_repassar_resposta(conn, gente):
    claudia, joana = gente["Cláudia"], gente["Joana"]
    envios = conversa.acao(conn, claudia, f"ask:{joana['id']}")
    assert any("quer saber como a vó está" in t for t in textos(envios, joana["id"]))
    envios = conversa.entrada(conn, joana, texto=TEXTO_JOANA)
    assert any(t.startswith("💬 Joana respondeu") for t in textos(envios, claudia["id"]))


def test_consulta_pergunta_ao_pedro_e_confirma_com_a_claudia(conn, gente):
    claudia, pedro = gente["Cláudia"], gente["Pedro"]
    envios = conversa.acao(conn, claudia, f"perg:1:{pedro['id']}")
    pergunta = [e for e in envios if e["para"] == pedro["id"]][0]
    assert "se não der, tudo bem" in pergunta["texto"]
    envios = conversa.acao(conn, pedro, f"sim:1:{pedro['id']}")
    assert any("Boa notícia" in t for t in textos(envios, claudia["id"]))
    assert conn.execute("SELECT responsavel_id FROM compromisso WHERE id=1").fetchone()[0] == pedro["id"]


def test_saindo_pergunta_pendencias_e_fim_passa_para_o_proximo(conn, gente):
    joana, pedro = gente["Joana"], gente["Pedro"]
    envios = conversa.acao(conn, joana, "saindo")
    acoes = [b["cb"] for linha in envios[0]["botoes"] for b in linha]
    assert "fim" in acoes and any(a.startswith("rem:") for a in acoes)
    envios = conversa.acao(conn, joana, "fim")
    assert any("acabou de encerrar o turno" in t for t in textos(envios, pedro["id"]))


def test_avisos_nao_se_repetem(conn):
    primeira = conversa.verificar(conn, "teste")
    assert primeira and conversa.verificar(conn, "teste") == []


def test_protecao_bloqueia_mudanca_de_dose():
    assert conversa.proteger("Pode aumentar a dose da losartana para 100 mg.") == conversa.mensagens.SOBRE_DOSE
    assert conversa.proteger("Às 18h tem o remédio, junto com o jantar.").startswith("Às 18h")


def test_relatorio_vem_em_pdf(conn, gente):
    envio = conversa.acao(conn, gente["Cláudia"], "relatorio")[0]
    assert envio["doc"][0][:4] == b"%PDF"


def test_lembrete_volta_bem_depois_e_com_outro_texto(conn, gente):
    from datetime import datetime, time
    joana = gente["Joana"]["id"]
    hoje = conversa.rotina.agora(conn).date()
    conversa.rotina.definir_relogio(conn, "demo", datetime.combine(hoje, time(12, 20)))   # dentro do turno da Joana
    primeira = [e["texto"] for e in conversa.verificar(conn, "t2") if e["para"] == joana]
    assert any("Mudança de posição" in t for t in primeira)
    assert sum("posição" in t.lower() for t in primeira) == 1          # um assunto, uma mensagem
    assert conversa.verificar(conn, "t2") == []                        # logo depois: silêncio
    conversa.rotina.avancar_relogio(conn, 20)
    assert not [e for e in conversa.verificar(conn, "t2") if e["para"] == joana]   # 20 min depois: ainda não
    conversa.rotina.avancar_relogio(conn, 40)
    segunda = [e["texto"] for e in conversa.verificar(conn, "t2") if e["para"] == joana]
    assert segunda and segunda[0] not in primeira                      # 1h depois: volta, com outro jeito


def test_fala_da_nina_sem_emoji_nem_marcadores():
    from nina.voz import para_fala
    f = para_fala("Anotei ✅\n🔄 Posição: lado direito\n💧 Água: +600 ml\n\nObrigada, Joana 💛")
    assert "✅" not in f and "💛" not in f and "\n" not in f
    assert f.startswith("Anotei") and "Obrigada, Joana" in f


def test_quem_fala_por_audio_recebe_resposta_em_audio(conn, gente):
    envios = conversa.entrada(conn, gente["Joana"], audio=b"fake", mime="audio/ogg")
    assert [e for e in envios if e["eu"]][-1]["voz"] is True
