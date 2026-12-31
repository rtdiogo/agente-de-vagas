"""Confere a leitura do perfil, os termos e as buscas. Uso: python agente/testes/testar_perfil.py"""
import copy

from apoio import RAIZ, conferir, exemplo, fim, pf, pronto

for arq in sorted((RAIZ / "exemplos").glob("*.json")):
    conferir(f"exemplo {arq.stem} é válido", pf.conferir(exemplo(arq.stem)) == [])

acha = lambda termos, texto: bool(pf.padrao(termos).search(pf.plano(texto)))
conferir("termo ignora acento e maiúsculas", acha(["gestão de equipe"], "GESTAO DE EQUIPE") and acha(["prontuario"], "Prontuário eletrônico"))
conferir("termo casa só com palavra inteira", not acha(["java"], "javascript") and acha(["java"], "Java, SQL"))
conferir("asterisco vale por qualquer final", acha(["enfermeir*"], "Enfermeira(o)") and not acha(["enfermeir"], "Enfermeira"))
conferir("sigla curta não casa com palavra comum", acha(["IA"], "uso de IA") and not acha(["IA"], "ele ia ao trabalho") and not acha(["TI"], "Para ti"))
conferir("termos com símbolo funcionam", acha(["c#", ".net"], "C# avançado") and acha([".net"], "plataforma .NET 8"))
conferir("hífen, barra e espaço se equivalem", acha(["back end"], "Back-End") and acha(["pos graduacao"], "pós-graduação"))
conferir("sem termos, não casa com nada", not acha([], "qualquer texto"))


def com(mudar):
    p = copy.deepcopy(exemplo("enfermagem"))
    mudar(p)
    return " ".join(pf.conferir(p))


conferir("avisa quando falta a área", "areas" in com(lambda p: p.pop("areas")))
conferir("avisa sobre termo curto demais", "curto demais" in com(lambda p: p["areas"][0].update(titulos=["a*"])))
conferir("avisa sobre nível que não existe", "niveis" in com(lambda p: p["niveis"].update(ate="chefe")))
conferir("avisa sobre níveis invertidos", "acima" in com(lambda p: p.update(niveis={"de": "senior", "ate": "junior"})))
conferir("avisa sobre estado errado", "sigla" in com(lambda p: p["locais"][0].update(uf="Pernambuco")))
conferir("avisa sobre habilidade fora de 0 a 1", "0 a 1" in com(lambda p: p["habilidades"]["UTI"].update(tenho=5)))
conferir("avisa sobre contrato que não existe", "contratos" in com(lambda p: p.update(contratos=["carteira"])))
conferir("avisa se nenhuma vaga serviria", "nenhuma vaga" in com(lambda p: p.update(locais=[], home_office={"aceita": False})))
conferir("avisa sobre asterisco nas buscas", "buscas" in com(lambda p: p["areas"][0].update(buscas=["enfermeir*"])))
chaves = lambda *k, **m: com(lambda p: p["areas"][0].update(palavras_chave=list(k), **m))
conferir("palavras-chave dispensam títulos e buscas", chaves("enfermeiro", titulos=[], buscas=[]) == "" and "vazio" in chaves(titulos=[], buscas=[]))
conferir("sem palavras-chave o perfil segue só com o currículo", chaves() == "" and com(lambda p: p["areas"][0].update(palavras_chave=None)) == "")
conferir("avisa sobre palavra-chave com asterisco, & ou nível", all("palavras_chave" in chaves(k) for k in ("enfermeir*", "enfermeiro P&D", "enfermeiro júnior")))
conferir("avisa sobre palavra-chave fora de uma lista", "lista" in com(lambda p: p["areas"][0].update(palavras_chave="enfermeiro")))
conferir("avisa quando o próprio perfil barra a palavra-chave", "nunca entraria" in chaves("técnico de enfermagem") and "nunca entraria" in com(lambda p: (p["areas"][0].update(palavras_chave=["enfermeiro chefe"]), p.update(evitar_titulos=["chefe"]))))
conferir("modalidade sem acento é aceita", com(lambda p: p["locais"][0].update(pontos={"presencial": 9, "hibrido": 9})) == "")

b = pf.buscas(pronto("enfermagem"))
conferir("busca nas cidades e nos estados do perfil", "term=enfermeiro&state=Pernambuco" in b["Gupy"] and "recife-pe/enfermeiro" in b["Sólides"] and ["enfermeiro", "Recife, PE"] in b["Indeed"])
conferir("quem não quer vaga de fora não busca nos sites de fora", "Himalayas" not in b)
conferir("a Sólides recebe home office e estado inteiro no formato dela", "remoto/enfermeiro" in b["Sólides"] and "pe/enfermeiro" not in b["Sólides"]
         and "al/enfermeiro" in pf.buscas(pronto("enfermagem", locais=[dict(uf="AL", pontos={"presencial": 9, "híbrido": 9})]))["Sólides"])
b = pf.buscas(pronto("enfermagem", home_office={"aceita": False}))
conferir("quem não quer home office não busca home office", not any("remot" in str(x) for alvos in b.values() for x in alvos))
b = pf.buscas(pronto("desenvolvimento"))
conferir("sem cidades, busca só home office", all("workplaceTypes[]=remote" in x for x in b["Gupy"]) and b["Himalayas"] == ["python developer", "backend engineer"])

fiscal = pronto("enfermagem", areas=[dict(nome="Fiscal", palavras_chave=["Analista Tributário", "analista fiscal"], titulos=["escrita fiscal"], buscas=["analista tributario", "impostos"]),
                                     dict(nome="Sistemas", palavras_chave=["desenvolvedor python"])])
b = pf.buscas(fiscal)
conferir("palavra-chave é buscada em cada site, sem repetir", [x for x in b["Gupy"] if "Pernambuco" in x] == [f"term={t}&state=Pernambuco" for t in ("Analista Tributário", "analista fiscal", "impostos", "desenvolvedor python")]
         and "recife-pe/analista-tributario" in b["Sólides"] and ["analista fiscal", "Recife, PE"] in b["Indeed"] and any('"analista fiscal"' in x for x in b["freehire"]))
achada = lambda t: ((pf.area_do_titulo(t, fiscal)[0] or {}).get("nome"), pf.area_do_titulo(t, fiscal)[1])
conferir("palavra-chave basta no título, na área dela", achada("ANALISTA FISCAL PLENO") == ("Fiscal", True) and achada("Desenvolvedor(a) Python Sênior") == ("Sistemas", True) and achada("Escrita Fiscal") == ("Fiscal", True) and achada("Analista de Marketing") == (None, False))

p = pronto("enfermagem")
area = lambda t: (pf.area_do_titulo(t, p)[0] or {}).get("nome")
conferir("fica a área mais específica", area("Enfermeiro Auditor") == "Auditoria em saúde" and area("Enfermeiro UTI") == "Enfermagem")
prof = pronto("enfermagem", areas=[dict(nome="Aulas", titulos=["professor* de matematica"], buscas=["professor de matemática"])])
conferir("marca de gênero no título não atrapalha", all(pf.area_do_titulo(t, prof)[1] for t in ("PROFESSOR(A) DE MATEMÁTICA", "Professor (a) de Matemática", "Professor/a de Matemática", "Professores(as) de Matemática")))
conferir("título a evitar fica de fora", area("Técnico de Enfermagem") is None and area("Recepcionista") is None)
fim()
