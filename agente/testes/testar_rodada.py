"""Confere a rodada inteira numa pasta temporária, com vagas falsas. Uso: python agente/testes/testar_rodada.py"""
import contextlib
import datetime as dt
import io
import json
import pathlib
import sys
import tempfile

from apoio import ANUNCIO, RAIZ, exemplo, pf, vaga  # noqa: E402
import planilha  # noqa: E402
import rodar  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

pf.ARQUIVO = RAIZ / "exemplos" / "enfermagem.json"


def rodada(vagas):
    rodar.coleta.coletar = lambda *a: ([dict(v) for v in vagas], {f: dict(buscas=1, falhas=[], vagas=len(vagas)) for f in ("Gupy", "Sólides", "Indeed")})
    sys.argv = ["rodar.py"]
    with contextlib.redirect_stdout(io.StringIO()):
        rodar.principal()
    return {r[planilha.POS["Código"] - 1].value: r for r in load_workbook(rodar.SAIDA)["Vagas"].iter_rows(min_row=5) if r[0].value}


def col(linha, nome):
    return linha[planilha.POS[nome] - 1].value


def conferir(nome, ok):
    print(("ok    " if ok else "FALHA ") + nome)
    return ok


tudo = []
with tempfile.TemporaryDirectory() as tmp:
    rodar.AQUI, rodar.DADOS, rodar.SAIDA = pathlib.Path(tmp), pathlib.Path(tmp) / "dados", pathlib.Path(tmp) / "VAGAS.xlsx"
    a, b = vaga("gupy:1", "Enfermeiro"), vaga("gupy:2", "Enfermeiro Sênior")
    l = rodada([a, b, vaga("gupy:3", "Técnico de Enfermagem"), vaga("gupy:4", "Estágio em Enfermagem")])
    tudo.append(conferir("entram só as aplicáveis", set(l) == {"gupy:1", "gupy:2"}))

    wb = load_workbook(rodar.SAIDA)
    ws = wb["Vagas"]
    for r in range(5, 7):
        if ws.cell(r, planilha.POS["Código"]).value == "gupy:1":
            ws.cell(r, planilha.POS["Andamento"]).value, ws.cell(r, planilha.POS["Suas anotações"]).value = "Aplicada", "Enviei em 02/01"
    wb.save(rodar.SAIDA)
    l = rodada([a, b])
    tudo.append(conferir("anotação preservada na rodada seguinte", (col(l["gupy:1"], "Andamento"), col(l["gupy:1"], "Suas anotações")) == ("Aplicada", "Enviei em 02/01")))
    l = rodada([b])
    tudo.append(conferir("vaga aplicada continua mesmo fora do ar", "gupy:1" in l and "não apareceu" in col(l["gupy:1"], "Ponto de atenção")))
    l = rodada([b])
    tudo.append(conferir("aviso de fora do ar não se repete", col(l["gupy:1"], "Ponto de atenção").count("não apareceu") == 1))
    l = rodada([a, vaga("solides:9", "ENFERMEIRO", fonte="Sólides")])
    tudo.append(conferir("mesma vaga em dois sites vira uma só", "solides:9" not in l and "gupy:1" in l))
    l = rodada([vaga("solides:9", "ENFERMEIRO", fonte="Sólides"), b])
    tudo.append(conferir("duas vagas parecidas do mesmo site ficam separadas",
                         len({"gupy:7", "gupy:8"} & set(rodada([vaga("gupy:7", "[UTI] Enfermeiro Pleno"), vaga("gupy:8", "[Bloco] Enfermeiro Pleno", texto=ANUNCIO + " Outra equipe.")]))) == 2))

    (pathlib.Path(tmp) / "empresas.json").write_text(json.dumps({"empresas": [dict(nome="Rede Boa", apelidos=["rede boa"], selo=8, porte=7, sem_crise=5, afinidade=5, observacao="", ressalva=None,
                                                                checada_em=dt.date.today().isoformat(), fontes=[])]}), encoding="utf-8")
    otima = vaga("gupy:20", "Enfermeiro UTI", empresa="Rede Boa")
    pendentes = lambda: [x["id"] for x in json.loads((rodar.DADOS / "alertas.json").read_text(encoding="utf-8"))]
    rodada([otima])
    rodada([otima])
    tudo.append(conferir("alerta continua pendente até ser enviado", pendentes() == ["gupy:20"]))
    (rodar.DADOS / "enviados.json").write_text('["gupy:20"]', encoding="utf-8")
    rodada([otima])
    tudo.append(conferir("alerta enviado não se repete", pendentes() == []))

    abas = load_workbook(rodar.SAIDA).sheetnames
    tudo.append(conferir("uma aba para cada área, e a de vagas de fora só para quem quer", abas == ["Vagas", "Enfermagem", "Auditoria em saúde", "Empresas", "Fora da lista", "Fontes"]))

    antes = rodar.SAIDA.read_bytes()
    rodar.coleta.coletar = lambda *a: ([], {"Gupy": dict(buscas=1, falhas=["erro"], vagas=0)})
    try:
        rodar.principal()
        parou = False
    except SystemExit:
        parou = True
    tudo.append(conferir("site fora do ar não apaga a planilha", parou and rodar.SAIDA.read_bytes() == antes))

    rodar.coleta.coletar = lambda *a: ([dict(b)], {f: dict(buscas=1, falhas=[], vagas=1) for f in ("Gupy", "Sólides", "Indeed")})
    if sys.platform == "win32":  # nos outros sistemas, um arquivo aberto pode ser trocado
        with rodar.SAIDA.open("rb"):  # no Windows, arquivo aberto não pode ser substituído, como no Excel
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    rodar.principal()
                msg = ""
            except SystemExit as e:
                msg = str(e)
        tudo.append(conferir("planilha aberta no Excel gera aviso claro", "Feche o VAGAS.xlsx" in msg and rodar.SAIDA.read_bytes() == antes and not list(pathlib.Path(tmp).glob("~novo*"))))

print(f"\n{sum(tudo)} de {len(tudo)} passaram")
sys.exit(0 if all(tudo) else 1)
