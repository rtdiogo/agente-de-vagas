"""Testa o que a rodada automática usa: importação do Indeed, registro de empresas, planilha aberta e site com falha."""
import contextlib
import datetime as dt
import io
import json
import pathlib
import sys
import tempfile

from apoio import ANUNCIO, HOJE, RAIZ, exemplo, pf, pronto, vaga  # noqa: E402
import avisar  # noqa: E402
import coleta  # noqa: E402
import indeed  # noqa: E402
import nota  # noqa: E402
import registrar  # noqa: E402
import rodar  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

pf.ARQUIVO = RAIZ / "exemplos" / "enfermagem.json"
PERFIL = pronto("enfermagem")
MES = {i: m for m, i in indeed.MESES.items()}
em = lambda dias: (lambda d: f"{MES[d.month]} {d.day:02d}, {d.year}")(HOJE - dt.timedelta(days=dias))
TEXTO = ANUNCIO


def achado(n, titulo, empresa="Empresa Boa", local="Recife, PE", dias=2, tipo="Full-time"):
    return (f"**Job Title:** {titulo}\n            **Job Id:** JOBSEARCH_{n}\n            **Company:** {empresa}\n            **Location:** {local}\n            **Posted on:** {em(dias)}\n"
            f"            **Job Type:** {tipo}\n            **Compensation:** N/A\n            **View Job URL:** https://to.indeed.com/aa{n}\n            \n")


def detalhe(n, titulo, local="Recife, PE", dias=2, texto=TEXTO):
    return (f"### {titulo}\n        **View Job URL:** https://to.indeed.com/bb{n}\n        **Job Id:** JOBSEARCH_{n}\n        **Company:** None\n        **Location:** {local}\n"
            f"        **Posted on:** {em(dias)}\n        **Job Type:** None\n        **Compensation:** None\n\n        {texto}")


def sessao(arq, trocas):
    """Imita o registro de uma sessão do Claude."""
    linhas = []
    for i, (ferramenta, resposta) in enumerate(trocas):
        linhas.append(dict(message=dict(content=[dict(type="tool_use", id=f"t{i}", name=ferramenta, input={})])))
        linhas.append(dict(message=dict(content=[dict(type="tool_result", tool_use_id=f"t{i}", content=[dict(type="text", text=json.dumps(dict(result=resposta)))])])))
    arq.write_text("\n".join(json.dumps(x) for x in linhas) + '\n{"message": {"content": [{"type": "tool_result", "tool_use', encoding="utf-8")


def conferir(nome, ok):
    print(("ok    " if ok else "FALHA ") + nome)
    return ok


def calado(f, *a):
    """Devolve o que foi impresso e a mensagem de saída, se houver."""
    fora, msg = io.StringIO(), ""
    with contextlib.redirect_stdout(fora), contextlib.redirect_stderr(fora):
        try:
            f(*a)
        except SystemExit as e:
            msg = str(e)
    return fora.getvalue(), msg


tudo = []
BUSCA, ABRIR = "mcp__indeed__search_jobs", "mcp__indeed__get_job_details"
with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp)
    dados, reg = tmp / "dados", tmp / "sessao.jsonl"
    dados.mkdir()
    for m in (indeed, registrar, rodar, avisar):
        m.DADOS = dados
    rodar.SAIDA = tmp / "VAGAS.xlsx"
    guardado = lambda: {v["titulo"]: v for v in json.loads((dados / "indeed.json").read_text(encoding="utf-8"))}

    # ---------- Indeed ----------
    busca = "\n".join([achado(1, "Enfermeiro UTI"), achado(2, "Técnico de Enfermagem"), achado(3, "Enfermeiro Auditor", tipo="Autônomo / PJ"), achado(4, "Enfermeiro Chefe", dias=90), achado(5, "Recepcionista")])
    sessao(reg, [(BUSCA, busca), ("mcp__outro__search_jobs", "**Job Title:** Enfermeiro gringo")])
    r = indeed.importar(reg, HOJE, PERFIL)
    tudo.append(conferir("pede detalhes só da vaga que interessa", [n for n, _ in r["faltam"]] == ["JOBSEARCH_1"] and r["buscas"] == 1))
    sessao(reg, [(BUSCA, busca), (ABRIR, detalhe(1, "Enfermeiro UTI"))])
    r = indeed.importar(reg, HOJE, PERFIL)
    v = guardado()["Enfermeiro UTI"]
    tudo.append(conferir("guarda texto, empresa e data certos", (v["empresa"], v["texto"], v["publicada"]) == ("Empresa Boa", TEXTO, (HOJE - dt.timedelta(days=2)).isoformat()) and not r["faltam"]))
    sessao(reg, [(BUSCA, achado(77, "Enfermeiro UTI", dias=0))])
    r = indeed.importar(reg, HOJE, PERFIL)
    tudo.append(conferir("vaga já conhecida não é aberta de novo e mantém o texto", not r["faltam"] and guardado()["Enfermeiro UTI"]["texto"] == TEXTO and guardado()["Enfermeiro UTI"]["publicada"] == HOJE.isoformat()))
    lidas = {v["titulo"]: v for v in coleta.ler_indeed(dados / "indeed.json")}
    tudo.append(conferir("a vaga guardada entra na nota", nota.motivo_fora(lidas["Enfermeiro UTI"], HOJE, PERFIL) is None))
    sessao(reg, [(BUSCA, achado(3, "Enfermeiro Auditor", tipo="Autônomo / PJ"))])
    tudo.append(conferir("quem aceita PJ recebe a vaga PJ", not indeed.importar(reg, HOJE, PERFIL)["faltam"] and indeed.importar(reg, HOJE, pronto("enfermagem", contratos=["CLT", "PJ"]))["faltam"] != []))
    sessao(reg, [])
    antes = (dados / "indeed.json").read_bytes()
    tudo.append(conferir("sem busca na sessão, não mexe no que havia", indeed.importar(reg, HOJE, PERFIL) is None and (dados / "indeed.json").read_bytes() == antes))

    # ---------- Empresa e conferência ----------
    registrar.AQUI = rodar.AQUI = avisar.AQUI = tmp
    n = 0  # quem começa não tem nenhuma empresa cadastrada
    ficha = ["empresa", "Empresa Boa", "--selo", "8", "--porte", "7", "--sem-crise", "5", "--afinidade", "5", "--observacao", "Teste.", "--fonte", "https://exemplo.test"]
    calado(registrar.principal, ficha)
    calado(registrar.principal, ficha)
    e = json.loads((tmp / "empresas.json").read_text(encoding="utf-8"))["empresas"]
    tudo.append(conferir("empresa cadastrada uma vez só", len(e) == n + 1 and e[-1]["checada_em"] == HOJE.isoformat() and e[-1]["fontes"] == ["https://exemplo.test"]))
    ruim = calado(registrar.principal, ["empresa", "Outra", "--selo", "9", "--porte", "7", "--sem-crise", "5", "--afinidade", "5", "--observacao", "x"])
    tudo.append(conferir("pontos fora da faixa são recusados", ruim[1] == "2" and len(json.loads((tmp / "empresas.json").read_text(encoding="utf-8"))["empresas"]) == n + 1))

    # ---------- Rodada ----------
    enviadas, fixadas = [], []
    avisar.abrir = lambda: ("chave", 1)

    def telegram(chave, metodo, **d):
        if metodo == "pinChatMessage":
            return fixadas.append(d["message_id"])
        enviadas.append(d["text"])
        return dict(message_id=len(enviadas))

    avisar.chamar = telegram
    avisar.time.sleep = lambda s: None
    boa = dict(id="gupy:1", fonte="Gupy", titulo="Enfermeiro de UTI", empresa="Empresa Boa", cidade="", uf="", modalidade="home office", contratos=["CLT"], salario=None, beneficios=[],
               publicada=HOJE.isoformat(), prazo=None, url="https://exemplo.test/1", texto=TEXTO, pcd=False, tipo=None)
    comum = dict(boa, id="gupy:2", titulo="Enfermeiro Domiciliar", empresa="Outra")
    rel = lambda **falhas: {f: dict(buscas=1, falhas=falhas.get(f, []), vagas=0) for f in ("Gupy", "Sólides", "Indeed")}
    na_planilha = lambda: {r[0].value for r in load_workbook(rodar.SAIDA)["Vagas"].iter_rows(min_row=5)} - {None}

    def rodada(vagas, relatorio, *opcoes):
        rodar.coleta.coletar = lambda *a: ([dict(v) for v in vagas], relatorio)
        sys.argv = ["rodar.py", *opcoes]
        return calado(rodar.principal)

    rodada([comum], rel())
    def aberta(*a, **k):
        raise PermissionError

    gravar, rodar.planilha.gravar = rodar.planilha.gravar, aberta  # no Windows, planilha aberta no Excel não pode ser substituída
    t, msg = rodada([comum, boa], rel(), "--avisar")
    rodar.planilha.gravar = gravar
    tudo.append(conferir("com a planilha aberta, o alerta sai do mesmo jeito", len(enviadas) == 1 and "Enfermeiro de UTI" in enviadas[0] and "aberta no Excel" in t and not msg))
    tudo.append(conferir("a planilha é atualizada na rodada seguinte", "Enfermeiro de UTI" not in na_planilha() and not rodada([comum, boa], rel(), "--avisar")[1] and "Enfermeiro de UTI" in na_planilha()))
    tudo.append(conferir("sem vaga nova, nenhuma mensagem", len(enviadas) == 1))
    nota_boa = next(v["nota"] for v in json.loads((dados / "vagas.json").read_text(encoding="utf-8")) if v["id"] == "gupy:1")
    tudo.append(conferir("na rodada completa, nota 85 ou mais sai com destaque e fixada uma vez", nota_boa >= 85 and "VAGA EXCEPCIONAL" in enviadas[0] and fixadas == [1]))
    t, _ = rodada([dict(comum, fonte="Sólides", id="solides:5", titulo="Enfermeiro do Trabalho")], rel(Gupy=["fora do ar"]), "--avisar")
    tudo.append(conferir("site com falha mantém as vagas da rodada anterior", {"Enfermeiro de UTI", "Enfermeiro Domiciliar", "Enfermeiro do Trabalho"} <= na_planilha() and "2 vagas mantidas" in t))

    nova = dict(boa, id="gupy:3", titulo="Enfermeiro Hospitalar", url="https://exemplo.test/3")
    rodada([comum, boa, nova], rel())
    t, _ = calado(registrar.principal, ["conferir"])
    tudo.append(conferir("mostra para conferência só o alerta ainda não enviado", "gupy:3" in t and "gupy:1\n" not in t and TEXTO[:60] in t and "1 alerta(s)" in t))
    calado(registrar.principal, ["vaga", "gupy:3", "--combina", "Teste.", "--atencao", "É PJ.", "--ressalva", "Não é CLT"])
    rodada([comum, boa, nova], rel(), "--avisar")
    tudo.append(conferir("ressalva registrada na conferência segura o alerta", len(enviadas) == 1))

print(f"\n{sum(tudo)} de {len(tudo)} passaram")
sys.exit(0 if all(tudo) else 1)
