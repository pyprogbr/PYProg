# -*- coding: utf-8 -*-
"""
Conversão de canais entre modelos de rádio.

A origem (a programação carregada) é ajustada às regras do rádio de destino, e o
resultado traz a situação de cada linha para a tela de revisão. A revisão só
mostra. Os ajustes de nome e potência são feitos depois, na programação do rádio de
destino, a partir do arquivo exportado.

Situações (derivadas da linha):
  ok          passa sem mudança
  ajustado    mudou algo (nome cortado, sem acento, potência)
  descartado  não cabe no destino (fora das faixas ou sem espaço)
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field, replace

import programacao as pg

OK, AJUSTADO, DESCARTADO = "ok", "ajustado", "descartado"


@dataclass
class Linha:
    origem: pg.Canal
    canal: pg.Canal | None = None                # já ajustado ao destino; None se fora das faixas
    motivos: list = field(default_factory=list)  # ajustes feitos ou motivo de descarte
    sem_espaco: bool = False                     # cabe nas faixas, mas o destino (ou a zona) já está cheio
    zona: int | None = None                      # zona escolhida pelo usuário (None = automática)
    incluir: bool = True                         # False = excluída pelo usuário na conferência
    nome_auto: str = ""                          # nome ajustado automaticamente ao destino
    nome_editado: str | None = None              # nome digitado pelo usuário (None = automático)
    texto_sem_espaco: str = ""

    @property
    def destino(self) -> pg.Canal | None:
        return None if (self.canal is None or self.sem_espaco) else self.canal

    @property
    def situacao(self) -> str:
        """Situação da conversão, independente de estar marcado para importar."""
        if self.canal is None:
            return DESCARTADO
        return AJUSTADO if (self.motivos or self.nome_editado) else OK

    def motivos_texto(self, total_canais=None) -> str:
        textos = list(self.motivos)
        if self.nome_editado:
            textos.append("nome editado manualmente")
        if self.sem_espaco:
            textos.append(self.texto_sem_espaco or f"sem espaço: o destino comporta {total_canais} canais")
        return "; ".join(textos)


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")


sem_acento = _sem_acento


def _potencia(valor: str) -> str:
    if valor in pg.POTENCIAS:
        return valor
    return "Baixa" if valor.lower().startswith(("m", "b")) else "Alta"


def ajusta(origem: pg.Canal, destino: pg.Perfil) -> Linha:
    """Ajusta um canal às regras do destino. Sem canal de destino se as frequências não couberem."""
    rx_mhz = origem.rx / 1e6
    if not destino.rx_valido(origem.rx):
        return Linha(origem, None, [f"{rx_mhz:.4f} MHz fora das faixas do destino"])
    tx = origem.tx
    if tx is not None and origem.modo != "AM" and not destino.tx_valido(tx):
        return Linha(origem, None, [f"transmissão em {tx / 1e6:.4f} MHz fora das faixas do destino"])

    motivos = []
    nome = _sem_acento(origem.nome)
    if nome != origem.nome:
        motivos.append("acento removido do nome")
    if len(nome) > destino.nome_max:
        motivos.append(f"nome cortado de {len(nome)} para {destino.nome_max} caracteres")
        nome = nome[:destino.nome_max].rstrip()
    potencia = _potencia(origem.potencia)
    if potencia != origem.potencia:
        motivos.append(f"potência {origem.potencia} ajustada para {potencia}")
    canal = replace(origem, numero=0, nome=nome, potencia=potencia, perfil=destino, bruto=b"\xff" * 32)
    return Linha(origem, canal, motivos, nome_auto=nome)


def zonas_do_destino(destino: pg.Perfil) -> list[int]:
    """Zonas que o usuário pode escolher. Rádio sem zonas (lista única) devolve lista vazia."""
    if destino.total_zonas <= 1 or destino.canais_por_zona >= destino.total_canais:
        return []
    return list(range(1, destino.total_zonas + 1))


def numera(linhas, destino: pg.Perfil, reservados=frozenset()):
    """Numera os canais que o usuário mantém, nas posições livres do destino.

    `reservados` são números já ocupados no rádio de destino (canais que se mantêm). Os números
    começam em `destino.primeiro_numero` (1 nos rádios Baofeng; 0 no IC-2730A). Canais com zona
    escolhida entram na primeira posição livre do bloco da zona, na ordem da origem. Os da zona
    automática usam as primeiras posições livres. Os que não cabem, ou que o usuário excluiu,
    ficam como descartados (sem espaço). Também aplica os nomes editados.
    """
    por_zona = destino.canais_por_zona
    primeiro = getattr(destino, "primeiro_numero", 1)
    ultimo = primeiro + destino.total_canais - 1
    ocupados = set(reservados)
    for l in linhas:
        l.sem_espaco = False
        l.texto_sem_espaco = ""
        if l.canal is not None and not l.incluir:
            l.sem_espaco = True
            l.texto_sem_espaco = "não marcado para importar"
        if l.canal is not None and l.nome_auto:
            nome = l.nome_editado or l.nome_auto
            if nome != l.canal.nome:
                l.canal = replace(l.canal, nome=nome)
    # 1) canais com zona escolhida
    for l in linhas:
        if l.canal is None or l.zona is None or l.sem_espaco:
            continue
        inicio = (l.zona - 1) * por_zona + primeiro
        if inicio > ultimo:
            l.sem_espaco = True
            l.texto_sem_espaco = f"zona {l.zona} não existe neste rádio"
            continue
        livres = [n for n in range(inicio, min(inicio + por_zona, ultimo + 1)) if n not in ocupados]
        if not livres:
            l.sem_espaco = True
            l.texto_sem_espaco = f"zona {l.zona} sem posições livres"
            continue
        ocupados.add(livres[0])
        l.canal = replace(l.canal, numero=livres[0])
    # 2) canais na zona automática: primeiras posições livres
    n = primeiro
    for l in linhas:
        if l.canal is None or l.zona is not None or l.sem_espaco:
            continue
        while n in ocupados:
            n += 1
        if n <= ultimo:
            l.canal = replace(l.canal, numero=n)
            ocupados.add(n)
            n += 1
        else:
            l.sem_espaco = True
            l.texto_sem_espaco = "sem posição livre no destino"
    return linhas


def colocados(linhas) -> set:
    """Índices das linhas que têm posição no destino."""
    return {i for i, l in enumerate(linhas) if l.destino is not None}


def tenta_marcar(linhas, i, destino: pg.Perfil, reservados=frozenset()) -> bool:
    """Marca a linha `i` para importar, se houver posição livre para ela sem tirar a de outra.
    Devolve False (e deixa como estava) se não couber."""
    l = linhas[i]
    if l.canal is None:
        return False
    if l.incluir:
        return True
    numera(linhas, destino, reservados)           # estado atual antes de tentar
    antes = colocados(linhas)
    l.incluir = True
    numera(linhas, destino, reservados)
    depois = colocados(linhas)
    if i in depois and antes <= depois:
        return True
    l.incluir = False
    numera(linhas, destino, reservados)
    return False


def sincroniza(linhas, destino: pg.Perfil, reservados=frozenset()) -> int:
    """Desmarca as linhas marcadas que não couberam (após mudança de espaço ou de zona).
    Devolve quantas foram desmarcadas."""
    numera(linhas, destino, reservados)
    soltas = 0
    for l in linhas:
        if l.canal is not None and l.incluir and l.destino is None:
            l.incluir = False
            soltas += 1
    if soltas:
        numera(linhas, destino, reservados)
    return soltas


def converte(canais, destino: pg.Perfil):
    """Devolve a lista de Linha (uma por canal ocupado da origem), na ordem da origem."""
    linhas = [ajusta(c, destino) for c in canais if not c.vazio]
    return numera(linhas, destino)


def canais_do_destino(linhas):
    return [l.destino for l in linhas if l.destino is not None]


def resumo(linhas):
    conv = [l for l in linhas if l.canal is not None]
    ajustados = sum(1 for l in conv if l.situacao == AJUSTADO)
    return (f"{len(conv)} canais convertidos, {ajustados} ajustados, "
            f"{len(linhas) - len(conv)} fora das faixas do destino")
