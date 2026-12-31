"""Busca vagas na Gupy e na Sólides e lê as do Indeed salvas em dados/indeed.json.

Cada vaga sai no mesmo formato: id, fonte, titulo, empresa, cidade, uf, modalidade,
contratos, salario, beneficios, publicada, prazo, url, texto, pcd, tipo. O que buscar vem de perfil.json.
"""
import concurrent.futures as cf
import datetime as dt
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from perfil import ESTADOS, buscas, sem_acento

UFS = {sem_acento(nome): uf for uf, nome in ESTADOS.items()}
AGENTE = "agente-de-vagas/1.0 (uso pessoal)"
MODALIDADE = {"remote": "home office", "hybrid": "híbrido", "on-site": "presencial",
              "remoto": "home office", "hibrido": "híbrido", "presencial": "presencial"}


def limpar(s):
    s = re.sub(r"(?i)<br\s*/?>|</(p|li|div|h\d|ul|ol)>", "\n", s or "")
    s = html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ").replace("\u200b", "")
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t]+", " ", s)).strip()


def baixar(url, tentativas=3):
    """Devolve o HTML. Falha temporária é repetida com pausa; a última falha sobe para quem chamou."""
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or n == tentativas - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if n == tentativas - 1:
                raise
        time.sleep(2 * (n + 1))


# ---------- Gupy ----------

def ler_gupy(pagina):
    m = re.search(r'(?s)<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', pagina)
    if not m:
        raise ValueError("a página da Gupy mudou de formato")
    saida = []
    for x in json.loads(m.group(1))["props"]["pageProps"]["initialJobList"]["data"]:
        saida.append(dict(
            id=f"gupy:{x['id']}", fonte="Gupy", titulo=x["name"].strip(), empresa=(x.get("careerPageName") or "").strip(),
            cidade=(x.get("city") or "").strip(), uf=UFS.get(sem_acento(x.get("state")), x.get("state") or ""),
            modalidade=MODALIDADE.get(x.get("workplaceType")), contratos=[], salario=None, beneficios=[],
            publicada=(x.get("publishedDate") or "")[:10] or None, prazo=(x.get("applicationDeadline") or "")[:10] or None,
            url=x["jobUrl"].split("?")[0], texto=limpar(x.get("description")),
            pcd=False, tipo=x.get("type")))  # o selo isPWD quer dizer "aceita PcD", não "exclusiva"
    return saida


def busca_gupy(consulta, desde, max_paginas=15):
    """Pagina até a vaga ficar velha. O total que a Gupy informa para em 100, por isso não é usado."""
    vagas = []
    for p in range(1, max_paginas + 1):
        q = consulta + (f"&page={p}" if p > 1 else "")
        lote = ler_gupy(baixar("https://portal.gupy.io/job-search/" + urllib.parse.quote(q, safe="=&[]")))
        vagas += lote
        if len(lote) < 12 or all((v["publicada"] or "") < desde for v in lote):
            break
        time.sleep(0.4)
    return vagas


# ---------- Sólides ----------

def ler_solides(pagina):
    fluxo = "".join(json.loads('"' + p + '"') for p in
                    re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', pagina))
    m = re.search(r'"initialData":(?=\{"totalPages")', fluxo)
    if not m:
        raise ValueError("a página da Sólides mudou de formato")
    dados, _ = json.JSONDecoder().raw_decode(fluxo[m.end():])
    # Textos longos ficam fora do objeto, em blocos "1e:T59c,..." com o tamanho em bytes.
    bruto = fluxo.encode("utf-8")

    def bloco(ref):
        b = re.search(ref.encode() + rb":T([0-9a-f]+),", bruto)
        return bruto[b.end():b.end() + int(b.group(1), 16)].decode("utf-8", "ignore") if b else ""

    saida = []
    for x in dados["data"]:
        d = x.get("description") or ""
        if re.fullmatch(r"\$[0-9a-f]+", d):
            d = bloco(d[1:])
        sal = x.get("salary") or {}
        nomes = lambda k: [i["name"].strip() if isinstance(i, dict) else str(i) for i in x.get(k) or []]
        saida.append(dict(
            id=f"solides:{x['id']}", fonte="Sólides", titulo=x["title"].strip(), empresa=(x.get("companyName") or "").strip(),
            cidade=((x.get("city") or {}).get("name") or "").strip(), uf=(x.get("state") or {}).get("code") or "",
            modalidade="home office" if x.get("homeOffice") else MODALIDADE.get(sem_acento(x.get("jobType"))),
            contratos=nomes("recruitmentContractType"),
            salario=max(sal.get("initialRange") or 0, sal.get("finalRange") or 0) or None,
            beneficios=nomes("benefits"), publicada=(x.get("createdAt") or "")[:10] or None,
            prazo=((x.get("date") or {}).get("due") or "")[:10] or None, url=x["redirectLink"], texto=limpar(d),
            pcd=bool(x.get("pcdOnly")), tipo=None if x.get("currentState") in (None, "em_andamento") else "encerrada"))
    return saida, dados["totalPages"]


def busca_solides(caminho, desde, max_paginas=10):
    vagas = []
    for p in range(1, max_paginas + 1):
        lote, total = ler_solides(baixar(f"https://vagas.solides.com.br/vagas/{caminho}" + (f"?page={p}" if p > 1 else "")))
        vagas += lote
        if p >= total or not lote:
            break
        time.sleep(0.4)
    return vagas


# ---------- Indeed ----------

def ler_indeed(arquivo):
    """O Indeed só abre pelo conector do Claude, que salva as vagas neste arquivo antes da rodada."""
    if not arquivo.exists():
        return []
    saida = []
    for x in json.loads(arquivo.read_text(encoding="utf-8")):
        cidade, _, uf = (x.get("local") or "").partition(", ")
        remoto = sem_acento(cidade) in ("remoto", "remote", "home office")
        base = sem_acento(f"{x['titulo']}|{x.get('empresa')}|{x.get('local')}")
        saida.append(dict(
            id="indeed:" + re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:110], fonte="Indeed", titulo=x["titulo"].strip(),
            empresa="" if x.get("empresa") in (None, "None", "N/A") else x["empresa"].strip(),
            cidade="" if remoto else cidade.strip(), uf="" if remoto else UFS.get(sem_acento(uf), uf.strip()),
            modalidade="home office" if remoto else None, contratos=[x["tipo"]] if re.search(r"\bPJ\b|aut[ôo]nomo", x.get("tipo") or "", re.I) else [],
            salario=None, beneficios=[], publicada=x.get("publicada"), prazo=None, url=x["url"], texto=limpar(x.get("texto")), pcd=False, tipo=None))
    return saida


# ---------- Tudo junto ----------

def coletar(perfil, pasta_dados, hoje):
    """Devolve (vagas, relatório por fonte). Uma busca que falha não derruba as outras e aparece no relatório."""
    import coleta_extra
    import coleta_mundo
    from perfil import area_do_titulo
    desde = (hoje - dt.timedelta(days=perfil["idade_maxima_dias"])).isoformat()
    b = buscas(perfil)
    vagas, rel = {}, {}
    # Sites diferentes em filas separadas: ninguém espera a Gupy, que é a mais demorada.
    with cf.ThreadPoolExecutor(4) as ex, cf.ThreadPoolExecutor(2) as ex_solides, cf.ThreadPoolExecutor(6) as ex_mundo:
        futuros = {ex.submit(busca_gupy, a, desde): ("Gupy", a) for a in b.get("Gupy", [])}
        futuros |= {ex_solides.submit(busca_solides, a, desde): ("Sólides", a) for a in b.get("Sólides", [])}
        futuros |= {ex_mundo.submit(f, a, desde): (fonte, a) for fonte, f, a in coleta_mundo.tarefas(b, perfil)}
        # Cada site acrescentado tem a sua fila, com uma página por vez.
        extras = coleta_extra.tarefas(b, perfil, pasta_dados)
        filas = {fonte: cf.ThreadPoolExecutor(1) for fonte, _, _ in extras}
        futuros |= {filas[fonte].submit(f, a, desde): (fonte, a) for fonte, f, a in extras}
        ex_mundo.submit(coleta_mundo.cambio, pasta_dados)
        for fut in cf.as_completed(futuros):
            fonte, alvo = futuros[fut]
            r = rel.setdefault(fonte, dict(buscas=0, falhas=[], vagas=0))
            r["buscas"] += 1
            try:
                for v in fut.result():
                    vagas.setdefault(v["id"], v)
            except Exception as e:  # noqa: BLE001 - qualquer falha de um site vira linha do relatório
                r["falhas"].append(f"{alvo}: {type(e).__name__} {e}"[:160])
    rel["Indeed"] = dict(buscas=0, falhas=[], vagas=0)
    try:
        for v in ler_indeed(pasta_dados / "indeed.json"):
            vagas.setdefault(v["id"], v)
    except (ValueError, KeyError) as e:
        rel["Indeed"]["falhas"].append(f"indeed.json: {type(e).__name__} {e}")
    for v in vagas.values():
        rel[v["fonte"]]["vagas"] += 1
    # Sites de fora e páginas de empresas trazem centenas de vagas de outras áreas; elas contam no relatório e param aqui.
    return [v for v in vagas.values() if not v.get("mundo") or area_do_titulo(v["titulo"], perfil)[0]], rel
