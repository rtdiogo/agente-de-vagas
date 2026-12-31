"""Confere a cópia datada e a limpeza numa pasta temporária. Não toca na pasta do usuário nem na Lixeira."""
import datetime as dt
import json
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
import copia  # noqa: E402

CASOS = []
conferir = lambda nome, ok: CASOS.append((nome, bool(ok)))
with tempfile.TemporaryDirectory() as tmp:
    pasta, dados = pathlib.Path(tmp) / "copias", pathlib.Path(tmp) / "dados"
    dados.mkdir()
    regra, removidas = dict(pasta=str(pasta), a_partir_das=17, guardar_dias=10), []

    def lixeira(arq):
        removidas.append(arq.name)
        arq.unlink()
        return True
    copia.para_lixeira = lixeira
    grava = lambda destino: destino.write_text("planilha")
    rodar = lambda quando, consulta=None: copia.salvar(regra, dados, consulta or quando.date(), grava, quando)
    nomes = lambda: {a.name for a in pasta.iterdir()} if pasta.exists() else set()

    rodar(dt.datetime(2026, 12, 30, 8, 5))
    conferir("busca antes do horário não gera cópia", not nomes())
    rodar(dt.datetime(2026, 12, 30, 18, 5))
    conferir("busca da noite gera cópia com dia, mês e ano", nomes() == {"VAGAS 30-12-2026.xlsx"})
    (pasta / "VAGAS 30-12-2026.xlsx").write_text("anotado")
    rodar(dt.datetime(2026, 12, 30, 19, 7))
    conferir("não passa por cima da cópia que já existe", (pasta / "VAGAS 30-12-2026.xlsx").read_text() == "anotado" and "VAGAS 30-12-2026 19h07.xlsx" in nomes())
    msg = rodar(dt.datetime(2026, 12, 31, 18, 5), dt.date(2026, 12, 30))
    conferir("sem consulta no dia, não cria cópia com data errada", "não foi salva" in msg and "VAGAS 31-12-2026.xlsx" not in nomes())
    # Arquivos do usuário, inclusive um com nome igual ao padrão, mas que o agente não criou.
    for n in ("VAGAS.xlsx", "Controle 2020.xlsx", "VAGAS 01-01-2020.xlsx"):
        (pasta / n).write_text("do usuário")
    rodar(dt.datetime(2027, 1, 9, 18, 5))
    conferir("com exatos 10 dias a cópia fica", not removidas)
    rodar(dt.datetime(2027, 1, 10, 18, 5))
    conferir("com 11 dias as cópias saem", sorted(removidas) == ["VAGAS 30-12-2026 19h07.xlsx", "VAGAS 30-12-2026.xlsx"])
    conferir("arquivos do usuário não são tocados", {"VAGAS.xlsx", "Controle 2020.xlsx", "VAGAS 01-01-2020.xlsx"} <= nomes())
    conferir("a lista guarda só o que ainda existe", json.loads((dados / "copias.json").read_text(encoding="utf-8")) == ["VAGAS 09-01-2027.xlsx", "VAGAS 10-01-2027.xlsx"])
    copia.para_lixeira = lambda arq: False
    msg = rodar(dt.datetime(2027, 1, 20, 18, 5))
    conferir("cópia aberta no Excel fica e tenta de novo depois", "Não deu para remover" in msg and "VAGAS 09-01-2027.xlsx" in json.loads((dados / "copias.json").read_text(encoding="utf-8")))
for nome, ok in CASOS:
    print("ok   " if ok else "FALHA", nome)
print(f"{sum(ok for _, ok in CASOS)} de {len(CASOS)} passaram")
sys.exit(any(not ok for _, ok in CASOS))
