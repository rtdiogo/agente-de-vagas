"""Uma rodada completa: coleta, limpa, dá nota e atualiza VAGAS.xlsx.

Uso:  python agente/rodar.py              coleta tudo de novo
      python agente/rodar.py --sem-coleta  usa a última coleta (depois de checar empresas, por exemplo)
      python agente/rodar.py --avisar      no fim, envia os alertas pendentes para o Telegram. Com a planilha aberta no
                                           Excel, avisa mesmo assim e atualiza a planilha na rodada seguinte
      python agente/rodar.py --copia       salva a cópia do dia, se a pasta e o horário estiverem em perfil.json
"""
import datetime as dt
import json
import pathlib
import re
import sys

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
import avisar  # noqa: E402
import coleta  # noqa: E402
import copia  # noqa: E402
import coleta_mundo  # noqa: E402
import nota  # noqa: E402
import perfil as pf  # noqa: E402
import planilha  # noqa: E402

DADOS, SAIDA = AQUI / "dados", AQUI.parent / "VAGAS.xlsx"
ABERTA = "Feche o VAGAS.xlsx no Excel e rode de novo. Nada foi perdido."
# Da mesma vaga em vários sites, fica a versão mais próxima da empresa e com texto completo.
PREFERE = {"Gupy": 0, "Página da empresa": 1, "Amazon": 1, "Sólides": 2, "Indeed": 3, "Workable": 4, "Himalayas": 5, "Jobicy": 6, "GetOnBoard": 6, "We Work Remotely": 7,
           "HireLATAM": 1, "Solvo Global": 1, "freehire": 8, "Jobgether": 9}
# O freehire reúne outros sites. Dentro dele, estes ficam por último, porque também só repassam o anúncio.
REPASSA = {"linkedin", "catho", "infojobsbr", "empregos", "whatjobs-br", "whatjobs", "jobgether", "torre", "indeed", "vagas"}


def ler(caminho, padrao=None):
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else padrao


def salvar(caminho, obj):
    novo = caminho.with_suffix(".tmp")
    novo.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    novo.replace(caminho)


def chave(v):
    """Mesma vaga em sites diferentes: mesmo título limpo, mesma empresa e mesma cidade."""
    t = pf.sem_acento(re.sub(r"\([^)]*\)|\[[^\]]*\]|^\d+:", " ", v["titulo"]))
    t = re.sub(r"\b(sr|senior)\b", "senior", re.sub(r"\b(pl|pleno)\b", "pleno", re.sub(r"\b(jr|junior)\b", "junior", t)))
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    e = re.sub(r"\b(ltda|llc|inc|ltd|corp|s a|sa|eireli|me|com|grupo|brasil|do|da|de)\b|[^a-z0-9]+", "", re.sub(r"[^a-z0-9]+", " ", pf.sem_acento(re.split(r"\s[—–|]\s", v["empresa"])[0])))
    return t, e, "home" if v["modalidade"] == "home office" else pf.sem_acento(v["cidade"])


def etiquetas(v):
    """"[Fiscal] Analista" e "[Expert] Analista" são vagas diferentes, mesmo em sites diferentes."""
    return {pf.sem_acento(x) for x in re.findall(r"\[([^\]]*)\]", v["titulo"])}


COMUNS = {"analista", "analyst", "pessoa", "especialista", "specialist", "consultor", "consultant", "assistente", "auxiliar", "tecnico", "senior", "pleno", "junior", "lead", "manager", "gerente", "coordenador", "supervisor",
          "home", "office", "remoto", "remote", "hibrido", "para", "with", "vaga", "brasil"}


INGLES = {"data": "dados", "analyst": "analista", "specialist": "especialista", "consultant": "consultor", "assistant": "assistente", "coordinator": "coordenador", "manager": "gerente", "tax": "fiscal", "accounting": "contabil",
          "accountant": "contador", "financial": "financeiro", "ai": "ia", "automation": "automacao", "quality": "qualidade", "processes": "processos", "business": "negocios", "engineer": "engenheiro", "developer": "desenvolvedor",
          "nurse": "enfermeiro", "teacher": "professor", "sales": "vendas", "designer": "designer", "operations": "operacoes", "products": "produtos", "product": "produto", "systems": "sistemas", "planning": "planejamento", "mid": "pleno"}


def traduzido(titulo):
    """Palavras do título em português, sem ordem: "Data Analyst Mid-Level" e "Analista de Dados Pleno" ficam iguais."""
    return {INGLES.get(p, p) for p in titulo.split()} - {"de", "do", "da", "e", "and", "of", "level"}


def especifico(titulo):
    """Título com duas palavras fora do comum basta para reconhecer a vaga sem saber a empresa."""
    return len({p for p in titulo.split() if len(p) > 3} - COMUNS) >= 2


def juntar_repetidas(vagas):
    """Junta a mesma vaga vinda de sites diferentes; fica a do site da empresa.

    Dentro do mesmo site só junta quando o texto também é igual: uma empresa pode ter duas vagas
    com nome parecido, como "[Fiscal] Analista Pleno" e "[Expert] Analista Pleno".
    O Jobgether republica vagas de clientes no próprio nome; aí vale só o título, se for específico.
    """
    unicas, por_empresa, por_titulo, textos = [], {}, {}, {}

    def texto(v):
        return textos.setdefault(v["id"], pf.sem_acento(v["texto"]))

    for v in sorted(vagas, key=lambda v: (v["empresa"] == "Jobgether", PREFERE.get(v["fonte"], 5), v.get("origem") in REPASSA, bool(INGLES.keys() & set(chave(v)[0].split())), v["id"])):
        t, empresa, lugar = chave(v)

        def igual(u, tu):
            # Há site que corta títulos longos.
            cortado = u["fonte"] != v["fonte"] and min(len(tu), len(t)) >= 40 and (tu.startswith(t) or t.startswith(tu))
            if v["empresa"] == "Não informada":
                return False
            # A mesma empresa publica a vaga em português e em inglês, no mesmo dia. Fica a versão em português.
            if tu != t and v["publicada"] and u["publicada"] == v["publicada"] and traduzido(tu) == traduzido(t) and bool(u.get("mundo")) != bool(v.get("mundo")):
                return True
            if tu != t and not cortado:
                return False
            if etiquetas(u) and etiquetas(v) and etiquetas(u) != etiquetas(v):
                return False
            return (u["fonte"], u.get("origem")) != (v["fonte"], v.get("origem")) or texto(u) == texto(v)
        dona = next((u for u, tu in por_empresa.get((empresa, lugar), []) if igual(u, tu)), None)
        if not dona and empresa == "jobgether" and especifico(t):
            dona = por_titulo.get((t, lugar))
        if dona:
            dona["repetidas"].append(v)
        else:
            nova = dict(v, repetidas=[])
            unicas.append(nova)
            por_empresa.setdefault((empresa, lugar), []).append((nova, t))
            por_titulo.setdefault((t, lugar), nova)
    return unicas


def reaproveitar(vagas, relatorio, anterior):
    """Se parte das buscas de um site falhou, mantém as vagas que ele trouxe na rodada anterior."""
    tem = {v["id"] for v in vagas}
    for fonte, r in relatorio.items():
        velhas = [v for v in (anterior or {}).get("vagas", []) if r["falhas"] and v["fonte"] == fonte and v["id"] not in tem]
        r["reaproveitadas"] = len(velhas)
        vagas += velhas


def principal():
    hoje, avisando, aberta = dt.date.today(), "--avisar" in sys.argv, False
    perfil, empresas = pf.ler(), ler(AQUI / "empresas.json", {"empresas": []})["empresas"]
    revisoes, visto = ler(AQUI / "revisoes.json", {}), ler(DADOS / "historico.json", {})
    DADOS.mkdir(exist_ok=True)

    # Lê as anotações antes de tudo: se a planilha estiver ilegível, para aqui sem tocar nela.
    anotacoes = {k: tuple(x) for k, x in ler(DADOS / "anotacoes.json", {}).items()}
    try:
        anotacoes.update(planilha.ler_anotacoes(SAIDA))
    except PermissionError:
        if not avisando:
            sys.exit(ABERTA)
        aberta = True

    if "--sem-coleta" in sys.argv:
        bruto = ler(DADOS / "coleta.json")
        if not bruto:
            sys.exit("Ainda não há coleta salva. Rode sem --sem-coleta.")
        vagas = [v for v in bruto["vagas"] if v["fonte"] != "Indeed"]
        relatorio, consulta = bruto["relatorio"], dt.date.fromisoformat(bruto["data"])
        do_indeed = coleta.ler_indeed(DADOS / "indeed.json")
        vagas += do_indeed
        relatorio["Indeed"] = dict(buscas=0, falhas=[], vagas=len(do_indeed))
    else:
        (vagas, relatorio), consulta = coleta.coletar(perfil, DADOS, hoje), hoje
        if not any(v["fonte"] != "Indeed" for v in vagas):
            sys.exit("Nenhum site respondeu. A planilha anterior foi mantida.\n" + json.dumps(relatorio, ensure_ascii=False, indent=1))
        reaproveitar(vagas, relatorio, ler(DADOS / "coleta.json"))
        salvar(DADOS / "coleta.json", dict(data=hoje.isoformat(), vagas=vagas, relatorio=relatorio))

    perfil["cambio"] = coleta_mundo.ler_cambio(DADOS)
    aplicaveis, fora = [], []
    for v in vagas:
        motivo = nota.motivo_fora(v, hoje, perfil)
        if motivo:
            fora.append(dict(motivo=motivo, titulo=v["titulo"], empresa=v["empresa"], cidade=v["cidade"], publicada=v["publicada"], fonte=v["fonte"], url=v["url"], id=v["id"]))
        else:
            aplicaveis.append(nota.avaliar(v, perfil, empresas, hoje, revisoes.get(v["id"])))
    unicas = juntar_repetidas(aplicaveis)
    # A revisão feita na versão de um site vale para a mesma vaga achada em outro.
    originais = {v["id"]: v for v in vagas}
    for v in unicas:
        rev = next((revisoes[i] for i in [v["id"]] + [r["id"] for r in v["repetidas"]] if i in revisoes), None)
        # O site da empresa às vezes omite o salário que outro site informa.
        paga = next((r for r in v["repetidas"] if r.get("faixa")), None) if v.get("mundo") and not v.get("salario_texto") else None
        if paga or (rev and not v["revisada"]):
            base = originais[v["id"]] if not paga else dict(originais[v["id"]], faixa=paga["faixa"], moeda=originais[paga["id"]]["moeda"])
            v.update(nota.avaliar(base, perfil, empresas, hoje, rev))
        if v["prazo"] and 0 <= (dt.date.fromisoformat(v["prazo"]) - hoje).days <= 5:
            v["atencao"] = f"Inscrições até {dt.date.fromisoformat(v['prazo']):%d/%m}. {v['atencao']}"

    for v in unicas:
        ids = [v["id"]] + [r["id"] for r in v["repetidas"]]
        v["nova"] = not any(i in visto for i in ids)
        for i in ids:
            visto.setdefault(i, dict(vista_em=hoje.isoformat(), titulo=v["titulo"], empresa=v["empresa"]))
        v["vista_em"] = min(visto[i]["vista_em"] for i in ids)
        # Prefere a anotação que o usuário mexeu, mesmo que esteja numa versão repetida da vaga.
        notas = [anotacoes[i] for i in ids if i in anotacoes]
        v["andamento"], v["anotacoes"] = next((n for n in notas if n != ("A aplicar", "")), ("A aplicar", ""))

    # Vaga que o usuário já movimentou não some da planilha quando o anúncio sai do ar.
    presentes = {i for v in unicas for i in [v["id"]] + [r["id"] for r in v["repetidas"]]}
    guardadas = ler(DADOS / "vagas.json", [])
    for g in guardadas:
        a = anotacoes.get(g["id"], ("A aplicar", ""))
        if g["id"] not in presentes and a != ("A aplicar", ""):
            aviso = "O anúncio não apareceu na última busca."
            unicas.append(dict(g, andamento=a[0], anotacoes=a[1], nova=False, atencao=g["atencao"] if aviso in g["atencao"] else f"{aviso} {g['atencao']}"))

    encerradas = ("Encerrada", "Não quero")
    unicas.sort(key=lambda v: (v["andamento"] in encerradas, -v["nota"], -v["potencial"], v["titulo"]))
    fora.sort(key=lambda f: (f["motivo"], pf.sem_acento(f["titulo"])))
    try:
        planilha.gravar(SAIDA, unicas, fora, empresas, relatorio, hoje, perfil)
    except PermissionError:
        if not avisando:
            sys.exit(ABERTA)
        aberta = True
    salvar(DADOS / "vagas.json", [{k: x for k, x in v.items() if k != "repetidas"} for v in unicas])
    salvar(DADOS / "anotacoes.json", {**anotacoes, **{v["id"]: (v["andamento"], v["anotacoes"]) for v in unicas}})
    salvar(DADOS / "historico.json", visto)

    # Quem checar primeiro: empresa sem checagem cuja vaga poderia virar prioridade alta.
    checar = {}
    for v in unicas:
        if not v["empresa_checada"] and v["potencial"] >= perfil["nota"]["alta"] - 5 and v["empresa"] != "Não informada":
            checar.setdefault(v["empresa"], (v["potencial"], v["titulo"], v["id"]))
    # Alerta fica pendente até ser enviado de fato; quem envia registra o código em enviados.json.
    enviados = set(ler(DADOS / "enviados.json", []))
    alertas = [v for v in unicas if v["prioridade"] == "Alta" and v["andamento"] == "A aplicar" and v["id"] not in enviados
               and not any(r["id"] in enviados for r in v.get("repetidas", []))]
    salvar(DADOS / "alertas.json", [{k: v[k] for k in ("id", "titulo", "empresa", "cidade", "uf", "modalidade", "nota", "salario", "salario_texto", "moeda", "combina", "atencao", "url", "prazo")} for v in alertas])

    cont = {p: sum(v["prioridade"] == p for v in unicas) for p in ("Alta", "Média", "Baixa")}
    print(f"Lidas {len(vagas)} | aplicáveis {len(aplicaveis)} | sem repetição {len(unicas)} {cont} | fora da lista {len(fora)} | novas {sum(v['nova'] for v in unicas)} | alertas pendentes {len(alertas)}")
    for f, r in relatorio.items():
        print(f"  {f}: {r['vagas']} vagas" + (f", {len(r['falhas'])} buscas falharam: {r['falhas'][:3]}, {r.get('reaproveitadas', 0)} vagas mantidas da rodada anterior" if r["falhas"] else ""))
    if aberta:
        print("  A planilha está aberta no Excel e não foi atualizada agora. A próxima rodada atualiza.")
    print("\nTopo da lista:")
    for v in unicas[:15]:
        print(f"  {v['nota']} {v['prioridade']:<5} {v['titulo'][:58]} | {v['empresa'][:26]} | {v['cidade'] or v['modalidade']} | {'; '.join(v['ressalvas'])}")
    print("\nEmpresas a checar:", ", ".join(f"{e} ({p})" for e, (p, _, _) in sorted(checar.items(), key=lambda x: -x[1][0])) or "nenhuma")

    links = pf.para_abrir(perfil)
    if links:
        print("\nPara abrir no navegador, porque o agente não lê estes sites:")
        for site, termo, url in links:
            print(f"  {site}, {termo}: {url}")

    if "--copia" in sys.argv and perfil["copia"]:
        print("\n" + copia.salvar(perfil["copia"], DADOS, consulta, lambda destino: planilha.gravar(destino, unicas, fora, empresas, relatorio, hoje, perfil, copia=True), dt.datetime.now()))

    if avisando:
        try:
            print(f"\nAlertas enviados ao Telegram: {avisar.enviar()}")
        except avisar.ErroTelegram as erro:
            sys.exit(f"\nA busca terminou, mas o Telegram falhou. {erro}")


if __name__ == "__main__":
    principal()
