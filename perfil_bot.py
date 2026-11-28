"""Deixa o bot com cara de Nina: nome, foto, descrição e comandos. Rodar uma vez: make perfil"""
import asyncio
from pathlib import Path

from telegram import Bot, BotCommand, InputProfilePhotoStatic

from nina.config import TELEGRAM_BOT_TOKEN

DESCRICAO = ("Oi! Eu sou a Nina 💛\n\n"
             "Organizo o cuidado de quem a gente ama quando várias pessoas revezam: família, cuidadoras e enfermagem.\n\n"
             "• Você me conta o turno por áudio, do seu jeito\n"
             "• Eu passo tudo para o próximo, na linguagem de cada um\n"
             "• Lembro de virar, de dar água e remédio, e das consultas\n\n"
             "Quem cuida de quem cuida.")
CURTA = "Quem cuida de quem cuida 💛 Organizo o cuidado da família, por áudio e sem planilha."
COMANDOS = [
    BotCommand("start", "Começar / trocar quem sou"),
    BotCommand("cheguei", "Começar meu turno"),
    BotCommand("saindo", "Encerrar meu turno"),
    BotCommand("turno", "Passagem de turno"),
    BotCommand("painel", "Como ela está agora"),
    BotCommand("agenda", "Consultas e quem acompanha"),
    BotCommand("relatorio", "Relatório para o médico (PDF)"),
    BotCommand("cadastrar", "Cadastrar minha família do zero"),
    BotCommand("ajuda", "Como falar comigo"),
]


async def main():
    bot = Bot(TELEGRAM_BOT_TOKEN)
    async with bot:
        for nome, chamada in [
            ("nome", bot.set_my_name("Nina · quem cuida de quem cuida")),
            ("descrição", bot.set_my_description(DESCRICAO)),
            ("descrição curta", bot.set_my_short_description(CURTA)),
            ("comandos", bot.set_my_commands(COMANDOS)),
            ("foto", bot.set_my_profile_photo(InputProfilePhotoStatic(Path("assets/nina-avatar.jpg").read_bytes()))),
        ]:
            try:
                await chamada
                print(f"✅ {nome}")
            except Exception as e:
                print(f"⚠️ {nome}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
