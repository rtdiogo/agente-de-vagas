"""O que os testes têm em comum: perfis inventados, vagas falsas e a contagem dos resultados."""
import datetime as dt
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")
import perfil as pf  # noqa: E402

HOJE = dt.date.today()
ANUNCIO = ("Responsabilidades: assistência de enfermagem em UTI, evolução de enfermagem no prontuário e protocolos de segurança do paciente. "
           "Requisitos: COREN ativo e pós-graduação em terapia intensiva. Plano de carreira. Benefícios: plano de saúde, vale alimentação, PLR. Regime CLT.")
CASOS = []


def exemplo(nome):
    """O arquivo de exemplo, sem preparo."""
    return json.loads((RAIZ / "exemplos" / f"{nome}.json").read_text(encoding="utf-8"))


def pronto(nome, **mudancas):
    p = pf.preparar({**exemplo(nome), **mudancas})
    p["cambio"] = {"USD": 5.0, "EUR": 6.0, "BRL": 1.0}
    return p


def vaga(id_="gupy:1", titulo="Enfermeiro", empresa="Hospital Exemplo", fonte="Gupy", texto=ANUNCIO, **k):
    return dict(dict(id=id_, fonte=fonte, titulo=titulo, empresa=empresa, cidade="Recife", uf="PE", modalidade="presencial", contratos=[], salario=None, beneficios=[],
                     publicada=HOJE.isoformat(), prazo=None, url="https://exemplo.test/" + id_, texto=texto, pcd=False, tipo=None), **k)


def de_fora(titulo, texto, **k):
    return vaga("himalayas:1", titulo, fonte="Himalayas", texto=texto, **dict(dict(cidade="", uf="", modalidade="home office", mundo=True, moeda=None, faixa=None, locais=["Brazil"], contrato=""), **k))


def conferir(nome, ok):
    CASOS.append(bool(ok))
    print(("ok    " if ok else "FALHA ") + nome)


def fim():
    print(f"\n{sum(CASOS)} de {len(CASOS)} passaram")
    sys.exit(0 if CASOS and all(CASOS) else 1)
