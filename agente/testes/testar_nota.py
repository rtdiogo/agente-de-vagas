"""Confere a nota com vagas falsas de três áreas diferentes. Uso: python agente/testes/testar_nota.py"""
import datetime as dt

from apoio import ANUNCIO, HOJE, conferir, de_fora, fim, pronto, vaga
import nota

ENF, MKT, DEV = pronto("enfermagem"), pronto("marketing"), pronto("desenvolvimento")
BOA = [dict(nome="Hospital Exemplo", apelidos=["hospital exemplo"], selo=7, porte=6, sem_crise=5, afinidade=5, observacao="Rede com selo.", ressalva=None, checada_em=HOJE.isoformat(), fontes=[])]
da = lambda v, p=ENF, empresas=(): nota.avaliar(v, p, list(empresas), HOJE)
fora = lambda v, p=ENF: nota.motivo_fora(v, HOJE, p)

boa = da(vaga(), empresas=BOA)
conferir("vaga que combina em empresa boa é prioridade alta", boa["prioridade"] == "Alta" and not boa["ressalvas"] and "UTI" in boa["combina"])
sem = da(vaga())
conferir("a mesma vaga em empresa não checada espera a checagem", sem["prioridade"] == "Média" and sem["potencial"] >= 75 and "não checada" in sem["atencao"])
conferir("a nota é a soma das partes", boa["nota"] == round(100 * sum(x for x in boa["partes"] if x is not None) / 93))

# ---------- Requisitos ----------
v = da(vaga(titulo="Enfermeiro Centro Cirúrgico", texto=ANUNCIO + " Requisitos: experiência em centro cirúrgico."), empresas=BOA)
conferir("requisito decisivo que falta vira ressalva e segura a nota", "Exige Centro cirúrgico" in v["ressalvas"] and v["nota"] <= 74)
v = da(vaga(texto=ANUNCIO + " Requisitos: ACLS."), empresas=BOA)
conferir("requisito comum que falta só avisa", not v["ressalvas"] and "Pede ACLS" in v["atencao"])
v = da(vaga(texto=ANUNCIO + " Diferencial: experiência em centro cirúrgico."), empresas=BOA)
conferir("requisito desejável não vira ressalva", not v["ressalvas"])
v = da(vaga(texto=ANUNCIO + " Plantão noturno."), empresas=BOA)
conferir("o que a pessoa evita desconta e avisa", v["nota"] < boa["nota"] and "plantão noturno" in v["atencao"])
v = da(vaga(texto=ANUNCIO + " Escala 12x36."), empresas=BOA)
conferir("o que a pessoa quer soma e aparece", v["nota"] >= boa["nota"] and "escala 12x36" in v["combina"])
v = da(vaga(texto=""), empresas=BOA)
conferir("anúncio sem texto pede conferência", any("não mostra os requisitos" in r for r in v["ressalvas"]))

empresa = lambda t: da(vaga(titulo=t, empresa="Confidencial"))["empresa"]
conferir("o que está entre parênteses só vale como empresa se parecer uma", empresa("Enfermeiro (Hospital Modelo)") == "Hospital Modelo" and empresa("Enfermeiro (PcD)") == empresa("Enfermeiro (Home Office)") == "Não informada")

# ---------- Nível ----------
nivel = lambda t, p, a=0: nota.ler_nivel(t, p["_"]["areas"][a], p)[0]
conferir("nível acima do limite cai para baixa", da(vaga(titulo="Gerente de Enfermagem"), empresas=BOA)["prioridade"] == "Baixa")
conferir("nível abaixo avisa, mas continua na lista", "abaixo" in da(vaga(titulo="Enfermeiro Júnior"), empresas=BOA)["atencao"])
conferir("vários níveis no título servem", nivel("Desenvolvedor Python Júnior, Pleno ou Sênior", DEV) == "certo")
conferir("liderança acima de sênior", nivel("Tech Lead Backend", DEV) == "acima" and nivel("Backend Engineer II", DEV) == "certo")
p = pronto("enfermagem", areas=[dict(nome="Serviço Social", titulos=["assistente social"], buscas=["assistente social"])])
conferir("palavra do próprio cargo não conta como nível", nivel("Assistente Social", p) == "não informado" and nivel("Assistente Social Sênior", p) == "certo")
v = da(vaga(titulo="Analista de Marketing", texto="Buscamos profissional sênior para redes sociais. Requisitos: Instagram e Canva.", cidade="Curitiba", uf="PR"), MKT)
conferir("sênior escrito só no texto também conta", v["nota"] <= 50 and "sênior" in v["atencao"])
v = da(vaga(titulo="Analista de Marketing", texto="Redes sociais e Canva. Requisitos: 3 a 5 anos de experiência com Instagram.", cidade="Curitiba", uf="PR"), MKT)
conferir("em faixa de anos vale o menor", "Pede 3 anos" in v["atencao"])

# ---------- Local, salário e contrato ----------
v = da(vaga(cidade="Manaus", uf="AM"), empresas=BOA)
conferir("fora das cidades vira ressalva", "Fora das suas cidades" in v["ressalvas"])
conferir("outra cidade do mesmo estado também", "Fora das suas cidades" in da(vaga(cidade="Petrolina"), empresas=BOA)["ressalvas"])
v = da(vaga(cidade="João Pessoa", uf="PB"), empresas=BOA)
conferir("cidade que exige mudança pede para confirmar o salário", "Exige mudança" in v["atencao"] and "R$ 6.000" in v["atencao"])
v = da(vaga(cidade="Curitiba", uf="PR", modalidade="presencial"), pronto("enfermagem", locais=[dict(cidades=["Curitiba"], uf="PR", pontos={"presencial": None, "híbrido": 8}, piso=0)]), BOA)
conferir("modalidade recusada vira ressalva", any("fora da sua preferência" in r for r in v["ressalvas"]))
conferir("salário abaixo do piso vira ressalva", any("abaixo do piso" in r for r in da(vaga(salario=2500), empresas=BOA)["ressalvas"]))
conferir("salário acima do piso soma", da(vaga(salario=6000), empresas=BOA)["partes"][4] == 7)
conferir("lê o salário do texto, sem confundir com vale", nota.ler_salario(vaga(texto="Salário: R$ 5.200,00 por mês. Vale alimentação de R$ 1.100,00 por mês.")) == 5200)
conferir("lê modalidade do texto", nota.ler_modalidade(vaga(modalidade=None, texto="Modelo de trabalho: 100% remoto.")) == "home office" and nota.ler_modalidade(vaga(modalidade=None, texto="Modelo remoto 3x por semana.")) == "híbrido")
marcada = lambda texto, **k: nota.ler_modalidade(vaga(modalidade="home office", texto=texto, **k))
conferir("vaga marcada como home office vale como híbrida quando o anúncio diz", marcada("Modelo de trabalho: Híbrido.") == "híbrido" and marcada("Modalidade: presencial") == "presencial")
conferir("sem o anúncio dizer, vale o que o site marcou", marcada("Encontros presenciais uma vez por ano.") == marcada("Modelo de trabalho: híbrido ou remoto.") == marcada("Modelo de trabalho: Híbrido.", cidade="") == "home office")
conferir("PJ sai para quem só quer CLT", fora(vaga(contratos=["Autônomo / PJ"])) == "Contrato que você não busca: PJ" and fora(vaga(tipo="vacancy_legal_entity")) is not None)
conferir("PJ fica para quem aceita", fora(vaga(titulo="Social Media", contratos=["PJ"]), MKT) is None)
conferir("estágio só para quem busca", fora(vaga(titulo="Estágio em Enfermagem")) is not None and fora(vaga(titulo="Estágio em Marketing", tipo="vacancy_type_internship"), MKT) is None)
conferir("exclusiva para PCD respeita o perfil", da(vaga(pcd=True), empresas=BOA)["ressalvas"] == ["Exclusiva para pessoas com deficiência"] and not da(vaga(pcd=True), pronto("enfermagem", pcd=True), BOA)["ressalvas"])

# ---------- O que não é vaga aplicável ----------
conferir("cargo de outra área sai", fora(vaga(titulo="Motorista")) == "Fora dos cargos que você busca")
conferir("cargo próximo só entra se o texto combinar", fora(vaga(titulo="Desenvolvedor", texto="Java e Spring Boot.", modalidade="home office"), DEV) is not None
         and fora(vaga(titulo="Desenvolvedor", texto="Python, Django, SQL e Docker.", modalidade="home office"), DEV) is None)
conferir("banco de talentos e vaga vencida saem", fora(vaga(titulo="Banco de Talentos: Enfermeiro")) == "Banco de talentos" and fora(vaga(prazo="2020-01-01")) == "Encerrada")
velha = (HOJE - dt.timedelta(days=90)).isoformat()
conferir("anúncio velho sai, a não ser que o prazo esteja aberto", "dias" in fora(vaga(publicada=velha)) and fora(vaga(publicada=velha, prazo=HOJE.isoformat())) is None)

# ---------- Vagas de fora ----------
TXT = "About the role\nBuild APIs with Python and Django for our platform.\nRequirements\nPython, SQL, Docker and AWS. Fluent English.\nBenefits\nHealth insurance and paid time off."
v = da(de_fora("Senior Python Developer", TXT, moeda="USD", faixa=[48000, 60000, "ano"]), DEV)
conferir("converte dólar por ano para reais por mês, pela ponta de baixo", v["salario"] == 20000 and v["moeda"] == "Dólar" and "US$ 48.000 a 60.000 por ano" in v["salario_texto"])
conferir("quem fala inglês não recebe ressalva de idioma", not v["ressalvas"] and "em inglês" in v["combina"])
v = da(de_fora("Social Media Manager", "About the role\nYou will manage our Instagram and TikTok for the brand and the team.\nRequirements\nFluent English and Canva."), MKT)
conferir("quem não fala inglês recebe a ressalva", "Exige inglês" in v["ressalvas"])
conferir("vaga que não aceita o Brasil sai", fora(de_fora("Python Developer", TXT, locais=["United States"]), DEV) == "Não aceita quem mora no Brasil"
         and fora(de_fora("Python Developer", TXT + " You must be based in the United States."), DEV) == "Não aceita quem mora no Brasil")
conferir("PJ em dólar respeita a escolha da pessoa", fora(de_fora("Python Developer (freelance)", TXT, moeda="USD", faixa=[30, 40, "hora"]), DEV) is None
         and fora(de_fora("Python Developer (freelance)", TXT, moeda="USD", faixa=[30, 40, "hora"]), pronto("desenvolvimento", contratos=["CLT"], pj_em_moeda_estrangeira=False)) is not None)
rev = nota.avaliar(vaga(), ENF, BOA, HOJE, dict(partes=[30, 20, 10, 6, None, 10], ressalvas=["Teste"], combina="Conferida.", atencao=""))
conferir("a revisão do Claude vale mais que a automática", rev["nota"] == 74 and rev["combina"] == "Conferida." and rev["revisada"])
fim()
