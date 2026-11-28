"""A Nina responde em áudio quando a pessoa manda áudio (voz neural pt-BR via edge-tts).
Se o serviço de voz falhar, a Nina segue só com o texto (nunca trava a conversa)."""
import os
import re

VOZ = os.getenv("NINA_VOZ", "pt-BR-ThalitaMultilingualNeural")
RESERVA = ["pt-BR-FranciscaNeural"]   # se a voz principal estiver fora do ar


def para_fala(texto: str, limite: int = 480) -> str:
    """Texto do chat -> texto para falar: sem emoji, sem marcadores, frases corridas e curtas."""
    t = "".join(ch for ch in texto if ord(ch) < 0x2190 or ch in "–—…")
    t = t.replace("•", "").replace("·", ",").replace("“", "").replace("”", "")
    t = re.sub(r"\s*\n+\s*", ". ", t)
    t = re.sub(r"\.\s*\.", ".", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" .,")
    if len(t) > limite:   # corta no fim de uma frase
        corte = t[:limite]
        t = corte[:corte.rfind(".") + 1] if "." in corte else corte
    return t


async def sintetizar(texto: str):
    """MP3 com a fala da Nina, ou None se não der (sem internet, serviço fora do ar...)."""
    fala = para_fala(texto)
    if not fala:
        return None
    import edge_tts
    for voz in [VOZ] + [v for v in RESERVA if v != VOZ]:
        try:
            audio = b""
            async for parte in edge_tts.Communicate(fala, voz, rate="+4%").stream():
                if parte["type"] == "audio":
                    audio += parte["data"]
            if audio:
                return audio
        except Exception:
            continue
    return None
