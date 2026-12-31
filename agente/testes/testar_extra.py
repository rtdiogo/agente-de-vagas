"""Confere os sites acrescentados pela pessoa, com páginas falsas. Uso: python agente/testes/testar_extra.py"""
import contextlib
import io
import json
import pathlib
import tempfile
import urllib.error

from apoio import HOJE, conferir, exemplo, fim, pf, pronto
import coleta_extra as ce
import nota

ce.PAUSA = 0
OUTROS = [dict(nome="Site do Ramo", enderecos=["https://www.ramo.com.br/vagas-de-{busca}"], automatico=True),
          dict(nome="Fechado", enderecos=["https://fechado.com/busca?q={busca}&l=Brasil"], automatico=False)]
P = pronto("enfermagem", sites={"outros": OUTROS})

# ---------- Perfil ----------
erros = lambda *outros: " ".join(pf.conferir({**exemplo("enfermagem"), "sites": {"outros": list(outros)}}))
conferir("sites acrescentados são aceitos", erros(*OUTROS) == "")
conferir("avisa sobre site que já está na busca ou repetido", "já está" in erros(dict(OUTROS[0], nome="gupy")) and "já está" in erros(OUTROS[0], OUTROS[0]))
conferir("avisa sobre endereço errado", all("https" in erros(dict(nome="X", enderecos=x)) for x in ("https://a.com", [], ["http://a.com/{busca}"], ["https://localhost/x"], ["a.com"])))
conferir("cargo entra no endereço com hífen no caminho e + na consulta", pf.com_termo("https://a.com/vagas-de-{busca}", "Analista Tributário") == "https://a.com/vagas-de-analista-tributario"
         and pf.com_termo("https://a.com/b?q={busca}", "analista fiscal") == "https://a.com/b?q=analista+fiscal")
b = pf.buscas(P)
conferir("só o site automático entra na coleta", "https://www.ramo.com.br/vagas-de-enfermeiro-uti" in b["Site do Ramo"] and "Fechado" not in b)
conferir("o outro vira link para a pessoa abrir", ("Fechado", "enfermeiro uti", "https://fechado.com/busca?q=enfermeiro+uti&l=Brasil") in pf.para_abrir(P) and all(x[0] == "Fechado" for x in pf.para_abrir(P)))
sem = pronto("enfermagem", sites={"outros": [dict(nome="Hospital", enderecos=["https://hospital.com.br/vagas"], automatico=True), dict(nome="Sem marca", enderecos=["https://b.com/{busca}"])]})
conferir("endereço sem {busca} é aberto uma vez; sem \"automatico\", só vira link", pf.buscas(sem)["Hospital"] == ["https://hospital.com.br/vagas"] and "Sem marca" not in pf.buscas(sem) and pf.para_abrir(sem))

# ---------- Regras para robôs ----------
R = ce.regras("User-agent: Outro\nDisallow: /\n\nUser-agent: *\nDisallow: /busca # nota\nAllow: /busca/publica\nDisallow: /*?pagina=\nDisallow: /*.pdf$\nDisallow:\n")
pode = lambda c, r=R: ce.permitido("https://a.com" + c, r)
conferir("obedece ao robots.txt", pode("/vagas") and not pode("/busca/x") and pode("/busca/publica/1") and not pode("/vagas?pagina=2") and not pode("/a.pdf") and pode("/a.pdf.html"))
conferir("regra com o nome do agente vale mais que a geral", not pode("/x", ce.regras("User-agent: *\nAllow: /\nUser-agent: Agente-de-Vagas\nDisallow: /")))
conferir("grupo com vários nomes vale para todos", not pode("/x", ce.regras("User-agent: a\nUser-agent: *\nDisallow: /")))

# ---------- Páginas ----------
ANUNCIO = {"@type": "JobPosting", "title": "Enfermeiro(a) UTI", "hiringOrganization": {"name": "Hospital Exemplo"}, "datePosted": HOJE.isoformat() + "T10:00:00", "validThrough": "31/12/2099", "employmentType": ["FULL_TIME"],
           "description": "<p>Assistência ao paciente em terapia intensiva.</p><p>Requisitos: COREN ativo.</p>", "jobLocation": [{"address": {"addressLocality": "Recife", "addressRegion": "PE", "addressCountry": "BR"}}],
           "baseSalary": {"currency": "BRL", "value": {"minValue": 5000, "maxValue": "6000.00", "unitText": "MONTH"}}}
pagina = lambda x: f'<html><script type="application/ld+json">{json.dumps({"@graph": [{"@type": "WebSite"}, x]})}</script></html>'
LISTA = """<a href="/vagas/1/enfermeiro-uti?utm_source=x#topo"><h2>Enfermeiro UTI</h2><span>Hospital, vendas e mais</span></a><a href="https://www.ramo.com.br/vagas/2/enfermeiro">Ver vaga</a>
<a href="/vagas-de-enfermeiro-em-recife">Vagas de Enfermeiro em Recife</a><a href="/vagas/3/motorista">Motorista</a><a href="/privado/4/enfermeiro">Enfermeiro</a><a href="https://outro.com/enfermeiro">Enfermeiro</a><a href="mailto:x@y.z">Enfermeiro</a>"""
SITE = {"https://www.ramo.com.br/robots.txt": "User-agent: *\nDisallow: /privado", "https://www.ramo.com.br/vagas-de-enfermeiro": LISTA, "https://www.ramo.com.br/vagas/1/enfermeiro-uti": pagina(ANUNCIO),
        "https://www.ramo.com.br/vagas/2/enfermeiro": pagina(dict(ANUNCIO, title="Enfermeiro", jobLocationType="TELECOMMUTE", employmentType="TEMPORARY")), "https://www.ramo.com.br/vagas-de-enfermeiro-em-recife": "<html>lista</html>"}
abertas = []


def baixar(url, tentativas=3):
    abertas.append(url)
    if url not in SITE:
        raise urllib.error.HTTPError(url, 404, "não existe", {}, None)
    return SITE[url]


ce.baixar = baixar
serve = lambda t: bool(pf.area_do_titulo(t, P)[0])
conhecidas = {}
vagas = ce.buscar("https://www.ramo.com.br/vagas-de-enfermeiro", None, "Site do Ramo", serve, conhecidas)
v = vagas[0]
conferir("lê as vagas do site e deixa de fora listas, outros cargos e outros sites", [x["titulo"] for x in vagas] == ["Enfermeiro(a) UTI", "Enfermeiro"])
conferir("não abre endereço proibido, de fora ou de outro cargo", not any("privado" in u or "outro.com" in u or "motorista" in u for u in abertas))
conferir("traz empresa, local, data, salário e texto", (v["empresa"], v["cidade"], v["uf"], v["publicada"], v["salario"], v["prazo"], v["mundo"], v["fonte"]) == ("Hospital Exemplo", "Recife", "PE", HOJE.isoformat(), 6000, None, False, "Site do Ramo") and "COREN" in v["texto"] and "utm" not in v["url"])
conferir("lê home office e contrato", vagas[1]["modalidade"] == "home office" and vagas[1]["contratos"] == ["temporário"])
conferir("a vaga recebe nota como as outras", nota.motivo_fora(v, HOJE, P) is None and nota.avaliar(v, P, [], HOJE)["nota"] > 0)
abertas.clear()
de_novo = ce.buscar("https://www.ramo.com.br/vagas-de-enfermeiro", None, "Site do Ramo", serve, conhecidas)
conferir("não abre de novo o que já leu", len(de_novo) == 2 and abertas == ["https://www.ramo.com.br/vagas-de-enfermeiro"])
estrangeira = ce.ler_anuncio("X", "https://a.com/1", dict(ANUNCIO, jobLocation={"address": {"addressLocality": "Lisboa", "addressCountry": {"name": "PT"}}}))
conferir("vaga de outro país não passa por brasileira", estrangeira["mundo"] and nota.motivo_fora(estrangeira, HOJE, P) == "Não aceita quem mora no Brasil")
conferir("cidade não informada fica vazia", ce.ler_anuncio("X", "https://a.com/1", dict(ANUNCIO, jobLocation={"address": {"addressLocality": "Localização não informada"}}))["cidade"] == "")
conferir("anúncio em inglês conta como vaga de fora", ce.ler_anuncio("X", "https://a.com/1", dict(ANUNCIO, title="Nurse", description="You will work with our team and the patients in the hospital. Requirements: experience with intensive care and fluent English for the role."))["mundo"])
conferir("anúncio incompleto não derruba a leitura", ce.ler_anuncio("X", "https://a.com/1", {"title": "Enfermeiro", "baseSalary": "a combinar", "jobLocation": "Recife", "hiringOrganization": "Hospital"})["empresa"] == "Hospital")

# ---------- Limites ----------
muitos = "".join(f'<a href="/v/{n}">Enfermeiro</a>' for n in range(20))
SITE |= {"https://www.ramo.com.br/muitas": muitos, "https://www.ramo.com.br/outras": muitos, **{f"https://www.ramo.com.br/v/{n}": pagina(ANUNCIO) for n in range(20)}}
lidas = {}
conferir("abre poucos anúncios por busca e deixa o resto para depois", len(ce.buscar("https://www.ramo.com.br/muitas", None, "Limite", serve, lidas)) == ce.MAX_POR_BUSCA
         and len(ce.buscar("https://www.ramo.com.br/outras", None, "Limite", serve, lidas)) == 2 * ce.MAX_POR_BUSCA)
ce.ABERTAS["Limite"] = ce.MAX_POR_SITE
abertas.clear()
conferir("para no limite do site, sem perder o que já leu", len(ce.buscar("https://www.ramo.com.br/muitas", None, "Limite", serve, lidas)) == 2 * ce.MAX_POR_BUSCA and len(abertas) == 1)


def cheio(url, tentativas=3):
    if url.endswith("/v/2"):
        abertas.append(url)
        raise urllib.error.HTTPError(url, 403, "pare", {}, None)
    return baixar(url)


ce.baixar = cheio
abertas.clear()
parcial = ce.buscar("https://www.ramo.com.br/muitas", None, "Bravo", serve, {})
conferir("se o site recusa no meio, para na hora e fica com o que leu", len(parcial) == 2 and abertas[-1].endswith("/v/2"))
abertas.clear()
try:
    ce.buscar("https://www.ramo.com.br/outras", None, "Bravo", serve, {})
    conferir("depois da recusa, não insiste nesta rodada", False)
except RuntimeError as erro:
    conferir("depois da recusa, não insiste nesta rodada", "próxima rodada" in str(erro) and not abertas)
ce.baixar = baixar

with tempfile.TemporaryDirectory() as tmp:
    pasta = pathlib.Path(tmp)
    (pasta / "coleta.json").write_text(json.dumps(dict(vagas=vagas)), encoding="utf-8")
    abertas.clear()
    t = ce.tarefas({"Site do Ramo": ["https://www.ramo.com.br/vagas-de-enfermeiro"]}, P, pasta)
    conferir("reaproveita o que leu na rodada anterior", len(t[0][1](t[0][2], None)) == 2 and not any("/vagas/" in u for u in abertas))
conferir("sem sites acrescentados, nada muda", ce.tarefas(pf.buscas(pronto("enfermagem")), pronto("enfermagem"), pathlib.Path("nao-existe")) == [] and pf.para_abrir(pronto("enfermagem")) == [])

# ---------- Teste do site, na entrevista ----------
ce.ROBOS.clear()
SITE |= {"https://fechado.com/robots.txt": "User-agent: *\nDisallow: /", "https://semdados.com/x": '<a href="/1">Enfermeiro</a>', "https://semdados.com/1": "<html></html>"}


def testar(*a):
    with contextlib.redirect_stdout(io.StringIO()) as saida:
        return ce.testar(*a), saida.getvalue()


conferir("o teste reconhece site que dá para ler", testar("https://www.ramo.com.br/vagas-de-{busca}", "enfermeiro")[0] and "DÁ para" in testar("https://www.ramo.com.br/vagas-de-{busca}", "enfermeiro")[1])
r = testar("https://fechado.com/busca?q={busca}", "enfermeiro")
conferir("o teste recusa site que proíbe robôs", not r[0] and "não permite robôs" in r[1] and "false" in r[1])
r = testar("https://nao-existe.com/x", "enfermeiro")
conferir("recusa passageira pede para tentar de novo, sem descartar o site", not r[0] and "teste de novo" in r[1] and "NÃO dá" not in r[1])
r = testar("https://semdados.com/x", "enfermeiro")
conferir("o teste recusa site sem dados que o agente leia", not r[0] and "formato padrão" in r[1])
fim()
