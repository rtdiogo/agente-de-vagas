"""Grava VAGAS.xlsx sem perder o que o usuário escreveu em "Andamento" e "Suas anotações"."""
import datetime as dt
import os
import re

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from perfil import para_abrir

COLUNAS = [("Vaga", 42), ("Empresa", 24), ("Local", 24), ("Área", 18), ("Moeda", 13), ("Nota", 7), ("Prioridade", 11), ("Andamento", 13), ("Suas anotações", 30),
           ("Por que combina", 46), ("Ponto de atenção", 48), ("Ressalva", 32), ("Salário", 11), ("Faixa anunciada", 30), ("Publicada", 11), ("Prazo", 11),
           ("Empresa checada", 10), ("Aderência (35)", 10), ("Empresa (25)", 9), ("Carreira (15)", 9), ("Benefícios (8)", 10), ("Salário (7)", 8), ("Local (10)", 8),
           ("Fonte", 18), ("Vista em", 11), ("Código", 14)]
ANDAMENTOS = ["A aplicar", "Aplicada", "Entrevista", "Proposta", "Encerrada", "Não quero"]
POS = {n: i for i, (n, _) in enumerate(COLUNAS, 1)}

CAB = PatternFill("solid", fgColor="1F3A4D")
EDITA = PatternFill("solid", fgColor="FFF6CC")
CORES = {"Alta": "CFE8D5", "Média": "DCE9F5", "Baixa": "ECECEC"}
LINHA = Border(bottom=Side(style="thin", color="D5DBDF"))


def fonte(**k):
    return Font(name="Arial", size=k.pop("size", 10), **k)


def ler_anotacoes(arquivo):
    """Devolve {código: (andamento, anotações)} do que está salvo na planilha atual."""
    if not arquivo.exists():
        return {}
    ws = load_workbook(arquivo, read_only=False)["Vagas"]
    cab = {c.value: c.column for c in ws[4]}
    saida = {}
    for r in range(5, ws.max_row + 1):
        cod = ws.cell(r, cab["Código"]).value
        if cod:
            saida[cod] = (ws.cell(r, cab["Andamento"]).value or "A aplicar", ws.cell(r, cab["Suas anotações"]).value or "")
    return saida


def data(s):
    return dt.date.fromisoformat(s) if s else None


def cabecalho(ws, linha, colunas):
    for c, (nome, larg) in enumerate(colunas, 1):
        x = ws.cell(linha, c, nome)
        x.font, x.fill = fonte(bold=True, color="FFFFFF"), CAB
        x.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if larg > 13 else "center")
        ws.column_dimensions[get_column_letter(c)].width = larg
    ws.row_dimensions[linha].height = 30


def titulo(ws, texto, sub):
    ws["A1"], ws["A2"] = texto, sub
    ws["A1"].font, ws["A2"].font = fonte(size=14, bold=True), fonte(color="555555")
    ws.sheet_view.showGridLines = False


def linhas(ws, inicio, dados, centro=()):
    for r, vals in enumerate(dados, inicio):
        for c, v in enumerate(vals, 1):
            x = ws.cell(r, c, v)
            x.font, x.border = fonte(), LINHA
            x.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center" if c in centro else "left")
            if isinstance(v, dt.date):
                x.number_format = "dd/mm/yyyy"


def escrever_local(v):
    if v["modalidade"] == "home office":
        return "Home office"
    local = " ".join(x for x in [v["cidade"] or "", f"({v['uf']})" if v["uf"] and v["cidade"] else v["uf"]] if x)
    return f"{local or 'Cidade não informada'}, {v['modalidade'] or 'modalidade não informada'}"


def escrever_fonte(v):
    """No freehire, mostra também de onde o anúncio veio."""
    return f"{v['fonte']} ({v['origem']})" if v.get("origem") else v["fonte"]


def recorte(wb, nome, cabeca, explica, vagas):
    usados = {s.lower() for s in wb.sheetnames} | {"empresas", "fora da lista", "fontes"}
    nome = re.sub(r"[\[\]:*?/\\]", " ", nome).strip(" '")[:31] or "Área"
    ws = wb.create_sheet(nome if nome.lower() not in usados else nome[:24] + " (área)")
    titulo(ws, cabeca, explica)
    cabecalho(ws, 4, [("Vaga", 52), ("Empresa", 28), ("Local", 24), ("Nota", 7), ("Prioridade", 11), ("Moeda", 13), ("Faixa anunciada", 34), ("R$ por mês", 13), ("Por que combina", 50), ("Ponto de atenção", 50), ("Ressalva", 36), ("Publicada", 12), ("Fonte", 18)])
    linhas(ws, 5, [[v["titulo"], v["empresa"], escrever_local(v), v["nota"], v["prioridade"], v["moeda"], v.get("salario_texto") or "", v["salario"], v["combina"], v["atencao"], "; ".join(v["ressalvas"]), data(v["publicada"]), escrever_fonte(v)] for v in vagas], centro={4, 5, 6, 8, 12, 13})
    for r, v in enumerate(vagas, 5):
        ws.cell(r, 1).hyperlink, ws.cell(r, 1).font = v["url"], fonte(color="1A5FA8", underline="single")
        ws.cell(r, 8).number_format = '"R$" #,##0'
        ws.row_dimensions[r].height = max(28, min(150, 13.5 * (int(max(len(v["combina"]), len(v["atencao"])) / 44) + 1) + 3))
    fim = max(5, 4 + len(vagas))
    for p, cor in CORES.items():
        ws.conditional_formatting.add(f"D5:E{fim}", CellIsRule(operator="equal", formula=[f'"{p}"'], fill=PatternFill("solid", bgColor=cor)))
    ws.freeze_panes, ws.auto_filter.ref = "B5", f"A4:M{fim}"


def gravar(arquivo, vagas, fora, empresas, relatorio, hoje, perfil, copia=False):
    wb = Workbook()
    ws = wb.active
    ws.title = "Vagas"
    n = {p: sum(v["prioridade"] == p for v in vagas) for p in CORES}
    titulo(ws, f"Vagas por prioridade em {hoje:%d/%m/%Y}",
           f"{len(vagas)} vagas: {n['Alta']} altas, {n['Média']} médias e {n['Baixa']} baixas. " + ("Esta é a cópia do dia. O agente não lê o que for anotado aqui; para anotar, use a planilha principal." if copia else "Escreva só nas colunas amarelas; o agente não apaga o que você anotar."))
    cabecalho(ws, 4, COLUNAS)
    dados = []
    for v in vagas:
        p = v["partes"]
        dados.append([v["titulo"], v["empresa"], escrever_local(v), v["area"], v["moeda"], v["nota"], v["prioridade"], v["andamento"], v["anotacoes"], v["combina"], v["atencao"],
                      "; ".join(v["ressalvas"]), v["salario"], v.get("salario_texto") or "", data(v["publicada"]), data(v["prazo"]), "Sim" if v["empresa_checada"] else "Não",
                      *p, escrever_fonte(v), data(v["vista_em"]), v["id"]])
    linhas(ws, 5, dados, centro={POS[k] for k in ("Área", "Moeda", "Nota", "Prioridade", "Andamento", "Salário", "Publicada", "Prazo", "Empresa checada", "Fonte", "Vista em")} | set(range(POS["Aderência (35)"], POS["Local (10)"] + 1)))
    fim = max(5, 4 + len(dados))
    for r, v in enumerate(vagas, 5):
        ws.cell(r, 1).hyperlink, ws.cell(r, 1).font = v["url"], fonte(color="1A5FA8", underline="single")
        ws.cell(r, POS["Nota"]).font = fonte(bold=True)
        ws.cell(r, POS["Salário"]).number_format = '"R$" #,##0'
        for c in ("Andamento", "Suas anotações"):
            ws.cell(r, POS[c]).fill = EDITA
        maior = max(len(str(ws.cell(r, POS[c]).value or "")) / (COLUNAS[POS[c] - 1][1] * 0.88) for c in ("Vaga", "Faixa anunciada", "Por que combina", "Ponto de atenção", "Ressalva", "Suas anotações"))
        ws.row_dimensions[r].height = max(28, min(150, 13.5 * (int(maior) + 1) + 3))
    dv = DataValidation(type="list", formula1='"' + ",".join(ANDAMENTOS) + '"', allow_blank=True, showErrorMessage=True, error="Escolha uma opção da lista")
    ws.add_data_validation(dv)
    dv.add(f"{get_column_letter(POS['Andamento'])}5:{get_column_letter(POS['Andamento'])}{fim}")
    for p, cor in CORES.items():
        ws.conditional_formatting.add(f"{get_column_letter(POS['Nota'])}5:{get_column_letter(POS['Prioridade'])}{fim}", CellIsRule(operator="equal", formula=[f'"{p}"'], fill=PatternFill("solid", bgColor=cor)))
    ws.freeze_panes, ws.auto_filter.ref = "B5", f"A4:{get_column_letter(len(COLUNAS))}{fim}"
    ws.column_dimensions[get_column_letter(POS["Código"])].hidden = True

    # Repetem só para leitura uma parte das vagas; as anotações continuam na primeira aba.
    areas = [a["nome"] for a in perfil["areas"]]
    for area in areas if len(areas) > 1 else []:
        recorte(wb, area, f"Vagas de {area}", "Da maior nota para a menor. Para anotar, use a aba Vagas.", sorted((v for v in vagas if v.get("area") == area), key=lambda v: -v["nota"]))
    if perfil["vagas_de_fora"]:
        de_fora = sorted((v for v in vagas if v.get("mundo") and v["moeda"] != "Real"), key=lambda v: (v["moeda"] == "A confirmar", -v["nota"]))
        recorte(wb, "Vagas de fora", "Vagas de fora que aceitam quem mora no Brasil", "Primeiro as que confirmam moeda estrangeira. O valor em reais usa a cotação do dia e a ponta de baixo da faixa. Para anotar, use a aba Vagas.", de_fora)

    we = wb.create_sheet("Empresas")
    titulo(we, "Empresas checadas", "A checagem vale 90 dias. Quem ainda não foi checada recebe pontos provisórios baixos.")
    cabecalho(we, 4, [("Empresa", 32), ("Total (25)", 9), ("Selo (8)", 8), ("Porte (7)", 8), ("Sem crise (5)", 8), ("Afinidade (5)", 11), ("O que encontrei", 70), ("Ressalva", 34), ("Checada em", 12), ("Fontes", 60)])
    linhas(we, 5, [[e["nome"], e["selo"] + e["porte"] + e["sem_crise"] + e["afinidade"], e["selo"], e["porte"], e["sem_crise"], e["afinidade"], e["observacao"],
                    e["ressalva"] or "", data(e["checada_em"]) or "a checar", "\n".join(e["fontes"])] for e in sorted(empresas, key=lambda e: e["nome"].lower())], centro={2, 3, 4, 5, 6, 9})
    we.freeze_panes = "B5"

    wf = wb.create_sheet("Fora da lista")
    titulo(wf, "O que não entrou e por quê", "Só fica aqui o que não é vaga aplicável. Se discordar de algum caso, me avise que eu ajusto a regra.")
    cabecalho(wf, 4, [("Motivo", 38), ("Vaga", 60), ("Empresa", 34), ("Cidade", 24), ("Publicada", 12), ("Fonte", 18)])
    linhas(wf, 5, [[f["motivo"], f["titulo"], f["empresa"], f["cidade"], data(f["publicada"]), f["fonte"]] for f in fora], centro={5, 6})
    for r, f in enumerate(fora, 5):
        wf.cell(r, 2).hyperlink, wf.cell(r, 2).font = f["url"], fonte(color="1A5FA8", underline="single")
    wf.freeze_panes, wf.auto_filter.ref = "A5", f"A4:F{max(5, 4 + len(fora))}"

    wr = wb.create_sheet("Fontes")
    titulo(wr, "O que cada site trouxe", f"Rodada de {hoje:%d/%m/%Y}.")
    cabecalho(wr, 4, [("Fonte", 20), ("Vagas lidas", 11), ("Aplicáveis", 11), ("Altas", 9), ("Falhas", 9), ("Detalhe das falhas", 80)])
    linhas(wr, 5, [[f, r["vagas"], sum(v["fonte"] == f for v in vagas), sum(v["fonte"] == f and v["prioridade"] == "Alta" for v in vagas), len(r["falhas"]), "\n".join(r["falhas"])] for f, r in relatorio.items()], centro={2, 3, 4, 5})
    links = para_abrir(perfil)
    if links:
        inicio = 7 + len(relatorio)
        wr.cell(inicio, 1, "Para você abrir: sites que o agente não lê").font = fonte(bold=True)
        for r, (site, termo, url) in enumerate(links, inicio + 1):
            wr.cell(r, 1, f"{site}: {termo}").hyperlink, wr.cell(r, 1).font = url, fonte(color="1A5FA8", underline="single")

    # Grava ao lado e troca no fim: se algo falhar no meio, a planilha anterior continua inteira.
    novo = arquivo.with_name("~novo_" + arquivo.name)
    wb.save(novo)
    try:
        os.replace(novo, arquivo)
    except PermissionError:
        novo.unlink()
        raise
