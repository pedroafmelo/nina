"""Checagem da landing: regras de conteúdo e links. Uso: python3 landing/check.py"""
import re
from pathlib import Path

html = (Path(__file__).parent / "index.html").read_text(encoding="utf-8")
low = html.lower()

for sec in ["topo", "historia", "problema", "como-funciona", "para-quem", "seguranca", "nossa-historia", "comecar"]:
    assert f'id="{sec}"' in html, f"seção #{sec} faltando"

tg = re.findall(r'<a\b[^>]*href="https://t\.me/nina_hack_ai_bot"[^>]*>', html)
assert len(tg) >= 3, f"só {len(tg)} links para o Telegram"
assert all('target="_blank"' in a for a in tg), "link do Telegram sem target=_blank"

assert "https://dialnet.unirioja.es/descarga/articulo/8801901.pdf" in html, "fonte do estudo faltando"
assert "1 em cada 3" in html, "número do estudo faltando"
assert "dados fictícios" in low, "aviso de dados fictícios faltando"
assert "prefers-reduced-motion" in html, "sem suporte a movimento reduzido"

allowed = ("https://t.me/", "https://web.telegram.org/", "https://github.com/", "https://dialnet.unirioja.es/", "https://fonts.googleapis.com", "https://fonts.gstatic.com")
for url in re.findall(r'(?:src|href)="(https?://[^"]+)"', html):
    assert url.startswith(allowed), f"recurso externo não permitido: {url}"

for word in ["depoimento", "certificad", "parceiros"]:
    assert word not in low, f"palavra proibida: {word}"

# revisão final: só citar regras que existem no código (nina/rotina.py)
assert "dose duplicada" not in low, "cita regra de dose duplicada, que não existe no código"
# revisão final: sem a rolagem presa, o chat mostra todas as mensagens
assert ".story:not(.on) .msgs { height: auto; }" in html, "chat estático cortado"
# revisão final: a história só fica presa quando cabe na tela
assert "need > stage.clientHeight" in html, "história presa sem checar se cabe"

# no computador sem o app, o t.me não leva até a conversa: link direto para o Telegram Web
assert html.count('href="https://web.telegram.org/k/#@nina_hack_ai_bot"') >= 2, "falta o link do Telegram Web"
assert "Cuidando de quem cuida." in html, "hero desatualizado"

# o rosto da Nina (versão B) substitui o "N" provisório nos dois chats
assert html.count('<use href="#nina-face"/>') >= 2, "rosto da Nina faltando nos chats"
assert 'aria-hidden="true">N</span>' not in html, "ainda tem o N provisório"

print("ok")
