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
conferir("modalidade sem acento é aceita", com(lambda p: p["locais"][0].update(pontos={"presencial": 9, "hibrido": 9})) == "")

b = pf.buscas(pronto("enfermagem"))
conferir("busca nas cidades e nos estados do perfil", "term=enfermeiro&state=Pernambuco" in b["Gupy"] and "recife-pe/enfermeiro" in b["Sólides"] and ["enfermeiro", "Recife, PE"] in b["Indeed"])
conferir("quem não quer vaga de fora não busca nos sites de fora", "Himalayas" not in b)
b = pf.buscas(pronto("enfermagem", home_office={"aceita": False}))
conferir("quem não quer home office não busca home office", not any("remote" in str(x) for alvos in b.values() for x in alvos))
b = pf.buscas(pronto("desenvolvimento"))
conferir("sem cidades, busca só home office", all("workplaceTypes[]=remote" in x for x in b["Gupy"]) and b["Himalayas"] == ["python developer", "backend engineer"])

p = pronto("enfermagem")
area = lambda t: (pf.area_do_titulo(t, p)[0] or {}).get("nome")
conferir("fica a área mais específica", area("Enfermeiro Auditor") == "Auditoria em saúde" and area("Enfermeiro UTI") == "Enfermagem")
prof = pronto("enfermagem", areas=[dict(nome="Aulas", titulos=["professor* de matematica"], buscas=["professor de matemática"])])
conferir("marca de gênero no título não atrapalha", all(pf.area_do_titulo(t, prof)[1] for t in ("PROFESSOR(A) DE MATEMÁTICA", "Professor (a) de Matemática", "Professor/a de Matemática", "Professores(as) de Matemática")))
conferir("título a evitar fica de fora", area("Técnico de Enfermagem") is None and area("Recepcionista") is None)
fim()
