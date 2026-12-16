# -*- coding: utf-8 -*-
"""Limita as cópias automáticas guardadas na pasta de backups.

Cada leitura ou gravação cria uma cópia automática (Config_, Lido_, Antes_gravar_). Esta
função mantém só as mais recentes de cada tipo, por modelo de rádio. As cópias feitas
manualmente (Salvar arquivo) não entram aqui.
"""
import os
import re

# Quantas cópias automáticas manter por tipo e por modelo de rádio.
MANTER = 2


def poda(pasta, prefixo, modelo, manter=MANTER):
    """Apaga as cópias mais antigas de `prefixo` do `modelo`, deixando as `manter` mais recentes.
    Devolve os nomes apagados. Nunca apaga outros arquivos da pasta."""
    padrao = re.compile(rf"^{re.escape(prefixo)}.*_{re.escape(modelo)}(_[^.]*)?\.\w+$")
    try:
        nomes = [n for n in os.listdir(pasta) if padrao.match(n)]
    except OSError:
        return []
    nomes.sort(key=lambda n: _data(os.path.join(pasta, n)), reverse=True)
    apagados = []
    for n in nomes[max(manter, 0):]:
        try:
            os.remove(os.path.join(pasta, n))
            apagados.append(n)
        except OSError:
            pass
    return apagados


def _data(caminho):
    try:
        return os.path.getmtime(caminho)
    except OSError:
        return 0
