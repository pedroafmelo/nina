"""Regras fixas: o que é crítico não depende da IA."""
from datetime import timedelta

from nina import rotina

JOANA_RELATO = {"posicao": "direito", "posicao_hora": "12:00", "agua_ml": 600, "refeicao": "metade",
                "refeicao_qual": "almoço", "remedios_dados": ["metformina"],
                "observacoes": [{"texto": "Pele avermelhada", "nivel": "atencao"}]}


def test_antes_do_relato_tudo_atrasado(conn):
    agora = rotina.agora(conn)
    assert agora.strftime("%H:%M") == "13:50"
    pos = rotina.estado_posicao(conn, agora)
    assert pos["status"] == "atrasada" and pos["proxima"] == "direito"
    assert rotina.estado_agua(conn, agora)["abaixo"]
    meio_dia = [r for r in rotina.estado_remedios(conn, agora)["itens"] if r["hora"] == "12:00"][0]
    assert meio_dia["status"] == "atrasado"


def test_relato_resolve_pendencias(conn, gente):
    agora = rotina.agora(conn)
    rotina.salvar_relato(conn, JOANA_RELATO, gente["Joana"]["id"], agora)
    pos = rotina.estado_posicao(conn, agora)
    assert pos["ultima"] == "direito" and pos["proxima"] == "esquerdo"
    assert pos["quando"].strftime("%H:%M") == "14:00"
    assert not rotina.estado_agua(conn, agora)["abaixo"]
    assert rotina.pendencias_turno(conn, agora) == []


def test_atraso_escala_para_a_principal(conn, gente):
    agora = rotina.agora(conn)
    rotina.salvar_relato(conn, JOANA_RELATO, gente["Joana"]["id"], agora)
    depois = agora + timedelta(hours=2)
    urgentes = [a for a in rotina.avisos(conn, depois) if a["nivel"] == "urgente"]
    assert any(a["para"] == "Cláudia" and "posição" in a["texto"] for a in urgentes)


def test_palavra_de_alerta_vira_urgente_mesmo_sem_ia(conn, gente):
    feitos = rotina.salvar_relato(conn, {"observacoes": []}, gente["Pedro"]["id"], rotina.agora(conn),
                                  texto_original="ela caiu da cama")
    assert ("observacao", "ela caiu da cama", "urgente") in feitos


def test_consulta_sem_carro_sugere_quem_tem_carro_e_nao_a_principal(conn):
    alertas = rotina.alertas_agenda(conn, rotina.agora(conn))
    assert len(alertas) == 1 and alertas[0]["sugestao"] == "Pedro"


def test_remedio_pelo_app_da_familia_nao_gera_horarios(conn):
    conn.execute("UPDATE pessoa SET modo_remedio='app', app_remedio='MyTherapy' WHERE id=1")
    rem = rotina.estado_remedios(conn, rotina.agora(conn))
    assert rem["modo"] == "app" and rem["itens"] == []


def test_checkin_e_proximo_turno(conn, gente):
    agora = rotina.agora(conn)
    _, novo = rotina.checkin(conn, gente["Joana"]["id"], agora)
    _, de_novo = rotina.checkin(conn, gente["Joana"]["id"], agora)
    assert novo and not de_novo
    assert rotina.proximo_turno(conn, agora, exceto_id=gente["Joana"]["id"])["nome"] == "Pedro"


def test_quem_nao_e_acamado_nao_tem_rodizio_de_posicao(conn):
    conn.execute("UPDATE pessoa SET intervalo_posicao_min=0 WHERE id=1")
    agora = rotina.agora(conn)
    assert rotina.estado_posicao(conn, agora)["status"] == "desligado"
    assert not any("posição" in a["texto"] for a in rotina.avisos(conn, agora))
