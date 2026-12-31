"""Testa a configuração e o envio contra um Telegram falso, neste computador. Uso: python agente/testes/testar_telegram.py"""
import contextlib
import datetime as dt
import http.server
import io
import json
import pathlib
import re
import stat
import sys
import tempfile
import threading

from apoio import RAIZ, pf  # noqa: E402
import avisar  # noqa: E402

pf.ARQUIVO = RAIZ / "exemplos" / "enfermagem.json"
CHAVE = "123456789:" + "ChaveInventadaSoParaTeste_" + "x" * 12
HOJE = dt.datetime(2026, 12, 30, 8, 5)
NOITE = HOJE.replace(hour=18)
recebidas, fixadas, estado = [], [], dict(modo="normal", atualizacoes=[])


class Falso(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        dados = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        metodo, modo = self.path.rsplit("/", 1)[-1], estado["modo"]
        if f"/bot{CHAVE}/" not in self.path:
            return self.responde(401, dict(ok=False, description="Unauthorized"))
        if metodo == "getMe":
            return self.responde(200, dict(ok=True, result=dict(username="vagas_teste_bot")))
        if metodo == "getUpdates":
            return self.responde(200, dict(ok=True, result=[u for u in estado["atualizacoes"] if u["update_id"] >= dados["offset"]]))
        if metodo == "pinChatMessage":
            if modo == "não fixa":
                return self.responde(400, dict(ok=False, description="Bad Request: not enough rights"))
            fixadas.append(dados)
            return self.responde(200, dict(ok=True, result=True))
        if modo == "bloqueado":
            return self.responde(403, dict(ok=False, description="Forbidden: bot was blocked by the user"))
        if modo == "devagar":
            estado["modo"] = "normal"
            return self.responde(429, dict(ok=False, description="Too Many Requests", parameters=dict(retry_after=1)))
        if modo == "cai no segundo" and len(recebidas) == 1:
            return self.connection.close()
        recebidas.append(dados)
        self.responde(200, dict(ok=True, result=dict(message_id=1000 + len(recebidas))))

    def responde(self, codigo, corpo):
        b = json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


def vaga(n, **k):
    return dict(dict(id=f"gupy:{n}", titulo=f"Enfermeiro <UTI> & CTI {n}", empresa="Saúde & Cia", cidade="Recife", uf="PE", modalidade="híbrido", nota=80, salario=5000.0,
                     combina="UTI & prontuário", atencao="Pede <ACLS>.", url=f"https://exemplo.test/{n}", prazo="2027-01-11"), **k)


def preparar(vagas, enviados=None):
    recebidas.clear()
    fixadas.clear()
    estado["modo"] = "normal"
    (avisar.DADOS / "alertas.json").write_text(json.dumps(vagas), encoding="utf-8")
    (avisar.DADOS / "enviados.json").write_text(json.dumps(enviados or {}), encoding="utf-8")


def erro_de(f, *a):
    try:
        f(*a)
    except avisar.ErroTelegram as e:
        return str(e)
    return ""


def conferir(nome, ok):
    print(("ok    " if ok else "FALHA ") + nome)
    return ok


servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Falso)
servidor.handle_error = lambda *a: None
threading.Thread(target=servidor.serve_forever, daemon=True).start()
avisar.API = f"http://127.0.0.1:{servidor.server_port}"
tudo, tela = [], io.StringIO()
with tempfile.TemporaryDirectory() as tmp:
    avisar.DADOS, avisar.COFRE = pathlib.Path(tmp), pathlib.Path(tmp) / "cofre" / "telegram.bin"

    preparar([vaga(1)])
    tudo.append(conferir("sem configurar, explica o que fazer", "configurar" in erro_de(avisar.enviar, HOJE)))

    # Configuração: um estranho e um grupo falam com o bot antes do dono.
    avisar.secrets.randbelow = lambda n: 382915
    copiado = [f" {CHAVE}\r\n"]  # nunca lê a área de transferência de verdade durante o teste
    avisar.area_de_transferencia = lambda: copiado[0]

    def teclar(texto):
        teclas, linhas = iter(texto), iter(texto.split("\r"))
        avisar.msvcrt = type("Teclado", (), dict(getwch=staticmethod(lambda: next(teclas))))
        avisar.getpass = type("Oculto", (), dict(getpass=staticmethod(lambda aviso="": next(linhas))))

    teclar("\r" if avisar.WINDOWS else CHAVE + "\r")
    msg = lambda i, chat, tipo, texto: dict(update_id=i, message=dict(chat=dict(id=chat, type=tipo), text=texto))
    estado["atualizacoes"] = [msg(1, 666, "private", "/start"), msg(2, -50, "group", "482915"), msg(3, 777, "private", "/start 482915")]
    with contextlib.redirect_stdout(tela):
        avisar.configurar(minutos=0.2)
    tudo.append(conferir("recebe a chave sem mostrar na tela", CHAVE not in tela.getvalue() and "Bot encontrado" in tela.getvalue()))
    tudo.append(conferir("só aceita a conversa privada com o código certo", avisar.abrir() == (CHAVE, 777)))
    if avisar.WINDOWS:
        tudo.append(conferir("chave guardada criptografada", CHAVE.encode() not in avisar.COFRE.read_bytes() and b"chave" not in avisar.COFRE.read_bytes()))
    else:
        tudo.append(conferir("só o dono do computador lê o arquivo da chave", stat.S_IMODE(avisar.COFRE.stat().st_mode) == 0o600))

    def pedir(teclas, area):
        copiado[0], fora = area, io.StringIO()
        teclar(teclas)
        with contextlib.redirect_stdout(fora):
            chave = avisar.pedir_chave()[0]
        tela.write(fora.getvalue())
        return chave, fora.getvalue()

    c, t = pedir("qualquer coisa\r" + CHAVE + "\r", "")
    tudo.append(conferir("texto que não é chave: explica e pede de novo", c == CHAVE and "Não achei uma chave" in t))
    c, t = pedir("987654321:" + "z" * 35 + "\r" + CHAVE + "\r", "")
    tudo.append(conferir("chave errada: avisa sem mostrar e pede de novo", c == CHAVE and "não reconheceu" in t and "zzz" not in t))
    if avisar.WINDOWS:
        tudo.append(conferir("Ctrl+V funciona", pedir("\x16\r", CHAVE)[0] == CHAVE))
    tudo.append(conferir("colar pelo terminal funciona, mesmo com lixo em volta", pedir(f"\x1b[200~{CHAVE}\x1b[201~\r", "outra coisa")[0] == CHAVE))
    if avisar.WINDOWS:
        tudo.append(conferir("digitar com seta e apagar funciona", pedir("\xe0K" + CHAVE + "9\x08\r", "")[0] == CHAVE))

    preparar([vaga(1), vaga(2, modalidade="home office", salario=None, prazo=None, atencao="")])
    n = avisar.enviar(HOJE)
    t1, t2 = recebidas[0]["text"], recebidas[1]["text"]
    tudo.append(conferir("envia para a conversa certa, com botão da vaga", n == 2 and recebidas[0]["chat_id"] == 777 and recebidas[0]["reply_markup"]["inline_keyboard"][0][0]["url"] == "https://exemplo.test/1"))
    tudo.append(conferir("sinais como & e < não quebram a mensagem", "&lt;UTI&gt; &amp; CTI" in t1 and not re.search(r"<(?!/?b>)", t1)))
    tudo.append(conferir("dados da vaga corretos", "Recife (PE), híbrido" in t1 and "R$ 5.000" in t1 and "11/01/2027" in t1 and "Home office" in t2 and "não informado" in t2 and "Atenção" not in t2))
    recebidas.clear()
    tudo.append(conferir("não envia a mesma vaga duas vezes", avisar.enviar(HOJE) == 0 and not recebidas))

    preparar([vaga(i) for i in range(10, 17)], {"gupy:1": "2026-12-30T07:50", "gupy:2": "2026-12-30T07:50", "gupy:3": "2026-12-29T18:00"})
    tudo.append(conferir("respeita 5 por busca, contando o que já foi", avisar.enviar(HOJE) == 3 and avisar.enviar(HOJE) == 0))
    tudo.append(conferir("o que sobrou vai na busca seguinte, no mesmo dia", avisar.enviar(NOITE) == 4 and avisar.enviar(NOITE) == 0))
    preparar([vaga(i) for i in range(10, 23)])
    tudo.append(conferir("rodar de novo logo depois não dobra o limite, e nada se repete", [avisar.enviar(d) for d in (HOJE, HOJE, NOITE, NOITE.replace(hour=19), HOJE + dt.timedelta(days=1))] == [5, 0, 5, 0, 3]
                         and len({r["text"] for r in recebidas}) == 13))
    preparar([vaga(60, nota=85), vaga(61, nota=84)])
    n, (a, b) = avisar.enviar(HOJE), recebidas
    botao = lambda r: r["reply_markup"]["inline_keyboard"][0][0]
    tudo.append(conferir("nota 85 ganha faixa e botão próprio, com os dados da vaga inteiros", n == 2 and "VAGA EXCEPCIONAL" in a["text"].split("85 pontos")[0] and "Recife (PE), híbrido" in a["text"]
                         and "excepcional" in botao(a)["text"] and botao(a)["url"] == "https://exemplo.test/60" and not re.search(r"<(?!/?b>)", a["text"])))
    tudo.append(conferir("nota 84 sai no formato comum", "EXCEPCIONAL" not in b["text"] and botao(b)["text"] == "Abrir vaga"))
    tudo.append(conferir("só a de nota 85 é fixada, na conversa certa", fixadas == [dict(chat_id=777, message_id=1001)]))
    preparar([vaga(62, nota=95), vaga(63)])
    estado["modo"], aviso = "não fixa", io.StringIO()
    with contextlib.redirect_stdout(aviso):
        n = avisar.enviar(HOJE)
    tudo.append(conferir("se não der para fixar, avisa, manda as outras e não repete", n == 2 and "não deu para fixar" in aviso.getvalue() and CHAVE not in aviso.getvalue() and avisar.enviar(HOJE) == 0 and len(recebidas) == 2))
    longa = avisar.montar(vaga(64, nota=99, titulo="T" * 400, combina="c" * 3000, atencao="a" * 3000))
    tudo.append(conferir("mensagem de destaque cabe no limite do Telegram", len(longa) < 4096))
    preparar([vaga(30, prazo="2026-12-29")])
    tudo.append(conferir("inscrição encerrada não vira alerta", avisar.enviar(HOJE) == 0))

    preparar([vaga(40), vaga(41), vaga(42)])
    estado["modo"] = "cai no segundo"
    m = erro_de(avisar.enviar, HOJE)
    marcados = set(json.loads((avisar.DADOS / "enviados.json").read_text(encoding="utf-8")))
    estado["modo"] = "normal"
    tudo.append(conferir("queda no meio: guarda o que foi e manda só o resto depois", "Sem conexão" in m and marcados == {"gupy:40"} and avisar.enviar(HOJE) == 2 and len(recebidas) == 3))

    preparar([vaga(50)])
    estado["modo"] = "devagar"
    tudo.append(conferir("espera quando o Telegram pede calma", avisar.enviar(HOJE) == 1))
    preparar([vaga(51)])
    estado["modo"] = "bloqueado"
    m = erro_de(avisar.enviar, HOJE)
    tudo.append(conferir("bot bloqueado gera aviso claro e mantém pendente", "Desbloquear" in m and len(avisar.pendentes(HOJE)[0]) == 1))
    tudo.append(conferir("a chave nunca aparece na tela", CHAVE not in tela.getvalue() and CHAVE not in m))

print(f"\n{sum(tudo)} de {len(tudo)} passaram")
sys.exit(0 if all(tudo) else 1)
