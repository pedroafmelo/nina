from fpdf import FPDF


def _latin1(s: str) -> str:
    # fontes padrão do PDF são latin-1: acentos funcionam, emoji não
    if not s:
        return ""
    trocas = {"–": "-", "—": "-", "“": '"', "”": '"', "‘": "'", "’": "'", "•": "-", "…": "..."}
    s = "".join(trocas.get(ch, ch) for ch in s)
    return "".join(ch for ch in s if ord(ch) < 256)   # tira emoji e o que a fonte não suporta


def gerar_pdf(titulo: str, texto: str) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 9, _latin1(titulo), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Helvetica", "", 11)
    for linha in texto.splitlines():
        limpa = linha.strip().strip("#*").strip()
        if not limpa:
            pdf.ln(3); continue
        if linha.lstrip().startswith("#") or (limpa.endswith(":") and len(limpa) < 60):
            pdf.set_font("Helvetica", "B", 12); pdf.multi_cell(0, 7, _latin1(limpa), new_x="LMARGIN", new_y="NEXT"); pdf.set_font("Helvetica", "", 11)
        else:
            pdf.multi_cell(0, 6, _latin1(limpa), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 9)
    pdf.multi_cell(0, 5, _latin1("Gerado pela Nina a partir dos registros dos cuidadores. Não substitui avaliação médica."), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
