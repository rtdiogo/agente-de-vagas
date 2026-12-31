"""Lê o texto da vaga e devolve ressalvas, nota de 0 a 100 e prioridade, para qualquer área.

Aqui fica só o que vale para todo mundo: nível, contrato, benefícios, carreira, salário, modalidade. O que muda de pessoa
para pessoa (cargos, habilidades, cidades, pisos) vem de perfil.json.

Partes da nota: aderência 35 (requisitos 20, área 10, nível 5), empresa 25, carreira 15, benefícios 8, salário 7, local 10.
Vaga aplicável nunca é descartada: o que foge das preferências vira ressalva e limita a nota.
"""
import datetime as dt
import re

import perfil as pf
from perfil import plano, sem_acento, titulo_plano

I = re.I
PESO_PARTE = {"obrigatório": 1.0, "atividade": 0.6, "desejável": 0.3, "oferta": 0.0}

# Onde cada parte do anúncio começa. Depois de um marcador, o texto vale para aquela parte.
MARCADORES = {
    "pt": [
        ("obrigatório", r"Requisitos(?! [Dd]esej)|REQUISITOS(?! DESEJ)|Qualifica[çc][õo]es|QUALIFICA[ÇC][ÕO]ES|O que (voc[êe] precisa|esperamos|buscamos|procuramos)|[Pp]recisa ter|Pr[ée]-requisitos|PR[ÉE]-REQUISITOS|Forma[çc][ãa]o [Aa]cad[êe]mica|EXIG[ÊE]NCIAS|Exig[êe]ncias"),
        ("desejável", r"Desej[áa]ve(l|is)|DESEJ[ÁA]VE(L|IS)|[Rr]equisitos desej[áa]veis|Diferencia(l|is)|DIFERENCIA(L|IS)|[Vv]ai se destacar|Ser[áa] um (plus|diferencial)"),
        ("oferta", r"Benef[íi]cios(?! [Ff]isca)|BENEF[ÍI]CIOS(?! FISCA)|O que oferecemos|Oferecemos|OFERECEMOS|Informa[çc][õo]es adicionais|INFORMA[ÇC][ÕO]ES ADICIONAIS"),
        ("atividade", r"Responsabilidades|RESPONSABILIDADES|Atividades|ATIVIDADES|O que voc[êe] (vai|ir[áa]) fazer|[Dd]ia a dia|Atribui[çc][õo]es|ATRIBUI[ÇC][ÕO]ES"),
    ],
    "en": [
        ("obrigatório", r"(?im)^.{0,25}\b(requirements?|qualifications?|what (you.ll|you will|we.re looking|we are looking|you) (need|bring|for|have)|who you are|you have|must[- ]haves?|about you|experience and skills|skills (&|and) experience|requisitos)\b.{0,40}$"),
        ("desejável", r"(?im)^.{0,15}\b(nice[- ]to[- ]haves?|preferred( qualifications| skills)?|bonus( points)?|pluses|good to have|desirable|deseable)\b.{0,40}$"),
        ("oferta", r"(?im)^.{0,25}\b(benefits|perks|what we offer|we offer|compensation|why (join|work|you)|beneficios|about (us|the company))\b.{0,40}$"),
        ("atividade", r"(?im)^.{0,25}\b(responsibilit\w+|what you.ll do|what you will do|the role|about the (role|job|position)|duties|day[- ]to[- ]day|key functions|overview|responsabilidades)\b.{0,40}$"),
    ],
}
SUAVE = re.compile(r"no[çc][õo]es (de|em)|conhecimentos? b[áa]sic|desej[áa]ve|diferencia(l|is)\b|preferencial|ser[áa] um plus|vantagem|\bex\.?:|por exemplo|similar(es)?|ou (outr|equival)"
                   r"|exposure to|familiarity with|basic (knowledge|understanding)|\b(preferred|a plus|nice to have|bonus|desirable|ideally|advantage|or (similar|equivalent|other)|such as|e\.g\.|is helpful)\b", I)

TIPOS = {"estágio": r"est[áa]gi|\bintern(ship)?s?\b|externship|bolsista", "trainee": r"\btrainee|graduate program", "aprendiz": r"\baprendiz|\bapprentice", "temporário": r"tempor[áa]ri|\btemporary\b|\bseasonal\b",
         "freelance": r"\bfreelan|\bgig\b", "PJ": r"\bPJ\b|pessoa jur[íi]dica"}
CAMPO_CONTRATO = [("CLT", r"\bclt\b|efetiv"), ("PJ", r"\bpj\b|juridica|legal_entity|autonom|autonomous|prestador|cooperad"), ("estágio", r"estagi|intern"), ("trainee", r"trainee"), ("aprendiz", r"aprendiz|apprentice"),
                  ("temporário", r"tempor"), ("freelance", r"freelan")]
TALENTOS = re.compile(r"banco de (talentos|curr[íi]culos)|cadastro (de )?reserva|vagas futuras|oportunidades futuras|talent (pool|community|network)|pooling|future (opening|opportunit)|expression of interest", I)
POR_PROJETO = re.compile(r"\bAI (trainer|evaluator|training|tutor)|evaluator|annotat|freelance|\bgig\b", I)

BENEFICIOS = [("plano de saúde", 2.0, r"(plano|conv[êe]nio)( de)? (sa[úu]de|m[ée]dico)|(assist[êe]ncia|plano) m[ée]dic|health(care)? (insurance|plan|coverage|benefits|stipend)|medical (insurance|coverage)|private medical"),
              ("odontológico", 1.0, r"(plano|assist[êe]ncia|conv[êe]nio|m[ée]dic[oa] e) (odont|dental)|sa[úu]de e odont|\bodontol[óo]gico|\bdental (insurance|coverage|plan)"),
              ("alimentação ou refeição", 1.5, r"(vale|aux[íi]lio|ticket)[- ]?(alimenta|refei)|\bV[AR]\b|refeit[óo]rio|cart[ãa]o de benef|cesta b[áa]sica"),
              ("participação nos lucros", 1.5, r"\bPLR\b|\bPPR\b|b[ôo]nus (anual|semestral|por)|participa[çc][ãa]o nos (lucros|resultados)|\bbonus(es)?\b(?! points)|\bequity\b|stock options|profit[- ]shar"),
              ("previdência", 1.0, r"previd[êe]ncia privada|401\(?k|retirement|pension"), ("seguro de vida", 0.5, r"seguro de vida|life insurance"), ("academia", 0.5, r"gympass|wellhub|total ?pass|\bgym\b"),
              ("apoio a estudo", 0.5, r"(bolsa|aux[íi]lio|incentivo|subs[íi]dio)[^.\n]{0,20}(estudo|educa|faculdade|p[óo]s|idioma)|parcerias?[^.\n]{0,30}(faculdade|universidade)|(learning|education|training|development)[^.\n]{0,15}(budget|stipend|allowance|reimburs)"),
              ("creche", 0.5, r"creche|parental leave|maternity"), ("folga extra ou férias pagas", 0.5, r"day ?off|folga|paid (time off|vacation|holidays|leave)|\bPTO\b")]
CARREIRA = [(3, r"plano de carreira|carreira em y|trilha[s]? de (carreira|cargo|desenvolv)|plano de cargos|career (path|progression|ladder|growth)|growth path"),
            (2, r"universidade corporativa|academia corporativa|plataforma de (curso|aprend)|treinamentos? (interno|cont[íi]nuo)|educa[çc][ãa]o continuada|resid[êe]ncia"),
            (2, r"(bolsa|aux[íi]lio|incentivo|subs[íi]dio)[^.\n]{0,25}(estudo|educa|faculdade|p[óo]s|idioma)|(learning|education|development)[^.\n]{0,15}(budget|stipend|program|opportunit)"),
            (1, r"ciclo de (performance|avalia)|feedback|recrutamento interno|crescimento profissional|desenvolvimento profissional|performance review|mentor|professional (growth|development)")]
AGREGADORES = {"jobbol", "bebee", "talent.com", "jooble", "netvagas", "empregos.com.br", "trabalha brasil", "bne", "catho", "infojobs", "gi group", "randstad", "michael page", "robert half", "jobgether",
               "pagina de carreira", "pagina de carreiras", "confidencial", "empresa confidencial", "nao informado", "nao informada"}

MODELO_DITO = re.compile(r"\b(?:modelo|modalidade|regime|formato)(?: de (?:trabalho|atua[çc][ãa]o|contrata[çc][ãa]o))?\s*[:\-–]\s*(h[íi]brid[oa]|presencial)\b(?![^.\n]{0,40}(?:remot|home))", I)
NAO_E_EMPRESA = re.compile(r"\bpcds?\b|defici[êe]ncia|home ?office|remot[oa]|h[íi]brid|presencial|\bclt\b|\bpj\b|j[úu]nior|\bpleno\b|s[êe]nior|tempor[áa]ri|efetiv|est[áa]gi|\bvagas?\b|afirmativa", I)
# "Specialist" em inglês é cargo comum, então não conta como especialista. "Expert" e "coordinator" também variam demais.
NIVEL_NO_TITULO = {"assistente": r"\b(auxiliar|assistente|ajudante|assistant|clerk)\b", "junior": r"\b(jr|junior|entry[- ]level)\b", "pleno": r"\b(pl|pleno|mid|mid[- ]level|ii)\b", "senior": r"\b(sr|senior|iii)\b",
                   "especialista": r"\b(especialista|principal|staff)\b", "lideranca": r"\b(coordenador\w*|supervisor\w*|lider\w*|lead|leader|encarregad\w*)\b",
                   "gerencia": r"\b(gerente|manager|diretor\w*|director|head|chief|superintendente)\b"}
ESCRITO = {"estagio": "estágio", "assistente": "assistente ou auxiliar", "junior": "júnior", "pleno": "pleno", "senior": "sênior", "especialista": "especialista", "lideranca": "liderança", "gerencia": "gerência ou direção"}
SENIOR_NO_TEXTO = re.compile(r"(?:senioridade|seniority|n[ií]vel|level)\W{0,6}s[êe]nior\b|senior[- ]level experience"
                             r"|(?:buscamos|buscando|em busca de|procuramos|procurando|looking for|hiring|seeking)[^.\n]{0,60}\b(?:s[êe]nior|sr)\b(?! (?:management|leader|stakeholder|executive))[^.\n]{0,25}", I)
FAIXA_DE_ANOS = re.compile(r"(\d{1,2})\s?\+?\s?(?:a|e|to|até|-|–|—)\s?\d{1,2}\s?\+?\s?(?=years?|anos)", I)

NOME_DO_IDIOMA = {"ingles": "inglês", "espanhol": "espanhol", "frances": "francês", "alemao": "alemão", "italiano": "italiano", "japones": "japonês", "mandarim": "mandarim"}
IDIOMAS = {"ingles": r"ingl[êe]s|english", "espanhol": r"espanhol|spanish|espa[ñn]ol", "frances": r"franc[êe]s|french", "alemao": r"alem[ãa]o|german", "italiano": r"italian[oa]?", "japones": r"japon[êe]s|japanese", "mandarim": r"mandarim|mandarin|chin[êe]s|chinese"}
FORTE = r"fluen\w*|avan[çc]ad\w*|advanced|proficien\w*|bilingual|bil[íi]ngue|native|nativo|obrigat[óo]ri\w*|required|mandatory|conversa[çc][ãa]o"

PAISES = r"united states|\bUSA\b|canada|philippines|south africa|\bindia\b|pakistan|mexico|m[ée]xico|colombia|argentina|\bchile\b|\bper[uú]\b|\bspain\b|europe|\bEMEA\b|\bAPAC\b|united kingdom|\bUK\b|australia|\bAUNZ\b|dubai"
DAQUI = r"bra[sz]il|latam|latin america|south america|americas|worldwide|global|anywhere"
ABERTA = re.compile(r"\b(brazil|brasil|latam|latin america|latinoam|south america|america do sul|americas|anywhere|worldwide|world|global)|^remote$", I)
TITULO_DE_OUTRO_PAIS = re.compile(rf"({PAISES})(?!\w*[^|,(]{{0,15}}(client|firm|hours|account|business|customer))", I)
OUTRO_PAIS = re.compile(r"(must|need to|required to) (be (located|based|a resident)|reside|live)[^.\n]{0,25}(U\.?S\.?A?\b|united states|canada|\bUK\b|united kingdom|europe|mexico|colombia|argentina|philippines|india)"
                        r"|authori[sz]ed to work in the (U\.?S|united states)|(U\.?S\.?|united states|canada)[- ](residents|citizens|based candidates) only|security clearance", I)
MORA_FORA = re.compile(r"(?:candidates?|speakers?|professionals?|applicants?|you|looking for (?:an? )?[^.\n]{0,70})[^.\n]{0,40}\b(?:currently |be |are )?(?:resid(?:e|ing)|based|located|living) in ([^.\n;]{3,80})", I)
SIMBOLO = {"USD": "US$", "EUR": "€", "GBP": "£", "CAD": "CA$", "BRL": "R$"}
NOME_DA_MOEDA = {"USD": "Dólar", "EUR": "Euro", "GBP": "Libra", "CAD": "Dólar canadense", "BRL": "Real"}
HORAS_MES, SEMANAS_MES, DIAS_MES = 160, 4.33, 21


# ---------- Leitura ----------

def idioma(v):
    t = " " + sem_acento(v["titulo"] + " " + v["texto"][:3000]) + " "
    conta = lambda palavras: sum(t.count(f" {p} ") for p in palavras)
    n = dict(pt=conta(("de", "e", "para", "com", "voce", "nao", "em", "uma", "dos", "da", "do")), en=conta(("the", "and", "of", "to", "with", "you", "for", "our", "in", "is")), es=conta(("el", "los", "las", "y", "con", "una", "del", "en", "la", "para")))
    if max(n.values()) < 3:
        return "en" if v.get("mundo") and not re.search(r"[ãõç]", v["titulo"], I) else "pt"
    return max(n, key=n.get)


def partes_do_texto(texto, lingua):
    pontos = sorted((m.start(), parte) for parte, p in MARCADORES["pt" if lingua == "pt" else "en"] for m in re.finditer(p, texto))

    def onde(pos):
        atual = "atividade"
        for ini, parte in pontos:
            if ini > pos:
                break
            atual = parte
        return atual
    return onde


def frase(t, ini, fim):
    a = max(t.rfind(c, 0, ini) for c in ".;\n•·") + 1
    fins = [i for i in (t.find(c, fim) for c in ".;\n•·") if i >= 0]
    return t[a:min(fins) if fins else len(t)]


def ler_habilidades(v, perfil, lingua):
    """Para cada habilidade citada, guarda a parte mais exigente do anúncio em que ela aparece."""
    t, onde, achadas = plano(v["texto"]), partes_do_texto(v["texto"], lingua), {}
    mesmo_tamanho = len(t) == len(v["texto"])
    onde = onde if mesmo_tamanho else partes_do_texto(t, lingua)
    titulo = titulo_plano(v["titulo"])
    for nome, p in perfil["_"]["habilidades"].items():
        if p.search(titulo):
            achadas[nome] = "obrigatório"  # o que está no título é o centro da vaga
            continue
        for m in p.finditer(t):
            parte = onde(m.start())
            if parte == "obrigatório" and SUAVE.search(frase(t, m.start(), m.end())):
                parte = "desejável"
            if PESO_PARTE[parte] > PESO_PARTE.get(achadas.get(nome), -1):
                achadas[nome] = parte
    return {k: p for k, p in achadas.items() if p != "oferta"}


def ler_nivel(titulo, area, perfil):
    """Devolve (situação, nível): situação é "certo", "acima", "abaixo", "bem abaixo" ou "não informado".

    Antes de ler, tira do título o nome do próprio cargo: em "Assistente Social" ou "Gerente de Projetos", a palavra é da profissão.
    """
    resto = sem_acento(area["_titulos"].sub(" ", titulo_plano(titulo)))
    achados = [n for n, p in NIVEL_NO_TITULO.items() if re.search(p, resto)]
    if not achados:
        return "não informado", ""
    ordem = pf.NIVEIS.index
    de, ate = ordem(perfil["niveis"]["de"]), ordem(area.get("nivel_ate") or perfil["niveis"]["ate"])
    if any(de <= ordem(n) <= ate for n in achados):  # "Júnior, Pleno e Sênior" serve para os três
        return "certo", next(n for n in achados if de <= ordem(n) <= ate)
    if ordem(achados[-1]) > ate:
        return "acima", achados[-1]
    return ("bem abaixo" if de - ordem(achados[-1]) >= 2 else "abaixo"), achados[-1]


def ler_modalidade(v):
    t, tit = v["texto"], v["titulo"]
    # Há site que marca home office em vaga híbrida. Se o anúncio diz o modelo com todas as letras, vale o anúncio.
    dito = MODELO_DITO.search(t) if v["modalidade"] == "home office" and v["cidade"] and not re.search(r"home ?office|remot", tit, I) else None
    if dito:
        return "híbrido" if sem_acento(dito[1]).startswith("hibrid") else "presencial"
    if v["modalidade"] == "home office" or re.search(r"home ?office|100% remot|\bremot[oa]\b", tit, I):
        return "home office"
    if re.search(r"h[íi]brid", tit, I):
        return "híbrido"
    for m in re.finditer(r"(modelo|modalidade|regime|formato|local|contrato)[^.;\n]{0,25}:? ?(100% )?(remot|home ?office)|100% (remot|home ?office)|totalmente remot", t, I):
        volta = t[max(0, m.start() - 30):m.end() + 60]
        # "4x1, um dia em casa" não é home office.
        return "híbrido" if re.search(r"\d ?x ?\d|\dx|(na|por|da) semana|dias? |h[íi]brid", volta, I) else "home office"
    if v["modalidade"]:
        return "híbrido" if v["modalidade"] == "presencial" and v.get("mundo") and re.search(r"\bhybrid\b", t, I) else v["modalidade"]
    if re.search(r"local de?o? trabalho: ?presencial|(modelo|modalidade|regime|atua[çc][ãa]o)[^.;\n]{0,20}presencial|100% presencial", t, I):
        return "presencial"
    if re.search(r"h[íi]brid|\bhybrid\b", t, I):
        return "híbrido"
    return "presencial" if re.search(r"\bpresencial\b", t, I) else None


def ler_faixa(v):
    """Devolve (moeda, mínimo, máximo, período) de salário em moeda estrangeira, do campo do site ou do texto."""
    if v.get("faixa"):
        return (v["moeda"] or "USD", *v["faixa"])
    if not v.get("mundo"):
        return None
    num = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?(k)?"
    for m in re.finditer(rf"(US\$|USD|\$|€|£)\s?{num}(?:\s?(?:USD)?\s?(?:-|–|—|to)\s?(?:US\$|USD|\$|€|£)?\s?{num})?[^.\n\d]{{0,30}}?(?:/|per |an? |\b)(hour|hr|month|mo|year|yr|annum|annual|annually|monthly|hourly)\b", v["texto"], I):
        a, b = (float(x.replace(",", "")) * (1000 if k else 1) if x else None for x, k in ((m[2], m[3]), (m[4], m[5])))
        per = {"h": "hora", "m": "mês", "y": "ano", "a": "ano"}[m[6][0].lower()]
        limites = {"hora": (3, 400), "mês": (300, 40000), "ano": (5000, 400000)}[per]
        antes = v["texto"][max(0, m.start() - 70):m.start()]
        if re.search(r"\b(spend|spent|revenue|raised|funding|ARR|budget|sales|clients?|customers?|savings?)\b[^.\n]*$", antes, I):
            continue  # dinheiro da empresa ou do cliente, não salário
        if all(x is None or limites[0] <= x <= limites[1] for x in (a, b)):
            return {"€": "EUR", "£": "GBP"}.get(m[1], "USD"), a, b, per
    return None


def em_reais_por_mes(faixa, taxas):
    if not faixa or faixa[0] not in taxas:
        return None
    vezes = {"hora": HORAS_MES, "dia": DIAS_MES, "semana": SEMANAS_MES, "mês": 1, "ano": 1 / 12}[faixa[3]]
    return round((faixa[1] or faixa[2]) * vezes * taxas[faixa[0]])  # pela ponta de baixo: é o que dá para contar como certo


def escrever_faixa(faixa, mensal):
    if not faixa:
        return ""
    moeda, a, b, per = faixa
    f = lambda n: f"{n:,.0f}".replace(",", ".")
    valor = f"{f(a)} a {f(b)}" if a and b and round(a) != round(b) else f(a or b)
    return f"{SIMBOLO.get(moeda, moeda)} {valor} por {per}" + (f" (a partir de R$ {f(mensal)} por mês{', em tempo integral' if per == 'hora' else ''})" if mensal and (moeda, per) != ("BRL", "mês") else "")


def ler_moeda(v, faixa):
    if faixa:
        return NOME_DA_MOEDA.get(faixa[0], faixa[0])
    if v.get("mundo") and re.search(r"(paid|salary|compensation|payments?|pay|rate)[^.\n]{0,50}(\bUSD\b|US\$|U\.?S\.? dollars)", v["texto"], I):
        return "Dólar"
    if re.search(r"(pagamento|pag[ao]|sal[áa]rio|remunera[çc][ãa]o|receb\w+)[^.\n]{0,40}(d[óo]lar|\bUSD\b|US\$)", v["texto"], I):
        return "Dólar"
    return "A confirmar" if v.get("mundo") and not v["uf"] and idioma(v) != "pt" else "Real"


def ler_salario(v):
    """Maior valor mensal em reais declarado, ou None. Só aceita número ligado a salário ou a período mensal."""
    if v.get("salario"):
        return float(v["salario"]) if v["salario"] >= 900 else None
    valores = []
    for m in re.finditer(r"R\$ ?(\d{1,3}(?:\.\d{3})+|\d{3,5})(?:,\d{2})?", v["texto"]):
        n = float(m.group(1).replace(".", ""))
        antes, depois = v["texto"][max(0, m.start() - 60):m.start()], v["texto"][m.end():m.end() + 40]
        perto = re.split(r"[\n;•]", antes)[-1]
        if re.search(r"vale|aux[íi]lio|ticket|alimenta|refei|\bV[AR]\b|b[ôo]nus|benef[íi]cio", perto, I):
            continue
        if 900 <= n <= 60000 and (re.search(r"sal[áa]ri|remunera|pagamento|faixa", antes, I) or re.search(r"por m[êe]s|mensa|/m[êe]s", depois, I)):
            valores.append(n)
    return max(valores) if valores else None


def achar_empresa(v, empresas):
    """Descobre quem contrata por trás de agregadores e casa com o cadastro de empresas."""
    nome = re.sub(r"^(novas oportunidades (na|no)|encontre aqui uma vaga n[ao]|trabalhe (com a|com o|na|no|conosco)|vem pr[oa] time|vagas?|carreiras?|oportunidades? de vagas?( -)?)\s+|[!#]+", "", v["empresa"], flags=I).strip()
    if sem_acento(nome) in AGREGADORES or not nome:
        m = [x for x in re.findall(r"\(([^()]{3,40})\)", v["titulo"]) if not NAO_E_EMPRESA.search(x)]
        nome = m[-1].strip() if m else ("Jobgether" if sem_acento(nome) == "jobgether" else "")
    alvo = sem_acento(nome)
    for e in empresas:
        if any(re.search(rf"\b{re.escape(sem_acento(a))}\b", alvo) for a in e["apelidos"]):
            return e["nome"], e
    return nome or "Não informada", None


# ---------- Vaga aplicável ou não ----------

def contratos_da_vaga(v):
    """Tipos de contrato que o site informa. Conjunto vazio quando não dá para saber."""
    campo = sem_acento(" ".join(v["contratos"]) + " " + re.sub(r"vacancy_type_effective", "clt", v.get("tipo") or ""))
    return {nome for nome, p in CAMPO_CONTRATO if re.search(p, campo)}


def motivo_fora(v, hoje, perfil):
    """Só sai da lista o que não é vaga aplicável. Devolve o motivo ou None."""
    area, certeza = pf.area_do_titulo(v["titulo"], perfil)
    if not area:
        return "Fora dos cargos que você busca"
    if not certeza and v["texto"]:
        hab = ler_habilidades(v, perfil, idioma(v))
        if sum(perfil["habilidades"][h]["tenho"] >= 0.7 for h in hab) < 3:
            return "Cargo próximo, mas o texto combina pouco com o seu perfil"
    return situacao(v, hoje, perfil)


def situacao(v, hoje, perfil):
    """Contrato que não serve, país, vaga encerrada ou anúncio velho."""
    tit, txt, aceitos = v["titulo"], v["texto"], set(perfil["contratos"])
    prazo_vencido = bool(v["prazo"] and v["prazo"] < hoje.isoformat())
    if v.get("tipo") == "encerrada" or (prazo_vencido and v["fonte"] != "Sólides"):
        return "Encerrada"
    if TALENTOS.search(tit) or v.get("tipo") == "vacancy_type_talent_pool":
        return "Banco de talentos"
    de_fora = v.get("mundo") and ler_moeda(v, ler_faixa(v)) != "Real"
    aceitos |= {"PJ", "freelance"} if de_fora and perfil["pj_em_moeda_estrangeira"] else set()
    no_titulo = {n for n, p in TIPOS.items() if re.search(p, tit, I)}
    if no_titulo and not no_titulo & aceitos:
        return f"Contrato que você não busca: {', '.join(sorted(no_titulo))}"
    campo = contratos_da_vaga(v)
    if campo and not campo & aceitos:
        return f"Contrato que você não busca: {', '.join(sorted(campo))}"
    if "CLT" in aceitos and "PJ" not in aceitos and not campo and re.search(r"(contrata[çc][ãa]o|regime|modelo|modalidade|v[íi]nculo|contrato)[^.;\n]{0,25}(\bPJ\b|pessoa jur[íi]dica)", txt, I) and not re.search(r"\bCLT\b", txt):
        return "Contrato que você não busca: PJ"
    if v.get("mundo"):
        fora = any(re.search(PAISES + r"|\bUSA?\b|\bUK\b|denmark|taiwan|hong kong|texas", m[1], I) and not re.search(DAQUI + r"|s[ãa]o paulo|remote", m[1], I) for m in MORA_FORA.finditer(txt))
        aceita = not v["locais"] or any(ABERTA.search(sem_acento(x)) for x in v["locais"]) or bool(v["uf"])
        if not aceita or fora or OUTRO_PAIS.search(tit + "\n" + txt) or (TITULO_DE_OUTRO_PAIS.search(tit) and not re.search(DAQUI, tit, I)):
            return "Não aceita quem mora no Brasil"
    # Vaga antiga só sai se nada indicar que ainda aceita inscrição.
    idade_max = perfil["idade_maxima_dias"]
    sempre_aberta = v["fonte"] in ("Amazon", "Página da empresa", "HireLATAM", "Solvo Global")
    if not sempre_aberta and v["publicada"] and (hoje - dt.date.fromisoformat(v["publicada"])).days > idade_max and (prazo_vencido or not v["prazo"]):
        return f"Mais de {idade_max} dias e sem inscrição aberta"
    return None


# ---------- Nota ----------

def lista(itens):
    itens = list(itens)
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def reais(n):
    return "R$ " + f"{n:,.0f}".replace(",", ".")


def nota_de_nivel(v, area, perfil, atencao):
    """Devolve (pontos, teto)."""
    t = v["texto"]
    situacao_, nivel = ler_nivel(v["titulo"], area, perfil)
    ate = area.get("nivel_ate") or perfil["niveis"]["ate"]
    pontos, teto = 5, None
    if situacao_ == "acima":
        atencao.append(f"Nível de {ESCRITO[nivel]}, acima do que você busca.")
        pontos, teto = 0, perfil["nota"]["teto_nivel_acima"]
    elif situacao_ in ("abaixo", "bem abaixo"):
        atencao.append(f"Nível de {ESCRITO[nivel]}, abaixo do que você busca.")
        pontos = 1 if situacao_ == "abaixo" else 0
    m = next((m for m in SENIOR_NO_TEXTO.finditer(t) if not re.search(r"j[úu]nior|pleno", m[0], I)), None)
    if m and situacao_ in ("não informado", "certo") and nivel != "senior" and pf.NIVEIS.index(ate) < pf.NIVEIS.index("senior"):
        if situacao_ == "certo":
            atencao.append("O texto fala em sênior, diferente do título: confirmar o nível.")
        else:
            atencao.append("O texto pede nível sênior, acima do que você busca.")
            pontos, teto = 0, perfil["nota"]["teto_nivel_acima"]
    # De 1 a 15: acima disso costuma ser a idade da empresa. Em "3 a 5 anos" vale o menor.
    texto_anos = FAIXA_DE_ANOS.sub(r"\1 ", t)
    anos = [int(a or b) for a, b in re.findall(r"(\d{1,2})\s?\+?\s?(?:years?|anos)[^.\n]{0,40}experi|experi[êe]n(?:ce|cia)[^.\n\d]{0,30}(\d{1,2})\s?\+?\s?(?:years?|anos)", texto_anos, I) if 1 <= int(a or b) <= 15]
    tem = perfil["anos_de_experiencia"]
    if anos and max(anos) > tem:
        atencao.append(f"Pede {max(anos)} anos de experiência, e você tem {tem:g}.")
        pontos = min(pontos, 0 if max(anos) - tem >= 3 else 2)
    return pontos, teto


def nota_do_local(v, modo, perfil, ressalvas, atencao):
    """Devolve (pontos, piso, precisa mudar de cidade)."""
    if modo == "home office":
        casa = perfil["home_office"]
        if not casa["aceita"]:
            ressalvas.append("É home office, que você não busca")
            return 0, casa["piso"], False
        return casa["pontos"], casa["piso"], False
    cidade, uf = sem_acento(v["cidade"]), v["uf"]
    if not cidade and not uf and not perfil["locais"]:
        ressalvas.append("Não é home office, que é o que você busca")
        return 0, 0, False
    do_estado = [l for l in perfil["locais"] if l["uf"] == uf or (not uf and cidade in map(sem_acento, l["cidades"]))]
    local = next((l for l in do_estado if cidade in map(sem_acento, l["cidades"])), None) or next((l for l in do_estado if not l["cidades"]), None)
    if not local and do_estado and not cidade:
        local = do_estado[0]
        atencao.append("Cidade não informada.")
    if modo is None:
        atencao.append("Modalidade não informada.")
    if not local:
        ressalvas.append("Fora das suas cidades" if v["cidade"] or uf else "Local não informado")
        return 0, max([l["piso"] for l in perfil["locais"]] + [perfil["home_office"]["piso"]]), True
    pontos = local["pontos"][modo or "presencial"]
    if pontos is None:
        ressalvas.append(f"{(modo or 'presencial').capitalize()} em {v['cidade'] or uf}, fora da sua preferência")
    return pontos or 0, local["piso"], local["mudanca"]


def avaliar(v, perfil, empresas, hoje, revisao=None):
    t, lingua = v["texto"], idioma(v)
    area, certeza = pf.area_do_titulo(v["titulo"], perfil)
    hab, tenho = ler_habilidades(v, perfil, lingua), {n: h["tenho"] for n, h in perfil["habilidades"].items()}
    decisivas = {n for n, h in perfil["habilidades"].items() if h.get("decisiva")}
    nome_emp, emp = achar_empresa(v, empresas)
    modo = ler_modalidade(v)
    ressalvas, atencao = [], []

    # Aderência: 20 por requisitos, 10 pela área, 5 pelo nível.
    soma = sum(PESO_PARTE[p] * tenho[h] for h, p in hab.items())
    peso = sum(PESO_PARTE[p] for p in hab.values())
    requisitos = 20 * (soma + 1.4) / (peso + 2)  # poucos requisitos citados puxam para o meio, não para o máximo
    pontos_area = area.get("pontos", 10) if certeza else min(6, area.get("pontos", 10))
    tudo = plano(v["titulo"] + "\n" + t)
    quero = [n for n, p in perfil["_"]["quero"].items() if p.search(tudo)]
    evito = [n for n, p in perfil["_"]["evito"].items() if p.search(tudo)]
    pontos_area = max(0, min(10, pontos_area + min(3, len(quero)) - 2 * min(2, len(evito))))
    if evito:
        atencao.append(f"Tem algo que você prefere evitar: {lista(evito)}.")
    nivel, teto = nota_de_nivel(v, area, perfil, atencao)
    # Média esconde requisito decisivo: o que é obrigatório e falta desconta à parte e vira ressalva.
    faltam = [h for h, p in hab.items() if h in decisivas and tenho[h] <= 0.2 and p == "obrigatório"]
    if faltam:
        ressalvas.append("Exige " + lista(faltam))
    desconto = min(8, 4 * bool(faltam) + 2 * max(0, len(faltam) - 1))
    for i, p in IDIOMAS.items():
        if perfil["idiomas"].get(i, 0) >= 0.5:
            continue
        exige = next((m for m in re.finditer(rf"\b(?:{p})\b[^.;\n]{{0,30}}\b(?:{FORTE})|\b(?:{FORTE})\b[^.;\n]{{0,30}}\b(?:{p})\b", t, I) if not SUAVE.search(frase(t, m.start(), m.end()))), None)
        if exige or re.search(rf"\b(?:{p})\b", v["titulo"], I):
            ressalvas.append(f"Exige {NOME_DO_IDIOMA[i]}")
            desconto = min(12, desconto + 4)
        elif (i, lingua) in (("ingles", "en"), ("espanhol", "es")) and t:
            ressalvas.append(f"Anúncio em {NOME_DO_IDIOMA[i]}, idioma que não está no seu perfil")
            desconto = min(12, desconto + 4)
    if not t:
        ressalvas.append("O site não mostra os requisitos, abrir para conferir")
        requisitos = 10
    elif len(hab) < 2:
        atencao.append("O anúncio diz pouco sobre os requisitos, abrir para conferir.")
    aderencia = max(0, round(requisitos + pontos_area + nivel - desconto))
    lacunas = [h for h, p in hab.items() if tenho[h] <= 0.3 and p == "obrigatório" and h not in faltam]
    if lacunas:
        atencao.insert(0, f"Pede {lista(lacunas)}, que não {'está' if len(lacunas) == 1 else 'estão'} no seu currículo.")

    # Empresa: cadastro checado ou pontos provisórios.
    if emp:
        p_emp, porte = emp["selo"] + emp["porte"] + emp["sem_crise"] + emp["afinidade"], emp["porte"]
        checada = bool(emp["checada_em"] and (hoje - dt.date.fromisoformat(emp["checada_em"])).days <= 90)
        if emp["ressalva"]:
            ressalvas.append(emp["ressalva"])
        elif emp["observacao"]:
            atencao.append(emp["observacao"])
    else:
        p_emp, porte, checada = 7, 2, False
    if not checada:
        atencao.append("Empresa ainda não checada.")

    carreira = 4 + sum(p for p, rx in CARREIRA if re.search(rx, t, I)) + (3 if porte >= 6 else 2 if porte >= 4 else 0)
    if emp:  # empresa em crise não oferece futuro, mesmo sendo grande
        carreira += (emp["selo"] >= 6) + (emp["afinidade"] >= 4) - 3 * bool(emp["ressalva"])
    if POR_PROJETO.search(v["titulo"]) and "freelance" not in perfil["contratos"]:
        ressalvas.append("Trabalho por projeto, sem estabilidade")
        carreira = min(carreira, 4)
    carreira = max(1, min(15, carreira))

    # Benefícios valem no texto todo: muitos anúncios não usam o título "Benefícios".
    oferta = t + " " + " ".join(v["beneficios"])
    achados = [p for _, p, rx in BENEFICIOS if re.search(rx, oferta, I)]
    if achados:
        beneficios = max(2, min(8, round(sum(achados))))
    elif re.search(r"vale[- ]?transporte|aux[íi]lio[- ]combust", oferta, I):
        beneficios = 1
        atencao.append("Só oferece transporte.")
    else:
        beneficios = 4
        atencao.append("Benefícios não informados.")

    # Local e salário
    local, piso, mudanca = nota_do_local(v, modo, perfil, ressalvas, atencao)
    faixa = ler_faixa(v)
    moeda = ler_moeda(v, faixa)
    salario = em_reais_por_mes(faixa, perfil["cambio"]) if faixa else ler_salario(v)
    if salario and salario < 900:
        salario = None  # valor por hora ou por tarefa informado como mensal
    p_sal = None
    if salario and piso and salario < piso:
        p_sal = 0
        ressalvas.append(f"Paga {reais(salario)}, abaixo do piso de {reais(piso)}")
    elif salario:
        p_sal = min(perfil["nota"]["pontos_salario"], round(3 + 8 * (salario / piso - 1))) if piso else 5
    elif mudanca and piso:
        atencao.append(f"Exige mudança e não informa salário: confirmar se paga {reais(piso)} ou mais.")
    if moeda not in ("Real", "A confirmar"):
        atencao.insert(0, "Paga em moeda estrangeira. Se for contrato PJ, não tem os direitos da CLT.")
    elif moeda == "A confirmar":
        atencao.append("Vaga de fora: confirmar a moeda e o tipo de contrato.")

    exclusiva = v["pcd"] or re.search(r"(exclusiv|afirmativ)[^.\n]{0,30}(\bPCD|pessoas? com defici)", v["titulo"] + "\n" + t[:1500], I)
    if exclusiva and not perfil["pcd"]:
        ressalvas.append("Exclusiva para pessoas com deficiência")
    if v["prazo"] and v["prazo"] < hoje.isoformat():
        atencao.append("O prazo informado já passou, confirmar se segue aberta.")
    elif v["publicada"] and (hoje - dt.date.fromisoformat(v["publicada"])).days > 30:
        atencao.append("Publicada há mais de 30 dias, confirmar se segue aberta.")

    partes = [aderencia, p_emp, carreira, beneficios, p_sal, local]
    fortes = sorted((h for h in hab if tenho[h] >= 0.7), key=lambda h: -PESO_PARTE[hab[h]])[:6]
    combina = f"Vaga de {area['nome']}" + (", em inglês" if lingua == "en" else ", em espanhol" if lingua == "es" else "") + "."
    combina += f" Você já tem: {lista(fortes)}." if fortes else ""
    combina += f" Tem o que você quer: {lista(quero)}." if quero else ""
    return fechar(v, perfil, revisao, partes, ressalvas, combina, " ".join(dict.fromkeys(atencao)), checada, teto, empresa=nome_emp, modalidade=modo, salario=salario,
                  area=area["nome"], moeda=moeda, salario_texto=escrever_faixa(faixa, salario))


def fechar(v, perfil, revisao, partes, ressalvas, combina, atencao, checada, teto=None, **campos):
    """Aplica a revisão do Claude, soma as partes e define a prioridade. O teto segura a vaga de nível acima."""
    revisada = bool(revisao)
    if revisao:
        partes, ressalvas = revisao.get("partes", partes), revisao.get("ressalvas", ressalvas)
        combina, atencao = revisao.get("combina", combina), revisao.get("atencao", atencao)

    def total(ps):
        # Salário não informado sai da conta, em vez de valer zero.
        r = round(100 * sum(x for x in ps if x is not None) / (100 if ps[4] is not None else 100 - perfil["nota"]["pontos_salario"]))
        r = min(r, teto) if teto else r
        return min(r, perfil["nota"]["teto_com_ressalva"]) if ressalvas else r
    nota = total(partes)
    # Quanto valeria se a empresa se mostrasse boa: serve para decidir quem checar primeiro.
    potencial = nota if checada else max(nota, total([partes[0], 18, min(15, partes[2] + 2)] + partes[3:]))
    return dict(v, partes=partes, ressalvas=ressalvas, nota=nota, prioridade=prioridade(nota, perfil), potencial=potencial, empresa_checada=checada,
                combina=combina, atencao=atencao, revisada=revisada, **campos)


def prioridade(nota, perfil):
    return "Alta" if nota >= perfil["nota"]["alta"] else "Média" if nota >= perfil["nota"]["media"] else "Baixa"
