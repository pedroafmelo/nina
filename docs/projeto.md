# Nina: quem cuida de quem cuida
**Documento do projeto · Hack IA Brasil 2026 · Track Saúde**
Site: https://nina-ai.up.railway.app · Repositório: https://github.com/pedroafmelo/nina · Telegram: https://t.me/nina_hack_ai_bot

## O que é
A Nina é uma assistente no Telegram que coordena o cuidado domiciliar de idosos acamados quando **várias pessoas revezam o cuidado** (família, cuidadoras e enfermagem).
- O cuidador **conta o turno por áudio**, do jeito dele, e a IA transforma em registro.
- A **passagem de turno chega sozinha** ao próximo cuidador, **no tom de cada um**: objetiva para a cuidadora profissional, simples e carinhosa para o neto.
- A Nina lembra de **mudar de posição, oferecer água e dar remédio**, sem repetir mensagens, e **avisa quem coordena** quando algo atrasa.
- **Combina quem leva na consulta** ("o Pedro tem carro, pergunto pra ele?"), com confirmação e Google Agenda.
- Gera o **relatório para o médico** (PDF), com tendências e perguntas para a consulta.
- A família pode **se cadastrar do zero, conversando**: texto, áudio, foto da receita ou PDF, com confirmação humana em cada etapa e links de convite para cada cuidador.

## O problema
Idosos acamados cuidados em casa estão sujeitos a lesão por pressão (escara), desidratação, desnutrição e erros de remédio que dava para evitar. Em um estudo com 194 idosos acamados em atendimento domiciliar, **31,4% tinham úlcera por pressão** ([fonte](https://dialnet.unirioja.es/descarga/articulo/8801901.pdf)).
Quando o cuidado é revezado, a informação fica espalhada em grupo de WhatsApp, caderno e memória. **Ninguém sabe ao certo se ela foi virada, quanto bebeu de água ou se o remédio já foi dado**, e tendências como "três dias comendo pouco" passam despercebidas. Quem coordena, geralmente uma filha, carrega tudo de cabeça.

## Impacto
- **Quem é beneficiado:** o idoso acamado (menos risco de escara, desidratação e erro de remédio) e quem cuida dele (menos carga mental, menos culpa, menos "alguém deu o remédio?").
- **O que muda na prática:** a informação não se perde entre os turnos. Cada pessoa recebe o que precisa, na hora e na linguagem certa, e quem coordena é avisado só quando importa.
- **Escala:** o mesmo modelo serve para idosos, pessoas com deficiência, pós-operatório e cuidados paliativos, em casa ou em casas de repouso.

## Inovação
- **A IA coordena pessoas, não só guarda informação.** Ela entende um áudio informal ("virei ela pro lado direito ao meio-dia, bebeu uns 600 de água") e o transforma em dado estruturado. Depois **reescreve a mesma informação para cada leitor**, com tom e vocabulário diferentes.
- **Conversa humana com proteções:** a Nina responde perguntas usando só os dados da família, acolhe desabafos, recusa assuntos fora do tema, nunca fala de dose (bloqueio no prompt e no código) e trata emergências com resposta fixa (192) e alerta imediato.
- **Lembretes que não cansam:** cada assunto é lembrado uma vez e só volta bem depois, com outra mensagem ("Tá corrido aí? Se precisar de ajuda, eu chamo alguém da família").
- **Perguntar a quem está cuidando:** quem coordena toca em um botão, e a Nina pergunta a quem está com o idoso naquele momento e devolve a resposta com as palavras dela.

## Aplicação real
- **Funciona onde a família já está:** no celular, por mensagem e áudio, sem instalar app nem preencher formulário.
- **Cadastro em minutos, por conversa**, e convite por link para cada cuidador.
- **O que é crítico não depende da IA:** horários, atrasos e avisos são regras fixas; remédio só vale depois da confirmação humana. A IA organiza e escreve, mas não decide.
- **Caminho de adoção:** famílias, por assinatura; e no B2B, empresas de home care e casas de repouso. Próximo canal: WhatsApp.
- **Privacidade:** dados de saúde tratados como sensíveis (LGPD, art. 11). Cada família tem um banco separado, e a Nina não pede foto do corpo.

## Execução técnica
- **Telegram** (`python-telegram-bot`): exemplo pronto (Dona Maria, com Cláudia, Joana e Pedro) e cadastro do zero.
- **Navegador** (`make testar`): a mesma Nina com cara de Telegram, para testar o Gemini sem Telegram. Funciona até sem chave, com respostas gravadas.
- **Um cérebro só** (`nina/conversa.py`) para as duas telas. As regras fixas ficam em `nina/rotina.py`.
- **Docker** (`docker compose up`) e **21 testes automáticos** (sem internet nem chaves), que rodam no **GitHub Actions** a cada push.

## Ferramentas, modelos e APIs utilizados
- **Google Gemini API**, modelo `gemini-3.5-flash-lite`: entende áudio, imagem (receita) e PDF, devolve JSON estruturado e escreve os textos.
- **Telegram Bot API** (`python-telegram-bot`).
- **Streamlit**, **SQLite**, **fpdf2**, link do **Google Agenda** e arquivo **.ics**.
- **Docker** e **GitHub Actions**.
- **Claude Code** (Anthropic), como ferramenta de apoio ao desenvolvimento, permitida pelo regulamento.

## Como testar
- **Telegram:** https://t.me/nina_hack_ai_bot → `/start` → "Testar com um exemplo" ou "Cadastrar minha família do zero".
- **Código:** `make setup` → colocar `GEMINI_API_KEY` (e `TELEGRAM_BOT_TOKEN`) no `.env` → `make bot` ou `make testar`. Passo a passo no README.
