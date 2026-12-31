"""Traz as vagas do Indeed para o agente. O Indeed só abre pelo conector do Claude: o Claude busca, este programa lê as
respostas direto do registro da sessão e guarda em dados/indeed.json. Assim nenhum texto é copiado à mão.

Uso:  python agente/indeed.py buscas     lista as buscas que o Claude deve fazer no conector
      python agente/indeed.py importar   guarda o que já foi buscado e diz de quais vagas falta abrir os detalhes
"""
import datetime as dt
import json
import os
import pathlib
import re
import sys

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import nota  # noqa: E402
import perfil as pf  # noqa: E402
from perfil import sem_acento  # noqa: E402

DADOS = AQUI / "dados"
SESSOES = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude") / "projects"
MESES = {m: i for i, m in enumerate("January February March April May June July August September October November December".split(), 1)}
MAX_DETALHES = 15


def registro():
    """Arquivo com a conversa desta sessão, onde ficam as respostas do conector."""
    achado = list(SESSOES.glob(f"*/{os.environ.get('CLAUDE_CODE_SESSION_ID') or '-'}.jsonl"))
    if not achado:
        sys.exit("Não achei o registro desta sessão do Claude. Rode este passo de dentro do Claude, depois das buscas.")
    return achado[0]


def respostas(arquivo):
    """Devolve [(ferramenta, texto)] das chamadas ao Indeed, na ordem."""
    chamadas, saida = {}, []
    with open(arquivo, encoding="utf-8") as f:
        for linha in f:
            if "search_jobs" not in linha and "get_job_details" not in linha and "tool_result" not in linha:
                continue
            try:
                conteudo = (json.loads(linha).get("message") or {}).get("content")
            except ValueError:
                continue  # última linha ainda sendo gravada
            for b in conteudo if isinstance(conteudo, list) else []:
                if b.get("type") == "tool_use" and b["name"].endswith(("__search_jobs", "__get_job_details")):
                    chamadas[b["id"]] = b["name"].split("__")[-1]
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in chamadas:
                    x = b.get("content")
                    x = x if isinstance(x, str) else "\n".join(y.get("text", "") for y in x or [] if isinstance(y, dict))
                    try:
                        x = json.loads(x)["result"]
                    except (ValueError, KeyError, TypeError):
                        pass
                    if "to.indeed.com" in str(x):  # outros conectores têm ferramentas com o mesmo nome
                        saida.append((chamadas[b["tool_use_id"]], x))
    return saida


def campo(nome, texto):
    m = re.search(rf"\*\*{nome}:\*\*[ \t]*(.*)", texto)
    valor = m.group(1).strip() if m else ""
    return "" if valor in ("None", "N/A") else valor


def ler_data(texto):
    m = re.match(r"(\w+) (\d+), (\d+)", texto)
    return dt.date(int(m[3]), MESES[m[1]], int(m[2])).isoformat() if m and m[1] in MESES else None


def chave(v):
    return sem_acento(f"{v['titulo']}|{v['empresa']}|{v['local']}")


def interessa(v, hoje, perfil):
    """Vale abrir os detalhes? Só pelo título e pela data, sem julgar a vaga: quem julga é a nota."""
    if re.search(r"\bPJ\b|aut[ôo]nomo", v["tipo"], re.I) and "PJ" not in perfil["contratos"]:
        return False
    velha = v["publicada"] and (hoje - dt.date.fromisoformat(v["publicada"])).days > perfil["idade_maxima_dias"]
    return not velha and not nota.TALENTOS.search(v["titulo"]) and bool(pf.area_do_titulo(v["titulo"], perfil)[0])


def importar(arquivo, hoje, perfil):
    """Junta o que há no registro da sessão com o que já estava guardado. Devolve um resumo."""
    destino = DADOS / "indeed.json"
    guardadas = {chave(v): v for v in (json.loads(destino.read_text(encoding="utf-8")) if destino.exists() else [])}
    antes, vistas, textos, buscas = len(guardadas), {}, {}, 0
    for ferramenta, x in respostas(arquivo):
        if ferramenta == "search_jobs":
            buscas += 1
            for b in re.split(r"(?=\*\*Job Title:\*\*)", x):
                if campo("Job Title", b) and campo("View Job URL", b):
                    v = dict(titulo=campo("Job Title", b), empresa=campo("Company", b), local=campo("Location", b), publicada=ler_data(campo("Posted on", b)),
                             url=campo("View Job URL", b), tipo=campo("Job Type", b))
                    vistas[chave(v)] = (campo("Job Id", b), v)
        else:
            partes = re.split(r"\*\*Compensation:\*\*[^\n]*\n", x, maxsplit=1)
            if len(partes) == 2:
                # O número da vaga pode se repetir entre buscas antigas; título e data confirmam que é a mesma.
                titulo = re.search(r"### (.*?)\n", x)
                textos[(titulo.group(1).strip() if titulo else "", ler_data(campo("Posted on", x)), campo("Location", x))] = partes[1].strip()
    if not buscas:
        return None
    faltam = []
    for k, (numero, v) in vistas.items():
        texto = textos.get((v["titulo"], v["publicada"], v["local"]))
        if k in guardadas:
            guardadas[k].update(publicada=v["publicada"] or guardadas[k]["publicada"], vista_em=hoje.isoformat(), **({"texto": texto} if texto else {}))
        elif texto:
            guardadas[k] = dict(v, texto=texto, vista_em=hoje.isoformat())
        elif interessa(v, hoje, perfil):
            area, certeza = pf.area_do_titulo(v["titulo"], perfil)
            perto = any(sem_acento(c) in sem_acento(v["local"]) for l in perfil["locais"] for c in l["cidades"])
            faltam.append((not certeza, -area.get("pontos", 10), not perto, numero, v))
    limite = (hoje - dt.timedelta(days=perfil["idade_maxima_dias"] + 30)).isoformat()
    lista = [v for v in guardadas.values() if (v["publicada"] or "9999") >= limite]
    DADOS.mkdir(exist_ok=True)
    novo = DADOS / "indeed.tmp"
    novo.write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")
    novo.replace(destino)
    faltam.sort(key=lambda f: f[:3])
    return dict(buscas=buscas, vistas=len(vistas), novas=len(guardadas) - antes, guardadas=len(lista), faltam=[(n, v) for *_, n, v in faltam[:MAX_DETALHES]], sobra=max(0, len(faltam) - MAX_DETALHES))


def principal():
    perfil = pf.ler()
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    if acao == "buscas":
        print("Chame search_jobs do conector Indeed com country_code BR para cada linha (search | location):")
        for termo, local in pf.buscas(perfil).get("Indeed", []):
            print(f"  {termo} | {local}")
    elif acao == "importar":
        r = importar(registro(), dt.date.today(), perfil)
        if not r:
            sys.exit("Nenhuma busca do Indeed nesta sessão. Faça as buscas no conector antes.")
        print(f"Buscas lidas: {r['buscas']} | vagas vistas: {r['vistas']} | novas guardadas: {r['novas']} | total guardado: {r['guardadas']}")
        if r["faltam"]:
            print("Falta abrir com get_job_details e importar de novo:")
            for n, v in r["faltam"]:
                print(f"  {n} | {v['titulo'][:80]} | {v['empresa'] or 'sem empresa'} | {v['local']}")
            if r["sobra"]:
                print(f"  Mais {r['sobra']} ficam para a próxima rodada.")
        else:
            print("Nenhum detalhe faltando.")
    else:
        print(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    principal()
