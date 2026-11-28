"""Cadastro do zero, agenda (.ics e Google) e leitura da resposta do Gemini (simulado, sem internet)."""
import json
from types import SimpleNamespace

from nina import cadastro, calendario, contas, ia, mensagens, rotina

DADOS = {
    "pessoa": {"nome": "José Ribeiro", "apelido": "o Seu Zé", "genero": "m", "idade": 79,
               "condicoes": "AVC · pressão alta", "acamado": True, "alergias": "dipirona"},
    "equipe": {"cuidadores": [
        {"nome": "Ana", "papel": "familia", "descricao": "filha", "tem_carro": True, "dias": [], "inicio": "19:00", "fim": "23:00"},
        {"nome": "Rosa", "papel": "profissional", "descricao": "cuidadora", "tem_carro": False,
         "dias": ["seg", "ter", "qua", "qui", "sex"], "inicio": "07:00", "fim": "15:00"}]},
    "remedios": {"usa_app": False, "nome_app": None,
                 "remedios": [{"nome": "Enalapril", "dose": "10 mg", "horarios": ["08:00", "20:00"], "instrucao": ""}]},
    "rotina": {"intervalo_posicao_min": 180, "meta_agua_ml": 2000},
}


def test_cadastro_do_zero_cria_familia_e_convites():
    banco, convites = cadastro.criar_familia(DADOS, 0, 123, "Ana")
    conn = contas.conectar_banco(banco)
    p = rotina.pessoa(conn)
    assert p["apelido"] == "o Seu Zé" and p["intervalo_posicao_min"] == 180 and "dipirona" in p["condicoes"]
    assert rotina.principal(conn)["nome"] == "Ana"
    assert [n for n, _ in convites] == ["Rosa"]
    assert contas.usar_convite(convites[0][1], 456)[0] == banco
    # textos no masculino e com o jeito de chamar da família
    assert "Hora de virar o Seu Zé" in mensagens.lembrete_posicao(
        rotina.cuidador(conn, 1), {"proxima": "esquerdo", "ultima": "direito", "quando": rotina.agora(conn)}, p)


def test_familia_nova_nao_cobra_dose_de_antes_do_cadastro():
    banco, _ = cadastro.criar_familia(DADOS, 0, 789, "Ana")
    conn = contas.conectar_banco(banco)
    criado = rotina.pessoa(conn)["criado_em"][-5:]
    horas = [r["hora"] for r in rotina.estado_remedios(conn, rotina.agora(conn))["itens"]]
    assert all(h >= criado for h in horas)


def test_agenda_ics_e_link_do_google(conn):
    evs = calendario.eventos(conn, rotina.agora(conn))
    ics = calendario.gerar_ics(evs).decode()
    assert ics.count("BEGIN:VEVENT") == len(evs) and "BEGIN:VALARM" in ics
    consulta = [e for e in evs if e["tipo"] == "consulta"][0]
    assert "calendar.google.com" in calendario.link_google(consulta) and "T170000Z" in calendario.link_google(consulta)


def test_leitura_da_resposta_do_gemini(monkeypatch):
    resposta = {"tipo": "conversa", "registro": {}, "resumo_fala": "tô cansada", "resposta": "Cuidar de você também importa 💛"}
    falso = SimpleNamespace(models=SimpleNamespace(
        generate_content=lambda **kw: SimpleNamespace(parsed=None, text=json.dumps(resposta))))
    monkeypatch.setattr(ia, "modo", lambda: "ao_vivo")
    monkeypatch.setattr(ia, "_cliente", lambda: falso)
    r = ia.conversar({"pessoa": {"nome": "Dona Maria", "apelido": "a vó"}},
                     {"nome": "Cláudia", "papel": "principal", "descricao": "filha"}, texto="tô cansada")
    assert r["tipo"] == "conversa" and r["resposta"].startswith("Cuidar")
