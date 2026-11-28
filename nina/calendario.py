"""Conexão com calendários: link "Adicionar ao Google Agenda" + arquivo .ics (Google, Apple, Outlook).
Sem OAuth de propósito: funciona na hora, sem conta nem credencial. Sincronizar pela API do Google é o próximo passo."""
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

FUSO = timezone(timedelta(hours=-3))   # João Pessoa (America/Recife), sem horário de verão
FMT = "%Y-%m-%d %H:%M"


def _utc(dt_local: datetime) -> str:
    return dt_local.replace(tzinfo=FUSO).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def eventos(conn, agora: datetime, dias=7):
    """Consultas e turnos dos próximos dias, como eventos de calendário."""
    ate = (agora + timedelta(days=dias)).date().isoformat()
    hoje = agora.date().isoformat()
    nomes = {r["id"]: r["nome"] for r in conn.execute("SELECT id, nome FROM cuidador")}
    pessoa = conn.execute("SELECT nome FROM pessoa WHERE id=1").fetchone()["nome"]
    out = []
    for c in conn.execute("SELECT * FROM compromisso WHERE dia>=? AND dia<=? ORDER BY dia, hora", (hoje, ate)):
        ini = datetime.strptime(f"{c['dia']} {c['hora']}", FMT)
        quem = nomes.get(c["responsavel_id"])
        out.append({
            "id": f"comp-{c['id']}",
            "titulo": f"{c['tipo']} · {pessoa}" + (f" (acompanha: {quem})" if quem else " (definir acompanhante)"),
            "inicio": ini, "fim": ini + timedelta(hours=2),
            "local": c["local"] or "",
            "descricao": ("Precisa de carro. " if c["precisa_carro"] else "")
                         + "Levar o relatório da Nina para o médico.",
            "tipo": "consulta",
        })
    for t in conn.execute("SELECT * FROM turno WHERE dia>=? AND dia<=? ORDER BY dia, inicio", (hoje, ate)):
        ini = datetime.strptime(f"{t['dia']} {t['inicio']}", FMT)
        fim = datetime.strptime(f"{t['dia']} {t['fim']}", FMT)
        out.append({
            "id": f"turno-{t['id']}", "titulo": f"Turno de cuidado · {nomes[t['cuidador_id']]}",
            "inicio": ini, "fim": fim, "local": "", "descricao": f"Cuidar de {pessoa}. A passagem de turno chega pela Nina.",
            "tipo": "turno", "cuidador_id": t["cuidador_id"],
        })
    return out


def link_google(ev) -> str:
    q = {"action": "TEMPLATE", "text": ev["titulo"], "dates": f"{_utc(ev['inicio'])}/{_utc(ev['fim'])}",
         "details": ev["descricao"], "location": ev["local"]}
    return "https://calendar.google.com/calendar/render?" + urlencode(q)


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def gerar_ics(evs) -> bytes:
    agora = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    linhas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Nina//Cuidado//PT-BR", "CALSCALE:GREGORIAN",
              "X-WR-CALNAME:Cuidado da Dona Maria (Nina)"]
    for ev in evs:
        linhas += ["BEGIN:VEVENT", f"UID:{ev['id']}@nina.local", f"DTSTAMP:{agora}",
                   f"DTSTART:{_utc(ev['inicio'])}", f"DTEND:{_utc(ev['fim'])}",
                   f"SUMMARY:{_esc(ev['titulo'])}", f"DESCRIPTION:{_esc(ev['descricao'])}"]
        if ev["local"]:
            linhas.append(f"LOCATION:{_esc(ev['local'])}")
        if ev["tipo"] == "consulta":   # lembrete na véspera e 2h antes
            for gatilho in ("-P1D", "-PT2H"):
                linhas += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_esc(ev['titulo'])}",
                           f"TRIGGER:{gatilho}", "END:VALARM"]
        linhas.append("END:VEVENT")
    linhas.append("END:VCALENDAR")
    return ("\r\n".join(linhas) + "\r\n").encode("utf-8")


def definir_acompanhante(conn, compromisso_id: int, cuidador_id: int):
    conn.execute("UPDATE compromisso SET responsavel_id=? WHERE id=?", (cuidador_id, compromisso_id))
    conn.commit()
