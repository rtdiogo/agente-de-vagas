"""Envia as vagas de prioridade alta para o seu Telegram.

Uso:  python agente/avisar.py configurar   guarda a chave do bot e descobre a sua conversa (uma vez só)
      python agente/avisar.py ver          mostra as mensagens pendentes sem enviar
      python agente/avisar.py enviar       envia as pendentes
      python agente/avisar.py esquecer     apaga a chave deste computador

A chave fica em ~/.agente-de-vagas/telegram.bin. No Windows ela é criptografada e só abre no seu usuário; no Mac e no Linux,
o arquivo só pode ser lido pelo seu usuário. Ela nunca é mostrada na tela, nem gravada na pasta do projeto.
"""
import ctypes
import datetime as dt
import getpass
import html
import json
import os
import pathlib
import re
import secrets
import sys
import time
import urllib.error
import urllib.request

import perfil as pf

WINDOWS = sys.platform == "win32"
if WINDOWS:
    import msvcrt

AQUI = pathlib.Path(__file__).resolve().parent
DADOS = AQUI / "dados"
COFRE = pathlib.Path.home() / ".agente-de-vagas" / "telegram.bin"
API = "https://api.telegram.org"
CONFIGURAR = f'python "{AQUI / "avisar.py"}" configurar'
MESMA_BUSCA = dt.timedelta(hours=3)  # rodar de novo logo depois não dobra o limite de alertas
CHAVE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")


class ErroTelegram(Exception):
    """Falha já traduzida para o usuário. Nunca carrega a chave nem o endereço chamado."""

    def __init__(self, texto, codigo=None):
        super().__init__(texto)
        self.codigo = codigo


# ---------- Chave criptografada pelo Windows (DPAPI) ----------

class _Bloco(ctypes.Structure):
    _fields_ = [("tamanho", ctypes.c_uint32), ("dados", ctypes.POINTER(ctypes.c_char))]


def _dpapi(funcao, conteudo):
    if not WINDOWS:
        return conteudo  # fora do Windows, quem protege é a permissão do arquivo, em guardar()
    buffer = ctypes.create_string_buffer(conteudo, len(conteudo))
    entrada, saida = _Bloco(len(conteudo), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), _Bloco()
    if not getattr(ctypes.windll.crypt32, funcao)(ctypes.byref(entrada), None, None, None, None, 1, ctypes.byref(saida)):
        raise ErroTelegram(f"O Windows não conseguiu abrir a chave guardada. Rode: {CONFIGURAR}")
    try:
        return ctypes.string_at(saida.dados, saida.tamanho)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(saida.dados, ctypes.c_void_p))


def guardar(chave, conversa):
    COFRE.parent.mkdir(exist_ok=True)
    novo = COFRE.with_suffix(".tmp")
    novo.unlink(missing_ok=True)
    with os.fdopen(os.open(novo, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
        f.write(_dpapi("CryptProtectData", json.dumps(dict(chave=chave, conversa=conversa)).encode()))
    novo.replace(COFRE)


def abrir():
    if not COFRE.exists():
        raise ErroTelegram(f"O Telegram ainda não foi configurado. Rode: {CONFIGURAR}")
    d = json.loads(_dpapi("CryptUnprotectData", COFRE.read_bytes()))
    return d["chave"], d["conversa"]


# ---------- Conversa com o Telegram ----------

def chamar(chave, metodo, espera=20, tentativas=3, **dados):
    for n in range(1, tentativas + 1):
        req = urllib.request.Request(f"{API}/bot{chave}/{metodo}", data=json.dumps(dados).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=espera + 10) as r:
                return json.loads(r.read())["result"]
        except urllib.error.HTTPError as e:
            try:
                corpo = json.loads(e.read())
            except ValueError:
                corpo = {}
            if e.code == 429 and n < tentativas:
                time.sleep(min(60, (corpo.get("parameters") or {}).get("retry_after", 5)))
                continue
            if e.code >= 500 and n < tentativas:
                time.sleep(2 * n)
                continue
            if e.code in (401, 404):
                texto = f"O Telegram não reconheceu a chave do bot. Copie de novo no BotFather e rode: {CONFIGURAR}"
            elif e.code == 403:
                texto = "O bot não pode falar com você. Abra a conversa com ele no Telegram e toque em Iniciar ou Desbloquear."
            else:
                texto = f"O Telegram recusou o pedido ({e.code}): {corpo.get('description', 'sem detalhe')}"
            raise ErroTelegram(texto, e.code) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            # Em envio, repetir depois de queda de rede poderia duplicar a mensagem. Fica pendente para a próxima rodada.
            if metodo == "sendMessage" or n == tentativas:
                raise ErroTelegram("Sem conexão com o Telegram. Os alertas continuam pendentes.") from None
            time.sleep(2 * n)


# ---------- Mensagem ----------

def destaque(v):
    """Vaga excepcional: ganha faixa no topo, botão próprio e fica fixada na conversa."""
    return v["nota"] >= pf.ler()["nota"]["excepcional"]


def montar(v):
    e = html.escape
    if v["modalidade"] == "home office":
        local = "Home office"
    else:
        cidade = f"{v['cidade']} ({v['uf']})" if v["cidade"] and v["uf"] else v["cidade"] or v["uf"] or "Cidade não informada"
        local = f"{cidade}, {v['modalidade'] or 'modalidade não informada'}"
    salario = v.get("salario_texto") or ("R$ " + f"{v['salario']:,.0f}".replace(",", ".") if v["salario"] else "não informado")
    if not v.get("salario_texto") and v.get("moeda") not in (None, "Real"):
        salario += ", pago em dólar" if v["moeda"] == "Dólar" else ", confirmar se é em dólar"
    linhas = [f"<b>{v['nota']} pontos · {e(v['titulo'][:200])}</b>", e(v["empresa"]), "", f"📍 {e(local)}", f"💰 Salário: {e(salario)}"]
    if v["prazo"]:
        linhas.append(f"🗓 Inscrições até {dt.date.fromisoformat(v['prazo']):%d/%m/%Y}")
    linhas += ["", f"<b>Por que combina:</b> {e(v['combina'][:1200])}"]
    if v["atencao"]:
        linhas += ["", f"<b>Atenção:</b> {e(v['atencao'][:1200])}"]
    if destaque(v):
        linhas = ["🔥🔥🔥🔥🔥🔥🔥🔥🔥🔥", "🏆 <b>VAGA EXCEPCIONAL</b> 🏆", "<b>Veja hoje mesmo</b>", "🔥🔥🔥🔥🔥🔥🔥🔥🔥🔥", ""] + linhas
    return "\n".join(linhas)


def ler(nome, padrao):
    arq = DADOS / nome
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else padrao


def pendentes(agora):
    """Alertas que ainda cabem no limite desta busca. Vaga já enviada ou com inscrição encerrada fica de fora."""
    enviados = ler("enviados.json", {})
    recentes = sum(agora - dt.datetime.fromisoformat(d) < MESMA_BUSCA for d in enviados.values())
    resta = max(0, pf.ler()["max_alertas_por_busca"] - recentes)
    fila = [v for v in ler("alertas.json", []) if v["id"] not in enviados and not (v["prazo"] and v["prazo"] < agora.date().isoformat())]
    return fila[:resta], enviados


def enviar(agora=None):
    """Envia e registra uma a uma: se cair no meio, o que já foi não se repete. Devolve quantas enviou."""
    agora = agora or dt.datetime.now()
    fila, enviados = pendentes(agora)
    if not fila:
        return 0
    chave, conversa = abrir()
    for n, v in enumerate(fila):
        if n:
            time.sleep(1)
        especial = destaque(v)
        mensagem = chamar(chave, "sendMessage", chat_id=conversa, text=montar(v), parse_mode="HTML", link_preview_options={"is_disabled": True},
                          reply_markup={"inline_keyboard": [[{"text": "🏆 Abrir vaga excepcional" if especial else "Abrir vaga", "url": v["url"]}]]})
        enviados[v["id"]] = agora.isoformat(timespec="minutes")
        novo = DADOS / "enviados.tmp"
        novo.write_text(json.dumps(enviados, ensure_ascii=False, indent=1), encoding="utf-8")
        novo.replace(DADOS / "enviados.json")
        if especial:  # depois de registrar: se não der para fixar, a vaga já chegou e não pode ser repetida
            try:
                chamar(chave, "pinChatMessage", chat_id=conversa, message_id=mensagem["message_id"])
            except ErroTelegram as erro:
                print(f"A vaga excepcional foi enviada, mas não deu para fixar na conversa. {erro}")
    return len(fila)


# ---------- Configuração ----------

def area_de_transferencia():
    """Texto que está copiado agora, ou vazio. Só no Windows."""
    if not WINDOWS:
        return ""
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardData.restype = k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    for _ in range(10):  # outro programa pode estar usando a área de transferência por um instante
        if u.OpenClipboard(None):
            break
        time.sleep(0.1)
    else:
        return ""
    try:
        bloco = u.GetClipboardData(13)  # 13 = texto Unicode
        ponteiro = k.GlobalLock(bloco) if bloco else None
        if not ponteiro:
            return ""
        try:
            return ctypes.wstring_at(ponteiro)
        finally:
            k.GlobalUnlock(bloco)
    finally:
        u.CloseClipboard()


def ler_escondido():
    """Lê o que for digitado ou colado mostrando só asteriscos. No Windows, Enter vazio ou Ctrl+V usam o que está copiado."""
    if not WINDOWS:
        return getpass.getpass("")
    texto = ""
    while True:
        c = msvcrt.getwch()
        if c == "\x03":
            raise KeyboardInterrupt
        if c in "\r\n":
            print(flush=True)
            return texto or area_de_transferencia()
        if c == "\x16":
            texto += area_de_transferencia()
            print("*" * 10, end="", flush=True)
        elif c in "\x00\xe0":
            msvcrt.getwch()  # seta ou tecla de função
        elif c == "\x08":
            if texto:
                texto = texto[:-1]
                print("\b \b", end="", flush=True)
        else:
            texto += c
            print("*", end="", flush=True)


def pedir_chave():
    """Insiste até receber uma chave que o Telegram aceite. Devolve a chave e o usuário do bot."""
    print("1. No Telegram deste computador, copie a chave que o BotFather te deu.")
    print("2. Volte aqui e aperte Enter. Não precisa colar: eu pego o que você copiou.\n" if WINDOWS else "2. Volte aqui, cole a chave e aperte Enter. Ela não aparece na tela.\n")
    while True:
        print("Copiou a chave? Aperte Enter: " if WINDOWS else "Cole a chave: ", end="", flush=True)
        achada = CHAVE.search(ler_escondido())
        if not achada:
            print("Não achei uma chave no que está copiado. Ela é assim: 123456789:AAH... Copie a chave inteira e aperte Enter de novo.\n")
            continue
        try:
            return achada.group(0), chamar(achada.group(0), "getMe")["username"]
        except ErroTelegram as erro:
            if erro.codigo not in (401, 404):
                raise
            print("O Telegram não reconheceu essa chave. Copie de novo no BotFather e aperte Enter.\n")


def configurar(minutos=5):
    chave, bot = pedir_chave()
    codigo = f"{secrets.randbelow(900000) + 100000}"
    print(f"\nChave aceita. Bot encontrado: @{bot}\n")
    print("Agora ligue o bot à sua conversa, de um destes jeitos:")
    print(f"  1. Abra https://t.me/{bot}?start={codigo} e toque em Iniciar")
    print(f"  2. Ou procure @{bot} no Telegram, toque em Iniciar e envie: {codigo}\n")
    print(f"Esperando por até {minutos} minutos...")
    fim, proximo = time.time() + minutos * 60, 0
    while time.time() < fim:
        for u in chamar(chave, "getUpdates", espera=20, offset=proximo, timeout=20, allowed_updates=["message"]):
            proximo = u["update_id"] + 1
            m = u.get("message") or {}
            # Só vale conversa privada com o código certo: outra pessoa que ache o bot não recebe suas vagas.
            if codigo in (m.get("text") or "") and m["chat"]["type"] == "private":
                chamar(chave, "sendMessage", chat_id=m["chat"]["id"], text="Pronto! As vagas de prioridade alta vão chegar por aqui.")
                guardar(chave, m["chat"]["id"])
                print("\nTudo certo. Mandei uma mensagem de teste no seu Telegram.")
                return
    raise ErroTelegram("O código não chegou a tempo. Rode a configuração de novo.")


def principal():
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    if acao == "configurar":
        configurar()
    elif acao == "ver":
        fila, _ = pendentes(dt.datetime.now())
        print("\n\n----------\n\n".join(html.unescape(re.sub(r"</?b>", "", montar(v))) + f"\n[Abrir vaga] {v['url']}" for v in fila) or "Nenhum alerta pendente.")
    elif acao == "enviar":
        print(f"Alertas enviados: {enviar()}")
    elif acao == "esquecer":
        COFRE.unlink(missing_ok=True)
        print("Chave apagada deste computador. Para cancelar o bot de vez, use /revoke ou /deletebot no BotFather.")
    else:
        print(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        principal()
    except ErroTelegram as erro:
        sys.exit(str(erro))
    except KeyboardInterrupt:
        sys.exit("\nCancelado. Nada foi guardado.")
