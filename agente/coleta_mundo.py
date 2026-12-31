"""Busca vagas remotas abertas ao Brasil ou à América Latina, em sites internacionais e nas páginas de empresas.

Usa só portas públicas que os próprios sites oferecem. Cada vaga sai no formato de coleta.py, com estes campos a mais:
mundo (True), moeda, faixa (mínimo, máximo, período), locais (países aceitos) e contrato.
"""
import datetime as dt
import html
import json
import re
import threading
import time
import urllib.error
import urllib.parse
from functools import partial
import xml.etree.ElementTree as ET

from coleta import UFS, baixar, limpar
from perfil import area_do_titulo, sem_acento

PERIODOS = {"annual": "ano", "yearly": "ano", "year": "ano", "monthly": "mês", "month": "mês", "hourly": "hora", "hour": "hora", "weekly": "semana", "daily": "dia"}


def pegar(url, tentativas=3):
    return json.loads(baixar(url, tentativas))


def dia(x):
    """Aceita data ISO ou segundos desde 1970."""
    if not x:
        return None
    return dt.datetime.fromtimestamp(x, dt.timezone.utc).date().isoformat() if isinstance(x, (int, float)) else str(x)[:10]


def vaga(fonte, num, titulo, empresa, url, texto, publicada, locais=(), faixa=None, moeda=None, contrato="", prazo=None, cidade="", uf="", modalidade="home office"):
    minimo, maximo, periodo = faixa or (None, None, None)
    tem = bool(minimo or maximo)
    # O salário em reais por mês já sai pronto; o resto da conversão fica em nota.py.
    # Faixa como "4.000 a 40.000" é erro de digitação do anúncio: vale o menor valor.
    if minimo and maximo and maximo > 4 * minimo:
        maximo = minimo
    mensal = (maximo or minimo) if tem and moeda == "BRL" and periodo == "mês" else None
    return dict(id=f"{sem_acento(fonte).replace(' ', '')}:{num}", fonte=fonte, titulo=html.unescape(titulo).strip(), empresa=html.unescape(empresa or "").strip(), cidade=cidade, uf=uf, modalidade=modalidade,
                contratos=["PJ"] if moeda in (None, "BRL") and re.search(r"contract|freelanc", contrato, re.I) else [], salario=mensal, beneficios=[], publicada=publicada, prazo=prazo, url=url, texto=limpar(texto),
                pcd=False, tipo=None, mundo=True, moeda=moeda if tem else None, faixa=[minimo, maximo, periodo] if tem else None, locais=list(locais), contrato=contrato or "")


# ---------- Sites de vagas ----------

def himalayas(termo, desde, max_paginas=6):
    vagas = []
    for p in range(1, max_paginas + 1):
        d = pegar("https://himalayas.app/jobs/api/search?" + urllib.parse.urlencode(dict(q=termo, country="BR", sort="recent", page=p)))
        for x in d["jobs"]:
            vagas.append(vaga("Himalayas", x["guid"].split("/companies/")[-1].replace("/jobs/", "/"), x["title"], x["companyName"], x["guid"], x.get("description") or x.get("excerpt"), dia(x.get("pubDate")),
                              x.get("locationRestrictions") or [], (x.get("minSalary"), x.get("maxSalary"), PERIODOS.get(x.get("salaryPeriod"), "ano")), x.get("currency"), x.get("employmentType"), dia(x.get("expiryDate"))))
        if len(d["jobs"]) < 20 or p * 20 >= d.get("totalCount", 0) or all((v["publicada"] or "") < desde for v in vagas[-20:]):
            break
        time.sleep(0.5)
    return vagas


def jobgether(termo, desde, max_paginas=2):
    """A busca pública não traz o texto do anúncio. A nota avisa que é preciso abrir a vaga."""
    vagas = []
    for p in range(1, max_paginas + 1):
        d = pegar("https://jobgether.com/astroapi/ai/jobs.json?" + urllib.parse.urlencode(dict(keyword=termo, locations="brazil", postedWithin=60, limit=25, page=p)))
        for x in d["jobs"]:
            m = re.match(r"([\d.]+)-([\d.]+) ([A-Z]{3})", x.get("salaryRange") or "")
            vagas.append(vaga("Jobgether", x["id"], x["title"], x["company"], x["url"], "", dia(x.get("postedAt")), [y.strip() for y in (x.get("location") or "").split(",") if y.strip()],
                              (float(m[1]), float(m[2]), "ano") if m else None, m[3] if m else None, x.get("contractType")))
        if not d["pagination"]["hasMore"]:
            break
        time.sleep(0.5)
    return vagas


FILA_WORKABLE = threading.Lock()  # o site recusa várias buscas ao mesmo tempo
RECUSOU = []  # depois da primeira recusa, não insiste mais nesta rodada


def workable(termo, desde, max_paginas=4):
    with FILA_WORKABLE:
        if RECUSOU:
            raise RuntimeError("o site pediu para esperar; as outras buscas ficam para a próxima rodada")
        try:
            return _workable(termo, max_paginas)
        except urllib.error.HTTPError as erro:
            if erro.code == 429:
                RECUSOU.append(termo)
            raise


def _workable(termo, max_paginas):
    vagas, marca = [], None
    for _ in range(max_paginas):
        q = dict(query=termo, location="Brazil", workplace="remote")
        d = pegar("https://jobs.workable.com/api/v1/jobs?" + urllib.parse.urlencode(dict(q, pageToken=marca) if marca else q), tentativas=1)
        for x in d["jobs"]:
            if x.get("workplace") != "remote":
                continue
            texto = "\n".join([x.get("description") or "", "<p>Requirements</p>" if x.get("requirementsSection") else "", x.get("requirementsSection") or "", "<p>Benefits</p>" if x.get("benefitsSection") else "", x.get("benefitsSection") or ""])
            vagas.append(vaga("Workable", x["id"], x["title"], x["company"]["title"], x["url"], texto, dia(x.get("updated") or x.get("created")), [y for y in x["locations"] if y != "TELECOMMUTE"], None, None, x.get("employmentType")))
        time.sleep(1)
        marca = d.get("nextPageToken")
        if not marca or not d["jobs"]:
            break
    return vagas


def jobicy(termo, desde):
    d = pegar("https://jobicy.com/api/jobs?" + urllib.parse.urlencode(dict(count=100, geo="latam", tag=termo)))
    return [vaga("Jobicy", x["id"], x["jobTitle"], x["companyName"], x["url"], x.get("jobDescription") or x.get("jobExcerpt"), dia(x.get("pubDate")), [y.strip() for y in (x.get("jobGeo") or "").split(",") if y.strip()],
                 (x.get("salaryMin"), x.get("salaryMax"), PERIODOS.get(x.get("salaryPeriod"), "ano")), x.get("salaryCurrency"), " ".join(x.get("jobType") or []), dia(x.get("expiryDate"))) for x in d.get("jobs") or []]


def weworkremotely(categoria, desde):
    raiz, vagas = ET.fromstring(baixar(f"https://weworkremotely.com/categories/{categoria}.rss")), []
    for x in raiz.iter("item"):
        ler = lambda k: (x.findtext(k) or "").strip()
        empresa, _, titulo = ler("title").partition(": ")
        data = dt.datetime.strptime(ler("pubDate")[5:16], "%d %b %Y").date().isoformat() if ler("pubDate") else None
        vagas.append(vaga("We Work Remotely", ler("link").rstrip("/").split("/")[-1], titulo or empresa, empresa, ler("link"), ler("description"), data, [ler("region")] if ler("region") else [], contrato=ler("type")))
    return vagas


def getonboard(termo, desde):
    """Site chileno, com foco na América Latina. A faixa publicada é em dólar por mês."""
    vagas = []
    for x in pegar("https://www.getonbrd.com/api/v0/search/jobs?" + urllib.parse.urlencode({"query": termo, "per_page": 50, "expand": '["company"]'}))["data"]:
        a = x["attributes"]
        if not a.get("remote"):
            continue
        texto = "\n".join(f"<p>{a.get(k + '_headline') or t}</p>{a.get(k) or ''}" for k, t in (("projects", "About"), ("functions", "Responsibilities"), ("description", "Requirements"), ("desirable", "Nice to have"), ("benefits", "Benefits")))
        vagas.append(vaga("GetOnBoard", x["id"], a["title"], ((a.get("company") or {}).get("data") or {}).get("attributes", {}).get("name"), (x.get("links") or {}).get("public_url") or f"https://www.getonbrd.com/jobs/{x['id']}", texto,
                          dia(a.get("published_at")), ["LATAM"], (a.get("min_salary"), a.get("max_salary"), "mês"), "USD"))
    return vagas


# ---------- Páginas de empresas ----------

def amazon(termo, desde):
    """Amazon no Brasil, com vagas pagas em reais."""
    vagas = []
    for x in pegar("https://www.amazon.jobs/en/search.json?" + urllib.parse.urlencode({"base_query": termo, "normalized_country_code[]": "BRA", "result_limit": 50}))["jobs"]:
        texto = f"{x.get('description') or ''}<p>Basic Qualifications</p>{x.get('basic_qualifications') or ''}<p>Preferred Qualifications</p>{x.get('preferred_qualifications') or ''}"
        try:
            data = dt.datetime.strptime(re.sub(r"\s+", " ", x["posted_date"]), "%B %d, %Y").date().isoformat()
        except ValueError:
            data = None
        # A própria Amazon mantém a vaga no ar enquanto aceita inscrição, então a data antiga não quer dizer encerrada.
        vagas.append(vaga("Amazon", x["id_icims"], x["title"], "Amazon", "https://www.amazon.jobs" + x["job_path"], texto, data, ["Brazil"], cidade=(x.get("city") or "").title(), uf=ler_uf(x.get("location")), modalidade="presencial"))
    return vagas


def greenhouse(pagina, desde):
    vagas = []
    for x in pegar(f"https://boards-api.greenhouse.io/v1/boards/{pagina}/jobs?content=true")["jobs"]:
        local = x["location"]["name"] or ""
        remoto = bool(re.search(r"remote|remot[oa]|home based|anywhere|latam|latin america", local, re.I))
        uf = "" if remoto else ler_uf(local)
        vagas.append(vaga("Página da empresa", f"{pagina}-{x['id']}", x["title"], x.get("company_name") or pagina, x["absolute_url"], html.unescape(x.get("content") or ""), dia(x.get("first_published") or x.get("updated_at")),
                          [y.strip() for y in re.split(r"[;/|]", local) if y.strip()] or [""], cidade=re.split(r"[,;/|]| - ", local)[0].strip() if uf else "", uf=uf, modalidade="home office" if remoto else "presencial"))
    return vagas


# ---------- Agregador aberto: LinkedIn, Catho, InfoJobs, Vagas.com, Workday, InHire e outros ----------

TRABALHO = {"remote": "home office", "hybrid": "híbrido", "onsite": "presencial"}
PERIODO_FREEHIRE = {"year": "ano", "month": "mês", "day": "dia", "hour": "hora"}
SIGLAS = set(UFS.values())


def ler_uf(local):
    """"Barueri, São Paulo, Brazil", "Maceió - AL" e "São Paulo" viram a sigla do estado."""
    pedacos = [re.sub(r"^state of ", "", sem_acento(p)) for p in re.split(r"[,;|/()]| - ", local or "")]
    siglas = [p.upper() for p in pedacos if p.upper() in SIGLAS]
    # O último pedaço vem primeiro: em "Rio de Janeiro, São Paulo" o estado é o segundo.
    return (siglas + [UFS[p] for p in reversed(pedacos) if p in UFS] + [""])[0]


def freehire(consulta, desde, perfil, max_paginas=8):
    """Porta pública feita para agentes, grátis para uso pessoal. Vaga presencial fora dos locais do perfil não é trazida."""
    from nota import idioma  # aqui dentro porque a nota também importa o perfil
    dias, vagas = (dt.date.today() - dt.date.fromisoformat(desde)).days, []
    cidades = {sem_acento(c): l["uf"] for l in perfil["locais"] for c in l["cidades"]}
    ufs = {l["uf"] for l in perfil["locais"]}
    for p in range(max_paginas):
        d = pegar(f"https://freehire.me/api/v1/agent/jobs/search?{urllib.parse.quote(consulta, safe='=&,')}&posted_within_days={dias}&description_format=text&limit=100&offset={p * 100}")
        if (d.get("meta") or {}).get("ignored_params"):
            raise ValueError(f"filtro desconhecido: {d['meta']['ignored_params']}")
        for x in d["data"]:
            modo, extra = TRABALHO.get(x.get("work_mode")), x.get("enrichment") or {}
            cidade = re.split(r"[,;]| - ", x.get("location") or "")[0].strip()
            uf = cidades.get(sem_acento(cidade)) or ler_uf(x.get("location"))
            if modo != "home office" and uf not in ufs:
                continue
            moeda, contratos = extra.get("salary_currency"), [c.upper() for c in x.get("engagement") or [] if c in ("clt", "pj")]
            v = vaga("freehire", x["public_slug"], x["title"], x["company"], f"https://freehire.me/jobs/{x['public_slug']}", x.get("description"), dia(x.get("posted_at")),
                     ["Brazil"] if "br" in (x.get("countries") or []) else x.get("countries") or [], (extra.get("salary_min"), extra.get("salary_max"), PERIODO_FREEHIRE.get(extra.get("salary_period"), "ano")), moeda,
                     x.get("employment_type") or "", dia(x.get("application_deadline")), cidade if uf else "", uf, modo)
            em_portugues = (extra.get("posting_language") or idioma(v)) == "pt" and moeda in (None, "BRL")
            vagas.append(dict(v, contratos=contratos, mundo=not em_portugues, origem=x["source"]))
        if (p + 1) * 100 >= d["meta"]["total"]:
            break
        time.sleep(0.3)
    return vagas


# ---------- Recrutadoras que contratam na América Latina ----------

def hirelatam(pagina, desde, perfil):
    texto = baixar(f"https://recruiterflow.com/{pagina}/jobs")
    lista, _ = json.JSONDecoder().raw_decode(texto[texto.index("{", texto.index("window.jobsList")):])
    vagas = []
    for x in {x["job_id"]: x for _, grupo in lista["department"] for x in grupo}.values():
        if not area_do_titulo(x["job_name"], perfil)[0]:
            continue
        url = f"https://recruiterflow.com/{pagina}/jobs/{x['job_id']}"
        m = re.search(r'(?s)<script type="application/ld\+json">(.*?)</script>', baixar(url))
        anuncio = json.loads(m[1], strict=False).get("description", "") if m else ""
        vagas.append(vaga("HireLATAM", x["job_id"], x["job_name"], "HireLATAM", url, html.unescape(anuncio), dia(x.get("last_opened")), [y.strip() for y in x["details"].split(",")], contrato=x.get("employment_type") or ""))
        time.sleep(0.3)
    return vagas


def solvo(tipo, desde, max_paginas=3):
    vagas = []
    for p in range(1, max_paginas + 1):
        lote = pegar(f"https://careers.solvoglobal.com/wp-json/wp/v2/{tipo}?per_page=100&page={p}")
        vagas += [vaga("Solvo Global", x["id"], x["title"]["rendered"], "Solvo Global", x["link"], x["content"]["rendered"], dia(x["date"]), ["Brazil"]) for x in lote if "job-country-brazil" in x["class_list"]]
        if len(lote) < 100:
            break
    return vagas


def cambio(pasta):
    """Guarda quantos reais vale cada moeda. Sem internet, fica valendo a última cotação."""
    arq = pasta / "cambio.json"
    try:
        taxas = pegar("https://api.frankfurter.dev/v1/latest?base=BRL&symbols=USD,EUR,GBP,CAD")["rates"]
        valores = {m: round(1 / t, 4) for m, t in taxas.items()}
        if not 2 < valores["USD"] < 20:
            raise ValueError("cotação fora do esperado")
        arq.write_text(json.dumps(valores), encoding="utf-8")
    except Exception:  # noqa: BLE001 - cotação é apoio; a busca não para por causa dela
        pass


def ler_cambio(pasta):
    arq = pasta / "cambio.json"
    return dict(json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {"USD": 5.5, "EUR": 6.0, "GBP": 7.0, "CAD": 3.9}, BRL=1.0)


def tarefas(b, perfil):
    """Lista (fonte, função, alvo) a partir das buscas montadas em perfil.py."""
    funcoes = {"Himalayas": himalayas, "Jobgether": jobgether, "Workable": workable, "Jobicy": jobicy, "We Work Remotely": weworkremotely, "GetOnBoard": getonboard, "Amazon": amazon,
               "Página da empresa": greenhouse, "freehire": partial(freehire, perfil=perfil), "HireLATAM": partial(hirelatam, perfil=perfil), "Solvo Global": solvo}
    return [(fonte, f, alvo) for fonte, f in funcoes.items() for alvo in b.get(fonte, [])]
