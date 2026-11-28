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
