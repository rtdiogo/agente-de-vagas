"""Lê e confere perfil.json, o arquivo que a entrevista preenche. É ele que manda nas buscas e na nota.

Uso:  python agente/perfil.py            confere o perfil e mostra o que será buscado
      python agente/perfil.py titulo "Enfermeiro UTI Pleno"   mostra como o agente lê um título de vaga

O formato, com todos os campos, está em exemplos/ e explicado em .claude/skills/configurar/perfil.md.
"""
import json
import pathlib
import re
import sys
import unicodedata
import urllib.parse

AQUI = pathlib.Path(__file__).resolve().parent
ARQUIVO = AQUI / "perfil.json"
SEM_PERFIL = "Ainda não há perfil. Abra esta pasta no Claude e escreva: configurar"

ESTADOS = {"AC": "Acre", "AL": "Alagoas", "AM": "Amazonas", "AP": "Amapá", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
           "MA": "Maranhão", "MG": "Minas Gerais", "MS": "Mato Grosso do Sul", "MT": "Mato Grosso", "PA": "Pará", "PB": "Paraíba", "PE": "Pernambuco", "PI": "Piauí", "PR": "Paraná",
           "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RO": "Rondônia", "RR": "Roraima", "RS": "Rio Grande do Sul", "SC": "Santa Catarina", "SE": "Sergipe", "SP": "São Paulo", "TO": "Tocantins"}
NIVEIS = ["estagio", "assistente", "junior", "pleno", "senior", "especialista", "lideranca", "gerencia"]
CONTRATOS = ["CLT", "PJ", "temporário", "estágio", "trainee", "aprendiz", "freelance"]
IDIOMAS = ["ingles", "espanhol", "frances", "alemao", "italiano", "japones", "mandarim"]
MODOS = ["presencial", "híbrido"]
NOTA = {"excepcional": 85, "alta": 75, "media": 60, "teto_com_ressalva": 74, "teto_nivel_acima": 50, "pontos_salario": 7}
PADRAO = {"evitar_titulos": [], "anos_de_experiencia": 0, "idiomas": {}, "preferencias": {}, "contratos": ["CLT"], "pj_em_moeda_estrangeira": False, "pcd": False,
          "locais": [], "vagas_de_fora": False, "empresa_ideal": "", "idade_maxima_dias": 60, "max_alertas_por_busca": 5, "copia": None, "sites": {}}
MUITAS_BUSCAS = 150
JA_COBERTOS = ["Gupy", "Sólides", "Indeed", "freehire", "Himalayas", "Jobgether", "Workable", "GetOnBoard", "Jobicy", "We Work Remotely", "HireLATAM", "Solvo Global", "Amazon", "Página da empresa"]
NIVEL_NA_CHAVE = re.compile(r"\b(junior|jr|pleno|senior|sr)\b")


def sem_acento(s):
    """Sem acento e em minúsculas, para comparar."""
    return plano(s).lower().strip()


def plano(s):
    """Sem acento, mas com as maiúsculas: "IA" é sigla e "ia" é verbo."""
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c))


# ---------- Termos ----------

def _exato(termo):
    return termo.isupper() and termo.isalpha() and len(termo) <= 3


def padrao(termos):
    """Transforma ["power bi", "enfermeir*", "TI"] em uma busca por palavras inteiras, sem diferenciar acento.

    "*" vale por qualquer final de palavra. Sigla de até 3 letras em maiúsculas só casa em maiúsculas.
    Use sempre sobre um texto passado por `plano`.
    """
    def um(t):
        p = r"[\s\-/]+".join(re.escape(x).replace(r"\*", r"\w*") for x in plano(t).split())
        return p if _exato(plano(t).strip()) else f"(?i:{p})"
    return re.compile(r"(?<!\w)(?:" + "|".join(um(t) for t in sorted(termos, key=len, reverse=True)) + r")(?!\w)") if termos else re.compile(r"(?!)")


# ---------- Leitura e conferência ----------

def ler(arquivo=None):
    arquivo = arquivo or ARQUIVO
    if not arquivo.exists():
        sys.exit(SEM_PERFIL)
    try:
        p = json.loads(arquivo.read_text(encoding="utf-8-sig"))
    except ValueError as erro:
        sys.exit(f"O perfil.json tem um erro de escrita: {erro}")
    return preparar(p)


def preparar(p):
    """Completa o que falta com o padrão, confere e deixa as buscas de texto prontas em p["_"]."""
    erros = conferir(p)
    if erros:
        sys.exit("O perfil precisa de ajuste:\n" + "\n".join(f"  - {e}" for e in erros))
    p = {**PADRAO, **p, "nota": {**NOTA, **p.get("nota", {})}}
    p["home_office"] = {"aceita": True, "pontos": 10, "piso": 0, **p.get("home_office", {})}
    p["locais"] = [dict(cidades=[], mudanca=False, piso=0, **{k: v for k, v in l.items() if k not in ("cidades", "mudanca", "piso", "pontos")}) | {k: l[k] for k in ("cidades", "mudanca", "piso") if k in l}
                   | {"pontos": {_modo(m): n for m, n in l["pontos"].items()}} for l in p["locais"]]
    # A palavra-chave vale nos dois lados: é buscada nos sites e aceita no título. Sem isso, a vaga seria achada e descartada.
    juntar = lambda chaves, outros: chaves + [x for x in outros if sem_acento(x) not in map(sem_acento, chaves)]
    p["areas"] = [dict(a, palavras_chave=k, **{c: juntar(k, a.get(c, [])) for c in ("titulos", "buscas")}) for a in p["areas"] for k in [a.get("palavras_chave") or []]]
    p["_"] = dict(
        areas=[dict(a, _titulos=padrao(a["titulos"]), _talvez=padrao(a.get("titulos_se_combinar", [])), _evitar=padrao(a.get("evitar_titulos", []) + p["evitar_titulos"])) for a in p["areas"]],
        habilidades={n: padrao(h["termos"]) for n, h in p["habilidades"].items()},
        quero={n: padrao(t) for n, t in p["preferencias"].get("quero", {}).items()},
        evito={n: padrao(t) for n, t in p["preferencias"].get("evito", {}).items()})
    return p


def _modo(m):
    return "híbrido" if sem_acento(m) == "hibrido" else sem_acento(m)


def conferir(p):
    """Devolve a lista de problemas, em frases que dizem o que corrigir."""
    e = []

    def termos(onde, lista, vazio=False):
        if not isinstance(lista, list) or not all(isinstance(t, str) for t in lista):
            e.append(f"{onde}: precisa ser uma lista de textos.")
        elif not lista and not vazio:
            e.append(f"{onde}: está vazio.")
        else:
            curtos = [t for t in lista if len(plano(t).replace("*", "").strip()) < 2]
            if curtos:
                e.append(f"{onde}: termo curto demais, casaria com qualquer texto: {', '.join(map(repr, curtos))}.")

    def numero(onde, n, maximo, nulo=False):
        if n is None and nulo:
            return
        if isinstance(n, bool) or not isinstance(n, (int, float)) or not 0 <= n <= maximo:
            e.append(f"{onde}: use um número de 0 a {maximo}" + (", ou null para não aceitar." if nulo else "."))

    for campo in ("areas", "niveis", "habilidades"):
        if not p.get(campo):
            e.append(f"Falta preencher \"{campo}\".")
    if e:
        return e
    for a in p["areas"]:
        nome = a.get("nome") or "área sem nome"
        if not a.get("nome"):
            e.append("Há uma área sem \"nome\".")
        numero(f"{nome}, pontos", a.get("pontos", 10), 10)
        chaves = a.get("palavras_chave") or []
        termos(f"{nome}, palavras_chave", chaves, vazio=True)
        termos(f"{nome}, titulos", a.get("titulos", []), vazio=bool(chaves))
        termos(f"{nome}, buscas", a.get("buscas", []), vazio=bool(chaves))
        for c in ("titulos_se_combinar", "evitar_titulos", "buscas_em_ingles"):
            termos(f"{nome}, {c}", a.get(c, []), vazio=True)
        for c in ("palavras_chave", "buscas", "buscas_em_ingles"):
            if any(s in b for b in a.get(c) or [] for s in "*&"):
                e.append(f"{nome}, {c}: escreva como digitaria no site, sem \"*\" e sem \"&\".")
        com_nivel = [k for k in chaves if NIVEL_NA_CHAVE.search(sem_acento(k))]
        if com_nivel:
            e.append(f"{nome}, palavras_chave: tire o nível de {', '.join(map(repr, com_nivel))}. Ele vai em \"niveis\".")
        if a.get("nivel_ate") and a["nivel_ate"] not in NIVEIS:
            e.append(f"{nome}, nivel_ate: use um destes: {', '.join(NIVEIS)}.")
    if len({a.get("nome") for a in p["areas"]}) < len(p["areas"]):
        e.append("Há duas áreas com o mesmo nome.")
    de, ate = p["niveis"].get("de"), p["niveis"].get("ate")
    if de not in NIVEIS or ate not in NIVEIS:
        e.append(f"niveis: \"de\" e \"ate\" devem ser um destes: {', '.join(NIVEIS)}.")
    elif NIVEIS.index(de) > NIVEIS.index(ate):
        e.append("niveis: \"de\" está acima de \"ate\".")
    for n, h in p["habilidades"].items():
        if not isinstance(h, dict):
            e.append(f"Habilidade {n}: use {{\"tenho\": 0 a 1, \"termos\": [...]}}.")
            continue
        numero(f"Habilidade {n}, tenho", h.get("tenho"), 1)
        termos(f"Habilidade {n}, termos", h.get("termos", []))
    for tipo, grupo in p.get("preferencias", {}).items():
        if tipo not in ("quero", "evito"):
            e.append(f"preferencias: use só \"quero\" e \"evito\", não \"{tipo}\".")
            continue
        for n, t in grupo.items():
            termos(f"preferencias, {tipo}, {n}", t)
    for c in p.get("contratos", ["CLT"]):
        if c not in CONTRATOS:
            e.append(f"contratos: \"{c}\" não existe. Use: {', '.join(CONTRATOS)}.")
    if not p.get("contratos", ["CLT"]):
        e.append("contratos: escolha ao menos um.")
    for i, n in p.get("idiomas", {}).items():
        if i not in IDIOMAS:
            e.append(f"idiomas: \"{i}\" não existe. Use: {', '.join(IDIOMAS)}.")
        numero(f"idiomas, {i}", n, 1)
    h = p.get("home_office", {})
    numero("home_office, pontos", h.get("pontos", 10), 10)
    numero("home_office, piso", h.get("piso", 0), 10**6)
    if not p.get("locais") and not h.get("aceita", True):
        e.append("Sem home office e sem \"locais\", nenhuma vaga serviria.")
    for l in p.get("locais", []):
        onde = f"Local {', '.join(l.get('cidades', [])) or l.get('uf')}"
        if l.get("uf") not in ESTADOS:
            e.append(f"{onde}: \"uf\" deve ser a sigla do estado, como \"SP\".")
        numero(f"{onde}, piso", l.get("piso", 0), 10**6)
        pontos = {_modo(m): n for m, n in l.get("pontos", {}).items()}
        if set(pontos) != set(MODOS):
            e.append(f"{onde}, pontos: preencha \"presencial\" e \"híbrido\".")
        for m, n in pontos.items():
            numero(f"{onde}, {m}", n, 10, nulo=True)
    c = p.get("copia")
    if c and not {"pasta", "a_partir_das", "guardar_dias"} <= set(c):
        e.append("copia: preencha \"pasta\", \"a_partir_das\" e \"guardar_dias\", ou use null.")
    nota = {**NOTA, **p.get("nota", {})}
    if not nota["media"] < nota["alta"] <= nota["excepcional"] or nota["teto_com_ressalva"] >= nota["alta"]:
        e.append("nota: a ordem deve ser media < alta <= excepcional, com teto_com_ressalva abaixo de alta.")
    vistos = {sem_acento(n) for n in JA_COBERTOS}
    for s in p.get("sites", {}).get("outros", []):
        nome, enderecos = (s.get("nome") or "").strip(), s.get("enderecos")
        if not nome or sem_acento(nome) in vistos:
            e.append(f"sites, outros: \"{nome}\" " + ("já está na busca ou na lista." if nome else "é um nome vazio."))
        vistos.add(sem_acento(nome))
        if not isinstance(enderecos, list) or not enderecos or not all(isinstance(x, str) and re.match(r"https://[^/\s]+\.[^/\s]+(/\S*)?$", x) for x in enderecos):
            e.append(f"sites, outros, {nome}: \"enderecos\" precisa ser uma lista de endereços que começam com https://.")
    if not e:  # só com as listas certas dá para cruzar uma com a outra
        for a in p["areas"]:
            evitar = padrao(a.get("evitar_titulos", []) + p.get("evitar_titulos", []))
            barradas = [k for k in a.get("palavras_chave") or [] if evitar.search(titulo_plano(k))]
            if barradas:
                e.append(f"{a['nome']}, palavras_chave: {', '.join(map(repr, barradas))} nunca entraria, porque \"evitar_titulos\" tira esse título.")
    return e


# ---------- Buscas em cada site ----------

def _unicos(itens):
    return list(dict.fromkeys(itens))


def _apelido(s):
    return re.sub(r"[^a-z0-9]+", "-", sem_acento(s)).strip("-")


def com_termo(endereco, termo):
    """Põe o cargo no lugar de {busca}: com hífens no caminho e com "+" depois do "?"."""
    caminho, sinal, consulta = endereco.partition("?")
    return caminho.replace("{busca}", _apelido(termo)) + sinal + consulta.replace("{busca}", urllib.parse.quote_plus(termo))


def _termos(p, campo):
    return _unicos(b for a in p["areas"] for b in a.get(campo, []))


def _enderecos(p, s):
    """[(cargo, endereço)] de um site acrescentado. Endereço sem {busca}, como a página de uma empresa, é aberto uma vez só."""
    termos = _termos(p, "buscas_em_ingles" if s.get("em_ingles") else "buscas")
    return [(t, com_termo(x, t)) for x in s["enderecos"] for t in (termos if "{busca}" in x else ["todas as vagas"])]


def para_abrir(p):
    """[(site, cargo, endereço)] dos sites que o agente não pode ler: a pessoa abre com um clique."""
    return [(s["nome"], t, x) for s in p["sites"].get("outros", []) if not s.get("automatico") for t, x in _enderecos(p, s)]


def buscas(p):
    """Monta as buscas de cada site a partir das áreas, dos locais e do home office. Devolve {site: [alvos]}."""
    pt, en = _termos(p, "buscas"), _termos(p, "buscas_em_ingles")
    casa, locais, sites = p["home_office"]["aceita"], p["locais"], p["sites"]
    cidades = _unicos((c, l["uf"]) for l in locais for c in l["cidades"])
    ufs = _unicos(l["uf"] for l in locais)
    entre_aspas = lambda termos: " OR ".join(f'"{t}"' if " " in t else t for t in termos)
    grupos = lambda termos: [termos[i:i + 6] for i in range(0, len(termos), 6)]
    b = {
        "Gupy": [f"term={t}&state={ESTADOS[u]}" for t in pt for u in ufs] + [f"term={t}&workplaceTypes[]=remote" for t in pt if casa],
        "Sólides": [f"{_apelido(c)}-{u.lower()}/{_apelido(t)}" for t in pt for c, u in cidades] + [f"{l['uf'].lower()}/{_apelido(t)}" for t in pt for l in locais if not l["cidades"]]
                   + [f"remoto/{_apelido(t)}" for t in pt if casa],
        "freehire": [f"q={entre_aspas(g)}&q_fields=title&countries=br&work_mode=remote" for g in grupos(_unicos(pt + en)) if casa]
                    + [f"q={entre_aspas(g)}&q_fields=title&cities={','.join(c for c, _ in cidades)}" for g in grupos(pt) if cidades] + sites.get("freehire", []),
        "Indeed": [[t, f"{c}, {u}"] for t in pt for c, u in cidades] + [[t, ESTADOS[l["uf"]]] for t in pt for l in locais if not l["cidades"]] + [[t, "remote"] for t in pt if casa],
    }
    if p["vagas_de_fora"] and casa:
        b |= {"Himalayas": en, "Jobgether": en, "Workable": en, "GetOnBoard": en, "Jobicy": en, "We Work Remotely": sites.get("weworkremotely", []),
              "HireLATAM": ["hirelatam"], "Solvo Global": ["job-listing"]}
    b |= {"Amazon": sites.get("amazon", []), "Página da empresa": sites.get("greenhouse", [])}
    b |= {s["nome"]: [x for _, x in _enderecos(p, s)] for s in sites.get("outros", []) if s.get("automatico")}
    return {k: v for k, v in b.items() if v}


# ---------- Títulos ----------

def titulo_plano(titulo):
    """Tira também a marca de gênero: "Professor(a) de Matemática" e "Enfermeiro/a" viram o termo que a pessoa escreveria."""
    return re.sub(r"(?i)(?<=\w)(?:\s?\((?:[aoex]|[aoe]s)\)|/(?:[ao]s?|as)(?!\w))", "", plano(titulo))


def area_do_titulo(titulo, p):
    """Devolve (área, certeza). Certeza falsa: o título só serve se o texto combinar com o perfil.

    Se mais de uma área serve, fica a mais específica: em "Enfermeiro Auditor", "enfermeiro auditor" ganha de "enfermeiro".
    """
    t = titulo_plano(titulo)
    for campo, certeza in (("_titulos", True), ("_talvez", False)):
        achadas = [(max(len(m[0]) for m in a[campo].finditer(t)), a.get("pontos", 10), -i, a) for i, a in enumerate(p["_"]["areas"]) if a[campo].search(t) and not a["_evitar"].search(t)]
        if achadas:
            return max(achadas, key=lambda x: x[:3])[3], certeza
    return None, False


def principal():
    p = ler()
    if sys.argv[1:2] == ["titulo"]:
        import nota
        for titulo in sys.argv[2:]:
            area, certeza = area_do_titulo(titulo, p)
            situacao, _ = nota.ler_nivel(titulo, area, p) if area else ("", "")
            print(f"{titulo}: " + (f"{area['nome']}{'' if certeza else ', só se o texto combinar'}; nível {situacao}" if area else "fora dos cargos que você busca"))
        return
    b = buscas(p)
    total = sum(len(x) for s, x in b.items() if s != "Indeed")
    tem = [n for n, h in p["habilidades"].items() if h["tenho"] >= 0.7]
    falta = [n for n, h in p["habilidades"].items() if h["tenho"] <= 0.3]
    print("Perfil conferido, sem erros.")
    for a in p["areas"]:
        print(f"  {a['nome']}: palavras-chave {', '.join(a['palavras_chave']) or 'nenhuma, só o currículo'}; títulos {', '.join(a['titulos'])}")
    print(f"  Níveis: de {p['niveis']['de']} a {p['niveis']['ate']}. Contratos: {', '.join(p['contratos'])}.")
    print(f"  Habilidades: {len(tem)} que a pessoa tem, {len(falta)} que faltam ou são fracas.")
    if len(falta) < 3:
        print("  Aviso: quase nenhuma lacuna registrada. Sem elas, vaga que pede o que a pessoa não tem recebe nota alta demais.")
    print(f"\nBuscas por rodada: {total}, mais {len(b.get('Indeed', []))} no Indeed, se o conector estiver ligado")
    for site, alvos in b.items():
        print(f"  {site} ({len(alvos)}): " + "; ".join(" em ".join(x) if isinstance(x, list) else x for x in alvos[:4]) + (" ..." if len(alvos) > 4 else ""))
    for site, termo, endereco in para_abrir(p):
        print(f"  Para a pessoa abrir, {site}, {termo}: {endereco}")
    if total > MUITAS_BUSCAS:
        print(f"  Aviso: são muitas buscas. Os sites podem bloquear. Tire termos parecidos até ficar abaixo de {MUITAS_BUSCAS}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    principal()
