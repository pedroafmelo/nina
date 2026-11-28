"""Buracos achados no plano de testes (docs/plano-de-testes.md): falso alarme, dose dupla, convite, check-out esquecido, cadastro."""
from datetime import timedelta

import pytest

from nina import contas, conversa, rotina


# ---------- 1. alarme: palavra solta não basta, mas o que é grave continua urgente ----------
@pytest.mark.parametrize("texto", [
    "ela caiu da cama agora", "a vó caiu no banheiro", "levou um tombo na cozinha", "ela caiu",
    "tá com febre", "ela não para de tossir e tá com febre", "não sei se é febre mas tá quente",
    "tá sangrando o nariz", "engasgou com a sopa", "ela não acorda", "tá com falta de ar", "desmaiou na cadeira",
])
def test_grave_continua_urgente(texto):
    assert rotina.nivel_por_palavra(texto) == "urgente"


@pytest.mark.parametrize("texto", [
    "ela caiu no sono rapidinho depois do almoço", "hoje ela não teve febre, graças a Deus", "sem febre hoje",
    "a colher caiu no chão e sujou tudo", "fiz exame de sangue nela ontem, tudo certo", "não caiu nenhuma vez",
])
def test_sem_falso_alarme(texto):
    assert rotina.nivel_por_palavra(texto) is None


# ---------- 2. dose dupla: registra, mas avisa quem deu e a coordenadora ----------
def test_dose_repetida_avisa(conn, gente):
    agora = rotina.agora(conn)
    joana, pedro, claudia = gente["Joana"], gente["Pedro"], gente["Cláudia"]
    feitos = rotina.salvar_relato(conn, {"remedios_dados": ["metformina"]}, joana["id"], agora)
    assert feitos[0][2] == ""                                     # primeira dose: normal
    feitos = rotina.salvar_relato(conn, {"remedios_dados": ["Metformina 850mg"]}, pedro["id"], agora + timedelta(minutes=20))
    assert feitos[0][2].startswith("repetida")
    envios = conversa.acao(conn, pedro, "rem:Metformina:12:00")   # o botão do check-out também passa pela regra
    para_pedro = [e["texto"] for e in envios if e["para"] == pedro["id"]]
    para_claudia = [e["texto"] for e in envios if e["para"] == claudia["id"]]
    assert any("já tinha sido registrada" in t for t in para_pedro)
    assert any("das 12:00 dado" in t for t in para_pedro)
    assert any("dose dupla" in t.lower() for t in para_claudia)


def test_remedios_diferentes_com_nome_falado_nao_se_confundem(conn, gente):
    agora = rotina.agora(conn)
    rotina.salvar_relato(conn, {"remedios_dados": ["o da pressão"]}, gente["Joana"]["id"], agora)
    feitos = rotina.salvar_relato(conn, {"remedios_dados": ["o do coração"]}, gente["Joana"]["id"], agora)
    assert feitos[0][2] == ""


def test_horario_com_espaco_no_cadastro(conn, gente):
    conn.execute("UPDATE remedio SET horarios='12:00, 18:00' WHERE nome='Metformina'")
    agora = rotina.agora(conn)
    rotina.salvar_relato(conn, {"remedios_dados": ["metformina"]}, gente["Joana"]["id"], agora.replace(hour=12, minute=5))
    feitos = rotina.salvar_relato(conn, {"remedios_dados": ["metformina"]}, gente["Pedro"]["id"], agora.replace(hour=18, minute=0))
    assert feitos[0][2] == ""


def test_doses_em_horarios_diferentes_nao_sao_repetidas(conn, gente):
    agora = rotina.agora(conn)   # 13:50; a metformina é 12:00 e 18:00
    rotina.salvar_relato(conn, {"remedios_dados": ["metformina"]}, gente["Joana"]["id"], agora.replace(hour=12, minute=5))
    feitos = rotina.salvar_relato(conn, {"remedios_dados": ["metformina"]}, gente["Pedro"]["id"], agora.replace(hour=18, minute=0))
    assert feitos[0][2] == ""


# ---------- 3. convite vale uma vez ----------
def test_convite_vale_uma_vez(conn, gente):
    codigo = contas.criar_convite("demo", gente["Pedro"]["id"])
    assert contas.usar_convite(codigo, 111)
    assert contas.usar_convite(codigo, 111)        # a mesma pessoa pode abrir de novo
    assert contas.usar_convite(codigo, 222) is None  # link encaminhado não entra


# ---------- 4. check-out esquecido não prende a Joana ----------
def test_checkout_esquecido_nao_prende_quem_saiu(conn, gente):
    agora = rotina.agora(conn)   # 13:50; Joana até 14:00, Pedro das 14:00 às 19:00
    rotina.checkin(conn, gente["Joana"]["id"], agora)
    assert rotina.com_ela_agora(conn, agora + timedelta(minutes=30))["nome"] == "Joana"   # ainda na tolerância
    assert rotina.com_ela_agora(conn, agora + timedelta(minutes=100))["nome"] == "Pedro"


# ---------- 5. cadastro em andamento: teclado não vira dado ----------
def test_teclado_no_meio_do_cadastro():
    import bot
    assert bot.bloqueio_cadastro({"etapa": "equipe"}, "✅ Cheguei")
    assert bot.bloqueio_cadastro({"etapa": "equipe"}, "Eu fico de manhã") is None
    assert bot.bloqueio_cadastro(None, "✅ Cheguei") is None


# ---------- 6. aviso para quem ainda não entrou não se perde ----------
def test_aviso_espera_a_pessoa_entrar(conn, gente):
    claudia = gente["Cláudia"]["id"]
    sem_claudia = conversa.verificar(conn, "t3", tem_aparelho=lambda cid: cid != claudia)
    assert not [e for e in sem_claudia if e["para"] == claudia]
    com_claudia = [e["texto"] for e in conversa.verificar(conn, "t3", tem_aparelho=lambda cid: True) if e["para"] == claudia]
    assert len(com_claudia) == 3   # posição atrasada, metformina e consulta sem carro


# ---------- 7. textos dos avisos ----------
def test_textos_dos_avisos_da_claudia(conn, gente):
    textos = [e["texto"] for e in conversa.verificar(conn, "t4") if e["para"] == gente["Cláudia"]["id"]]
    assert any("Metformina" in t and "confirmada" in t for t in textos)
    assert not any(t.startswith("🚨") for t in textos)            # 🚨 só para emergência de verdade
    agua = [e["texto"] for e in conversa.verificar(conn, "t5") if "Água" in e["texto"]]
    assert agua and "734" not in agua[0] and "1500" in agua[0].replace(".", "")


# ---------- 8. feedback do teste no celular ----------
def _ia_responde(monkeypatch, resposta):
    from nina import ia
    monkeypatch.setattr(ia, "conversar", lambda *a, **k: resposta)


def test_ia_alarmando_caiu_no_sono_nao_vira_emergencia(conn, gente, monkeypatch):
    _ia_responde(monkeypatch, {"tipo": "emergencia", "resumo_fala": "Ela caiu no sono rapidinho depois do almoço",
                               "resposta": "Ligue 192!", "registro": {"observacoes": [{"texto": "caiu no sono", "nivel": "urgente"}]}})
    envios = conversa.entrada(conn, gente["Joana"], audio=b"x")
    assert not any("192" in e["texto"] for e in envios)
    assert not [e for e in envios if e["para"] == gente["Cláudia"]["id"]]
    assert any(e["texto"].startswith("Anotei") for e in envios)


def test_registro_com_pergunta_do_que_faltou(conn, gente, monkeypatch):
    _ia_responde(monkeypatch, {"tipo": "registro", "resumo_fala": "Virei ela e dei água",
                               "resposta": "Virou para qual lado?", "registro": {"agua_ml": 200}})
    textos = [e["texto"] for e in conversa.entrada(conn, gente["Joana"], texto="virei ela e dei um copo d'água")]
    assert any(t.startswith("Anotei") for t in textos) and "Virou para qual lado?" in textos


def test_familia_nova_nao_recebe_aviso_de_agua_logo_no_comeco(conn):
    cedo = rotina.agora(conn).replace(hour=6, minute=20)   # meta proporcional ainda minúscula
    assert not rotina.estado_agua(conn, cedo)["abaixo"]
