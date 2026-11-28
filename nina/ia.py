"""Tudo que usa IA (Gemini). A IA extrai dados e escreve textos; ela NÃO decide regra nenhuma."""
import hashlib
import json
import sys
from typing import List, Literal, Optional

from pydantic import BaseModel

import re
import unicodedata

from .config import CACHE_DIR, DEMO_DIR, GEMINI_API_KEY, GEMINI_MODEL, PROMPTS_DIR


class Observacao(BaseModel):
    texto: str
    nivel: Literal["rotina", "atencao", "urgente"]


class Relato(BaseModel):
    posicao: Optional[Literal["costas", "direito", "esquerdo"]] = None
    posicao_hora: Optional[str] = None          # "HH:MM" se a pessoa disse o horário
    agua_ml: Optional[int] = None
    refeicao: Optional[Literal["tudo", "metade", "pouco", "recusou"]] = None
    refeicao_qual: Optional[str] = None         # "almoço", "lanche"...
    remedios_dados: List[str] = []
    observacoes: List[Observacao] = []


# ---------- modo demo (sem chave): respostas gravadas, sempre sinalizadas na interface ----------
def modo() -> str:
    return "ao_vivo" if GEMINI_API_KEY else "demo"


def demo():
    return json.loads((DEMO_DIR / "respostas.json").read_text(encoding="utf-8"))


class ForaDoRoteiro(Exception):
    """Modo demo: o texto não é um dos relatos gravados."""


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", t)).strip()


def _relato_demo(texto, audio):
    relatos = demo()["relatos"]
    if audio:   # sem IA não dá para ouvir: usa o relato do roteiro (a interface avisa)
        return relatos[0]["json"]
    for r in relatos:
        if _norm(r["texto"]) == _norm(texto or ""):
            return r["json"]
    raise ForaDoRoteiro("Sem GEMINI_API_KEY, só os exemplos do roteiro funcionam. Coloque GEMINI_API_KEY no .env para a IA ao vivo.")


def _prompt(nome):
    return (PROMPTS_DIR / f"{nome}.md").read_text(encoding="utf-8")


def _cache_key(*partes):
    h = hashlib.sha256()
    for p in partes:
        h.update(p if isinstance(p, bytes) else str(p).encode())
    return h.hexdigest()[:20]


def _cache_get(key):
    f = CACHE_DIR / f"{key}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _cache_put(key, valor):
    CACHE_DIR.mkdir(exist_ok=True)
    (CACHE_DIR / f"{key}.json").write_text(json.dumps(valor, ensure_ascii=False, indent=1), encoding="utf-8")


_client = None


def _cliente():
    global _client
    if _client is None:
        if not GEMINI_API_KEY:
            raise RuntimeError("Defina GEMINI_API_KEY no arquivo .env")
        from google import genai
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def relato_para_json(texto: str = None, audio: bytes = None, mime: str = "audio/wav", contexto: str = "") -> dict:
    """Áudio ou texto livre do cuidador -> Relato estruturado."""
    if modo() == "demo":
        return _relato_demo(texto, audio)
    from google.genai import types
    key = _cache_key("relato", GEMINI_MODEL, texto or "", audio or b"", contexto)
    if (c := _cache_get(key)) is not None:
        return c
    partes = [_prompt("relato").replace("{contexto}", contexto)]
    if audio:
        partes.append(types.Part.from_bytes(data=audio, mime_type=mime))
    if texto:
        partes.append(f"Relato do cuidador: {texto}")
    resp = _cliente().models.generate_content(
        model=GEMINI_MODEL, contents=partes,
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=Relato,
                                           temperature=0.1))
    out = resp.parsed.model_dump() if resp.parsed else Relato.model_validate_json(resp.text).model_dump()
    _cache_put(key, out)
    return out


def _texto(prompt: str, dados: dict, key_prefix: str) -> str:
    from google.genai import types
    payload = json.dumps(dados, ensure_ascii=False, default=str)
    key = _cache_key(key_prefix, GEMINI_MODEL, prompt, payload)
    if (c := _cache_get(key)) is not None:
        return c
    resp = _cliente().models.generate_content(
        model=GEMINI_MODEL, contents=[prompt, "DADOS (JSON):\n" + payload],
        config=types.GenerateContentConfig(temperature=0.4))
    out = resp.text.strip()
    _cache_put(key, out)
    return out


def passagem(estado: dict, papel: str, nome_leitor: str) -> str:
    """papel: profissional | familia | principal"""
    arquivo = {"profissional": "passagem_profissional", "familia": "passagem_familia",
               "principal": "como_principal"}[papel]
    if modo() == "demo":
        return demo()["passagem"]["profissional" if papel == "profissional" else "familia"]
    app = (estado.get("remedios") or {}).get("app") or "de remédios da família"
    ap = (estado.get("pessoa") or {}).get("apelido") or (estado.get("pessoa") or {}).get("nome", "a pessoa cuidada")
    prompt = _prompt(arquivo).replace("{nome}", nome_leitor).replace("{app}", app).replace("{apelido}", ap)
    return _texto(prompt, estado, f"passagem-{papel}-{nome_leitor}")


# ---------- conversa livre (com proteções) ----------
class Conversa(BaseModel):
    tipo: Literal["registro", "pergunta", "conversa", "emergencia", "fora_do_tema"]
    registro: Relato = Relato()
    resumo_fala: str = ""
    resposta: str = ""


TOM = {"profissional": "objetivo e respeitoso, como numa passagem de plantão",
       "familia": "carinhoso e simples, sem termos técnicos, como alguém da família",
       "principal": "acolhedor e direto, de quem entende o cansaço de coordenar o cuidado"}


def conversar(estado: dict, eu: dict, texto: str = None, audio: bytes = None, mime: str = "audio/ogg") -> dict:
    """Entende a mensagem: é registro, pergunta, conversa, emergência ou fora do tema?"""
    if modo() == "demo":
        return {"tipo": "registro", "registro": _relato_demo(texto, audio), "resumo_fala": texto or "", "resposta": ""}
    from google.genai import types
    p = estado.get("pessoa") or {}
    prompt = (_prompt("conversa").replace("{pessoa}", p.get("nome", "")).replace("{apelido}", p.get("apelido") or p.get("nome", ""))
              .replace("{nome}", eu["nome"]).replace("{papel}", eu.get("descricao") or eu["papel"])
              .replace("{tom}", TOM.get(eu["papel"], TOM["familia"]))
              .replace("{estado}", json.dumps(estado, ensure_ascii=False, default=str)))
    partes = [prompt]
    if audio:
        partes.append(types.Part.from_bytes(data=audio, mime_type=mime))
    if texto:
        partes.append(f"Mensagem de {eu['nome']}: {texto}")
    resp = _cliente().models.generate_content(
        model=GEMINI_MODEL, contents=partes,
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=Conversa,
                                           temperature=0.2))
    return resp.parsed.model_dump() if resp.parsed else Conversa.model_validate_json(resp.text).model_dump()


# ---------- cadastro do zero, por conversa ----------
class PessoaCad(BaseModel):
    nome: str
    apelido: Optional[str] = None      # com artigo: "a vó", "o Seu José", "a mãe"
    genero: Literal["f", "m"] = "f"
    idade: Optional[int] = None
    condicoes: str = ""
    acamado: bool = False
    alergias: Optional[str] = None


class CuidadorCad(BaseModel):
    nome: str
    papel: Literal["familia", "profissional"]
    descricao: str                     # "filha", "neto", "cuidadora", "enfermeira"
    tem_carro: Optional[bool] = None
    dias: List[Literal["seg", "ter", "qua", "qui", "sex", "sab", "dom"]] = []
    inicio: Optional[str] = None       # HH:MM
    fim: Optional[str] = None


class EquipeCad(BaseModel):
    cuidadores: List[CuidadorCad] = []


class RemedioCad(BaseModel):
    nome: str
    dose: Optional[str] = None
    horarios: List[str] = []           # ["08:00", "20:00"]
    instrucao: Optional[str] = None


class RemediosCad(BaseModel):
    usa_app: bool = False
    nome_app: Optional[str] = None
    remedios: List[RemedioCad] = []


class RotinaCad(BaseModel):
    intervalo_posicao_min: Optional[int] = None
    meta_agua_ml: Optional[int] = None


ESQUEMAS = {"pessoa": PessoaCad, "equipe": EquipeCad, "remedios": RemediosCad, "rotina": RotinaCad}


def extrair_cadastro(etapa: str, texto: str = None, midia: bytes = None, mime: str = None, contexto: str = "") -> dict:
    """Texto, áudio, foto (receita) ou PDF (laudo) -> dados estruturados da etapa do cadastro."""
    if modo() == "demo":
        raise ForaDoRoteiro("O cadastro do zero precisa da IA ao vivo: coloque GEMINI_API_KEY no .env.")
    from google.genai import types
    partes = [_prompt(f"cadastro_{etapa}").replace("{contexto}", contexto)]
    if midia:
        partes.append(types.Part.from_bytes(data=midia, mime_type=mime))
    if texto:
        partes.append(f"Mensagem da pessoa: {texto}")
    resp = _cliente().models.generate_content(
        model=GEMINI_MODEL, contents=partes,
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=ESQUEMAS[etapa],
                                           temperature=0.1))
    return resp.parsed.model_dump() if resp.parsed else ESQUEMAS[etapa].model_validate_json(resp.text).model_dump()


def relatorio_medico(hist: dict) -> str:
    if modo() == "demo":
        return demo()["relatorio"]
    return _texto(_prompt("relatorio"), hist, "relatorio")


if __name__ == "__main__":
    # make teste-ia  ->  testa texto. Para áudio: python -m nina.ia caminho/arquivo.wav
    arg = sys.argv[1] if len(sys.argv) > 1 else "virei ela pro lado direito, bebeu 300 de água"
    if arg.lower().endswith((".wav", ".mp3", ".m4a", ".ogg", ".webm")):
        mime = {"wav": "audio/wav", "mp3": "audio/mp3", "m4a": "audio/mp4", "ogg": "audio/ogg",
                "webm": "audio/webm"}[arg.rsplit(".", 1)[1].lower()]
        print(json.dumps(relato_para_json(audio=open(arg, "rb").read(), mime=mime), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(relato_para_json(texto=arg), ensure_ascii=False, indent=2))
