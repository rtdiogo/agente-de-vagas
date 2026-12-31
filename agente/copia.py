"""Cópia datada da planilha, salva na pasta que o usuário escolheu, no fim da última busca do dia.

Cópias com mais de `guardar_dias` vão para a Lixeira, só no Windows; nos outros sistemas elas ficam. Só entra na limpeza o arquivo que este programa criou
(lista em dados/copias.json) e que ainda tem o nome original; qualquer outro arquivo da pasta fica como está.
"""
import ctypes
import datetime as dt
import json
import pathlib
import re

NOME = re.compile(r"VAGAS (\d{2})-(\d{2})-(\d{4})( \d{2}h\d{2})?\.xlsx")


class _Operacao(ctypes.Structure):
    _fields_ = [("janela", ctypes.c_void_p), ("funcao", ctypes.c_uint), ("de", ctypes.c_wchar_p), ("para", ctypes.c_wchar_p), ("opcoes", ctypes.c_ushort),
                ("cancelou", ctypes.c_int), ("nomes", ctypes.c_void_p), ("titulo", ctypes.c_wchar_p)]


def para_lixeira(arquivo):
    """Manda para a Lixeira, de onde dá para recuperar. Devolve False se não conseguiu, por exemplo com o arquivo aberto no Excel."""
    if not hasattr(ctypes, "windll"):
        return False
    apagar, silencioso = 3, 0x40 | 0x10 | 0x4 | 0x400  # permite desfazer, sem perguntas nem janelas
    op = _Operacao(None, apagar, str(arquivo.resolve()) + "\0", None, silencioso, 0, None, None)
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return not arquivo.exists()


def limpar(pasta, criadas, hoje, dias):
    """Devolve (nomes removidos, nomes que não deu para remover)."""
    foram, ficaram = [], []
    for nome in criadas:
        m, arq = NOME.fullmatch(nome), pasta / nome
        if not m or not arq.is_file():
            continue
        if (hoje - dt.date(int(m[3]), int(m[2]), int(m[1]))).days > dias:
            (foram if para_lixeira(arq) else ficaram).append(nome)
    return foram, ficaram


def salvar(regra, dados, consulta, gravar, agora):
    """Grava a cópia do dia com `gravar(caminho)` e limpa as antigas. Devolve o que contar no resumo."""
    if agora.hour < regra["a_partir_das"]:
        return f"Cópia do dia: só a partir das {regra['a_partir_das']}h."
    pasta, lista = pathlib.Path(regra["pasta"]), dados / "copias.json"
    criadas = json.loads(lista.read_text(encoding="utf-8")) if lista.exists() else []
    linhas = []
    try:
        if consulta != agora.date():
            linhas.append(f"Cópia do dia não foi salva: a última consulta é de {consulta:%d/%m/%Y}.")
        else:
            pasta.mkdir(exist_ok=True)
            destino = pasta / f"VAGAS {consulta:%d-%m-%Y}.xlsx"
            if destino.exists():  # nunca passa por cima: pode ter anotação do usuário
                destino = pasta / f"VAGAS {consulta:%d-%m-%Y} {agora:%Hh%M}.xlsx"
            gravar(destino)
            if destino.name not in criadas:
                criadas.append(destino.name)
                lista.write_text(json.dumps(criadas, ensure_ascii=False, indent=1), encoding="utf-8")
            linhas.append(f"Cópia do dia salva: {destino}")
        foram, ficaram = limpar(pasta, criadas, agora.date(), regra["guardar_dias"])
        if foram:
            linhas.append(f"Cópias com mais de {regra['guardar_dias']} dias enviadas para a Lixeira: {', '.join(foram)}")
        if ficaram:
            linhas.append(f"Não deu para remover agora (arquivo aberto, ou sistema sem Lixeira): {', '.join(ficaram)}")
        lista.write_text(json.dumps([n for n in criadas if (pasta / n).is_file()], ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as erro:
        linhas.append(f"Falha na cópia do dia: {erro}")
    return "\n".join(linhas)
