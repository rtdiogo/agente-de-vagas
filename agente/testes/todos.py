"""Roda todos os testes ao mesmo tempo. Não usa a internet, o seu perfil nem o seu Telegram. Uso: python agente/testes/todos.py"""
import concurrent.futures as cf
import os
import pathlib
import subprocess
import sys

AQUI = pathlib.Path(__file__).resolve().parent


def rodar(arq):
    r = subprocess.run([sys.executable, str(arq)], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return arq.stem, r.returncode, r.stdout, r.stderr


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    falhou = False
    with cf.ThreadPoolExecutor(4) as ex:
        for nome, codigo, saida, erro in ex.map(rodar, sorted(AQUI.glob("testar_*.py"))):
            linhas = saida.strip().splitlines()
            print(f"{'ok   ' if codigo == 0 else 'FALHA'} {nome}: {linhas[-1] if linhas else 'sem resultado'}")
            if codigo:
                falhou = True
                print("\n".join(l for l in linhas if l.startswith("FALHA")), erro[-2000:], sep="\n")
    sys.exit(falhou)
