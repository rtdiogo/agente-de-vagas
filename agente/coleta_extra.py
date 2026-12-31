"""Busca nos sites que a pessoa acrescentou, em sites.outros do perfil.

Serve para site que mostra as vagas sem login e descreve cada uma no formato JobPosting (schema.org), o mesmo que o Google lê.
Obedece ao robots.txt: endereço que o site fecha para robôs não é aberto.

Uso:  python agente/coleta_extra.py testar "https://www.exemplo.com.br/vagas-de-{busca}" "analista fiscal"
"""
import collections
import json
import re
import sys
import time
import urllib.error
import urllib.parse
from html.parser import HTMLParser

from coleta import baixar
from coleta_mundo import PERIODOS, ler_uf, vaga
from perfil import _apelido, area_do_titulo, com_termo, padrao, titulo_plano

# Anúncios novos abertos por busca e por site em cada rodada; os que sobrarem entram na seguinte.
MAX_POR_BUSCA, MAX_POR_SITE = 6, 24
PAUSA = 3  # segundos entre páginas; mais rápido que isso, há site que bloqueia
ROBOS, ABERTAS = {}, collections.Counter()
RECUSOU = set()  # sites que pediram para parar: não são mais chamados nesta rodada
CONTRATO = {"INTERN": "estágio", "TEMPORARY": "temporário"}
BRASIL = {"br", "bra", "brasil", "brazil"}


# ---------- Regras do site para robôs ----------

def regras(texto):
    """Regras do robots.txt para este agente: as do nome dele ou, na falta, as gerais. Devolve [(permite, caminho)]."""
    grupos, nomes, lendo = {}, [], False
    for linha in texto.lstrip("\ufeff").splitlines():
        campo, _, valor = linha.split("#")[0].partition(":")
        campo, valor = campo.strip().lower(), valor.strip()
        if campo == "user-agent":
            nomes, lendo = ([] if lendo else nomes) + [valor.lower()], False
            grupos.setdefault(valor.lower(), [])
        elif campo in ("allow", "disallow"):
            lendo = True
            for n in nomes if valor else []:
                grupos[n].append((campo == "allow", valor))
    return grupos.get("agente-de-vagas", grupos.get("*", []))


def permitido(url, lista):
    """Vale a regra mais longa que casa com o endereço; no empate, a que permite."""
    u = urllib.parse.urlsplit(url)
    alvo = (u.path or "/") + (f"?{u.query}" if u.query else "")
    padrao_de = lambda r: re.sub(r"\\\$$", "$", re.escape(r).replace(r"\*", ".*"))
    return max(((len(r), sim) for sim, r in lista if re.match(padrao_de(r), alvo)), default=(0, True))[1]


def abrir(url):
    u = urllib.parse.urlsplit(url)
    origem = f"{u.scheme}://{u.netloc}"
    if origem not in ROBOS:
        try:
            ROBOS[origem] = regras(baixar(origem + "/robots.txt", 2))
        except urllib.error.HTTPError as erro:
            if erro.code not in (404, 410):  # sem o arquivo, o site não pôs regras; outro erro é dúvida, e na dúvida não abre
                raise
            ROBOS[origem] = []
    if not permitido(url, ROBOS[origem]):
        raise PermissionError("o site não permite robôs neste endereço")
    time.sleep(PAUSA)
    return baixar(url, 2)


# ---------- Leitura das páginas ----------

class Links(HTMLParser):
    """Junta cada link com os textos que estão dentro dele."""

    def __init__(self):
        super().__init__()
        self.links, self.dentro = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.dentro = [x for x in (a.get("title"), a.get("aria-label")) if x]
            self.links.append((a["href"], self.dentro))

    def handle_endtag(self, tag):
        if tag == "a":
            self.dentro = None

    def handle_data(self, texto):
        if self.dentro is not None and texto.strip():
            self.dentro.append(" ".join(texto.split()))


def candidatos(pagina, base, serve):
    """Endereços do mesmo site cujo texto, ou o próprio endereço, traz um cargo que serve. Os mais prováveis vêm primeiro."""
    leitor, casa, achados = Links(), urllib.parse.urlsplit(base).netloc.removeprefix("www."), {}
    leitor.feed(pagina)
    for href, textos in leitor.links:
        try:
            u = urllib.parse.urlsplit(urllib.parse.urljoin(base, href.strip()))
        except ValueError:
            continue
        if u.scheme != "https" or not ("." + u.netloc).endswith("." + casa):
            continue
        consulta = urllib.parse.urlencode([(k, v) for k, v in urllib.parse.parse_qsl(u.query) if not k.lower().startswith("utm_")])
        url, no_texto = u._replace(query=consulta, fragment="").geturl(), any(serve(t) for t in textos)
        if url != base and (no_texto or serve(re.sub(r"[-_/+]+", " ", urllib.parse.unquote(u.path)))):
            ordem = (not no_texto, not re.search(r"\d", u.path + consulta))  # endereço de anúncio quase sempre tem número
            achados[url] = min(ordem, achados.get(url, ordem))
    return sorted(achados, key=achados.get)


def anuncios(pagina):
    """Os blocos JobPosting da página, estejam onde estiverem."""
    for m in re.finditer(r"(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>", pagina):
        try:
            pilha = [json.loads(m[1].strip(), strict=False)]
        except ValueError:
            continue
        while pilha:
            x = pilha.pop()
            if isinstance(x, dict) and "JobPosting" in _lista(x.get("@type")):
                yield x
            else:
                pilha += [y for y in (x.values() if isinstance(x, dict) else x) if isinstance(y, (dict, list))]


def _lista(x):
    return x if isinstance(x, list) else [] if x is None else [x]


def _nome(x):
    x = next(iter(_lista(x)), "")
    return str((x.get("name") or "") if isinstance(x, dict) else x).strip()


def _data(x):
    m = re.match(r"\d{4}-\d{2}-\d{2}", str(x or ""))
    return m[0] if m else None


def _numero(x):
    try:
        return float(x) or None
    except (TypeError, ValueError):
        return None


def ler_anuncio(nome, url, x):
    """Passa um JobPosting para o formato de coleta.py."""
    from nota import idioma  # aqui dentro porque a nota também importa o perfil
    lugar = next((l for l in _lista(x.get("jobLocation")) if isinstance(l, dict)), {})
    end = lugar.get("address") or {}
    end = end if isinstance(end, dict) else {"addressLocality": str(end)}
    cidade, uf = re.split(r"[,/]| - ", _nome(end.get("addressLocality")))[0].strip(), ler_uf(_nome(end.get("addressRegion"))) or ler_uf(_nome(end.get("addressLocality")))
    cidade = "" if re.search(r"n[ãa]o informad|confidencial|^bra[sz]il$|^remot", cidade, re.I) else cidade
    paises = [_nome(p) for p in [end.get("addressCountry")] + _lista(x.get("applicantLocationRequirements"))]
    paises = list(dict.fromkeys("Brazil" if p.lower() in BRASIL else p for p in paises if p))
    pago = x.get("baseSalary") if isinstance(x.get("baseSalary"), dict) else {}
    valor = pago.get("value") if isinstance(pago.get("value"), dict) else {"value": pago.get("value")}
    periodo = PERIODOS.get(str(valor.get("unitText") or pago.get("unitText") or "month").lower(), "mês")
    faixa = (_numero(valor.get("minValue")) or _numero(valor.get("value")), _numero(valor.get("maxValue")), periodo)
    moeda, tipos = pago.get("currency") or pago.get("salaryCurrency") or "BRL", [str(t).upper() for t in _lista(x.get("employmentType"))]
    u = urllib.parse.urlsplit(url)
    v = vaga(nome, _apelido(f"{u.path} {u.query}")[-90:], str(x.get("title") or ""), _nome(x.get("hiringOrganization")), url, str(x.get("description") or ""), _data(x.get("datePosted")), paises,
             faixa, moeda, " ".join(tipos), _data(x.get("validThrough")), cidade, uf, "home office" if "TELECOMMUTE" in str(x.get("jobLocationType")).upper() else None)
    de_fora = (bool(paises) and "Brazil" not in paises and not uf) or idioma(dict(v, mundo=False)) != "pt" or (v["moeda"] or "BRL") != "BRL"
    return dict(v, mundo=de_fora, contratos=v["contratos"] + [CONTRATO[t] for t in tipos if t in CONTRATO])


# ---------- Busca ----------

def buscar(alvo, desde, nome, serve, conhecidas, conta=None):
    """Lê a página de resultados e abre os anúncios que servem. O que já foi lido antes não é aberto de novo.

    Página sem JobPosting costuma ser uma lista ("Vagas de analista em Recife"), e não uma vaga: fica de fora.
    """
    conta = collections.Counter() if conta is None else conta
    if nome in RECUSOU:
        raise RuntimeError("o site pediu para parar; esta busca fica para a próxima rodada")
    try:
        urls, vagas = candidatos(abrir(alvo), alvo, serve), []
    except urllib.error.HTTPError as erro:
        if erro.code in (403, 429):
            RECUSOU.add(nome)
        raise
    conta["links"] = len(urls)
    for url in urls:
        if url not in conhecidas:
            if nome in RECUSOU or conta["abertas"] >= MAX_POR_BUSCA or ABERTAS[nome] >= MAX_POR_SITE:
                continue
            conta["abertas"] += 1
            ABERTAS[nome] += 1
            try:
                x = next(anuncios(abrir(url)), None)
            except PermissionError:
                conta["proibidas"] += 1
                continue
            except urllib.error.HTTPError as erro:
                if erro.code in (403, 429):  # pediu para parar: fica o que já foi lido
                    RECUSOU.add(nome)
                continue
            conhecidas[url] = ler_anuncio(nome, url, x) if x and x.get("title") else None
        if conhecidas[url]:
            vagas.append(conhecidas[url])
    return vagas


def tarefas(b, perfil, pasta_dados):
    """Lista (fonte, função, alvo) dos sites acrescentados que dá para ler sozinho."""
    nomes = [s["nome"] for s in perfil["sites"].get("outros", []) if s["nome"] in b]
    if not nomes:
        return []
    arq, conhecidas = pasta_dados / "coleta.json", {n: {} for n in nomes}
    for v in json.loads(arq.read_text(encoding="utf-8"))["vagas"] if arq.exists() else []:
        if v["fonte"] in conhecidas:
            conhecidas[v["fonte"]][v["url"]] = v
    serve = lambda titulo: bool(area_do_titulo(titulo, perfil)[0])
    return [(n, lambda alvo, desde, n=n: buscar(alvo, desde, n, serve, conhecidas[n]), alvo) for n in nomes for alvo in b[n]]


def testar(endereco, termo):
    """Diz se dá para buscar sozinho no site ou se é melhor deixar o link para a pessoa abrir."""
    conta, alvo = collections.Counter(abertas=MAX_POR_BUSCA - 4), com_termo(endereco, termo)  # abre só 4 anúncios
    print(f"Endereço: {alvo}")
    try:
        vagas = buscar(alvo, None, "teste", lambda t: bool(padrao([termo]).search(titulo_plano(t))), {}, conta)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as erro:  # inclui 403 e 429, que muitas vezes são só pressa
        print(f"O site recusou agora ({erro}). Isso não quer dizer que não dá: espere 2 minutos e teste de novo, um endereço por vez. Se repetir, use \"automatico\": false.")
        return False
    except (PermissionError, ValueError) as erro:
        print(f"NÃO dá para ler sozinho: {erro}.\nUse \"automatico\": false, que deixa o link pronto para a pessoa abrir.")
        return False
    for v in vagas:
        print(f"  {v['titulo'][:60]} | {v['empresa'][:30] or 'empresa não informada'} | {v['cidade'] or v['modalidade'] or 'local não informado'} | publicada {v['publicada']} | texto com {len(v['texto'])} letras")
    if vagas:
        print(f"DÁ para ler sozinho: {conta['links']} links com \"{termo}\", {len(vagas)} de {conta['abertas'] - MAX_POR_BUSCA + 4} páginas abertas eram vagas.")
    elif not conta["links"]:
        print(f"Nenhum link com \"{termo}\". Confira no navegador se há vagas com esse nome. Se houver, o site monta a lista de um jeito que o agente não lê: use \"automatico\": false.")
    else:
        print(f"NÃO dá para ler sozinho: achei {conta['links']} links, mas " + ("o site não permite robôs nos anúncios" if conta["proibidas"] else "os anúncios não trazem os dados no formato padrão") + ". Use \"automatico\": false.")
    return bool(vagas)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 4 or sys.argv[1] != "testar" or not sys.argv[2].startswith("https://"):
        sys.exit(__doc__)
    testar(sys.argv[2], sys.argv[3])
