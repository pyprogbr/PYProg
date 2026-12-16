# -*- coding: utf-8 -*-
"""Ponte entre o IC-2730A (driver do CHIRP) e os canais do PYProg (pg.Canal).

Usada em dois sentidos:
  - importar canais de outro rádio para o IC-2730A (PerfilIcom + grava);
  - usar os canais de um arquivo .icf como origem na conversão para os rádios Baofeng
    (canais_do_icf).

Tons: CTCSS (Tone, TSQL e Cross Tone->Tone) e DCS (DTCS). Outros tons não são convertidos;
nesse caso o canal entra sem o tom e o motivo aparece na tela de conferência.
"""
from __future__ import annotations

import programacao as pg

SEM = pg.SEM_TOM


class PerfilIcom:
    """O IC-2730A visto pela conversão de canais: mesmos campos de um perfil do PYProg."""
    tem_zonas = False
    total_zonas = 1

    def __init__(self, radio, mod):
        self.radio = radio
        self.mod = mod
        feats = radio.get_features()
        lo, hi = feats.memory_bounds
        self.primeiro_numero = lo
        self.total_canais = hi - lo + 1
        self.canais_por_zona = self.total_canais
        self.nome = mod.NOME
        self.nome_max = mod.TAM_NOME
        self._bandas = feats.valid_bands

    def rx_valido(self, hz):
        return any(a <= hz <= b for a, b in self._bandas)

    def tx_valido(self, hz):
        return self.rx_valido(hz)


def _ctcss(v):
    return f"{float(v):.1f}" if v else SEM


def _dcs(codigo, pol):
    return f"D{int(codigo):03d}{'I' if pol == 'R' else 'N'}"


def _tons_de(m, avisos):
    t = m.tmode or ""
    if t == "":
        return SEM, SEM
    if t == "Tone":
        return _ctcss(m.rtone), SEM
    if t in ("TSQL", "TSQL-R"):
        if t == "TSQL-R":
            avisos.append("tom reverso (TSQL-R) convertido como tom normal")
        v = _ctcss(m.ctone)
        return v, v
    if t in ("DTCS", "DTCS-R"):
        if t == "DTCS-R":
            avisos.append("DCS reverso (DTCS-R) convertido como DCS normal")
        pol = m.dtcs_polarity or "NN"
        return _dcs(m.dtcs, pol[0]), _dcs(m.dtcs, pol[1])
    if t == "Cross":
        pol = m.dtcs_polarity or "NN"
        if m.cross_mode == "Tone->Tone":
            return _ctcss(m.rtone), _ctcss(m.ctone)
        if m.cross_mode == "DTCS->":                       # DCS só no TX
            return _dcs(m.dtcs, pol[0]), SEM
        if m.cross_mode == "Tone->DTCS":                   # tom no TX, DCS no RX
            return _ctcss(m.rtone), _dcs(m.dtcs, pol[1])
        if m.cross_mode == "DTCS->Tone":                   # DCS no TX, tom no RX
            return _dcs(m.dtcs, pol[0]), _ctcss(m.ctone)
    avisos.append(f"tom {t} não convertido: o canal entrou sem tom")
    return SEM, SEM


def canal_de_memoria(m, numero, radio):
    """Converte uma memória do IC-2730A em pg.Canal. Devolve (canal, avisos)."""
    avisos = []
    tx, rx = _tons_de(m, avisos)
    duplex = m.duplex if m.duplex in ("+", "-") else "Simplex"
    offset = int(m.offset) if duplex != "Simplex" else 0
    potencia = "Alta"
    niveis = [float(p) for p in radio.get_features().valid_power_levels]
    if niveis and m.power is not None and float(m.power) < max(niveis):
        potencia = "Baixa"
    if m.mode not in ("FM", "NFM"):
        avisos.append(f"modo {m.mode} não convertido")
    largura = "Estreita (NFM)" if m.mode == "NFM" else "Larga (FM)"
    canal = pg.Canal(numero=numero, vazio=False, nome=(m.name or "").strip(), rx=int(m.freq),
                     duplex=duplex, offset=offset, tom_tx=tx, tom_rx=rx,
                     potencia=potencia, largura=largura)
    return canal, avisos


def canais_do_radio(radio):
    """Canais em uso do IC-2730A. Devolve (canais, avisos) com os avisos por número de memória."""
    lo, hi = radio.get_features().memory_bounds
    canais, avisos = [], {}
    for n in range(lo, hi + 1):
        m = radio.get_memory(n)
        if m.empty:
            continue
        c, av = canal_de_memoria(m, n, radio)
        canais.append(c)
        if av:
            avisos[n] = av
    return canais, avisos


def canais_do_icf(caminho):
    """Lê um .icf do IC-2730A e devolve (canais, avisos), como canais_do_radio."""
    import icom2730 as ic
    return canais_do_radio(ic.abre_icf(caminho))


def _cod_tom(txt):
    """Interpreta o tom de um canal do PYProg. Devolve ('nenhum',), ('ctcss', v), ('dcs', código, invertido) ou None."""
    if txt in (SEM, "", None):
        return ("nenhum",)
    if len(txt) == 5 and txt[0] == "D" and txt[1:4].isdigit() and txt[4] in "NI":
        return ("dcs", int(txt[1:4]), txt[4] == "I")
    try:
        return ("ctcss", float(txt))
    except ValueError:
        return None


def campos_de_canal(c, radio):
    """Campos de uma memória do IC-2730A para o canal c. Devolve (campos, motivo)."""
    tx, rx = _cod_tom(c.tom_tx), _cod_tom(c.tom_rx)
    if tx is None or rx is None:
        return None, "tom que o IC-2730A não usa"
    feats = radio.get_features()
    campos = {"freq": int(c.rx), "mode": "NFM" if c.largura.startswith("Estreita") else "FM",
              "duplex": "", "offset": 0, "skip": "", "tmode": ""}
    if c.duplex in ("+", "-"):
        campos.update(duplex=c.duplex, offset=int(c.offset))
    if tx[0] == "nenhum" and rx[0] == "nenhum":
        pass
    elif tx[0] == "ctcss" and rx[0] == "nenhum":
        campos.update(tmode="Tone", rtone=tx[1])
    elif tx[0] == "ctcss" and rx[0] == "ctcss":
        if tx[1] == rx[1]:
            campos.update(tmode="TSQL", ctone=tx[1])
        else:
            campos.update(tmode="Cross", cross_mode="Tone->Tone", rtone=tx[1], ctone=rx[1])
    elif tx[0] == "dcs" and rx[0] == "dcs" and tx[1] == rx[1]:
        campos.update(tmode="DTCS", dtcs=tx[1],
                      dtcs_polarity=("R" if tx[2] else "N") + ("R" if rx[2] else "N"))
    elif tx[0] == "dcs" and rx[0] == "nenhum":
        # DCS só no TX (como o VIRADOURO no UV-17): no IC-2730A é o modo cruzado "DTCS->"
        campos.update(tmode="Cross", cross_mode="DTCS->", dtcs=tx[1],
                      dtcs_polarity=("R" if tx[2] else "N") + "N")
    elif tx[0] == "ctcss" and rx[0] == "dcs":
        campos.update(tmode="Cross", cross_mode="Tone->DTCS", rtone=tx[1], dtcs=rx[1],
                      dtcs_polarity="N" + ("R" if rx[2] else "N"))
    elif tx[0] == "dcs" and rx[0] == "ctcss":
        campos.update(tmode="Cross", cross_mode="DTCS->Tone", dtcs=tx[1], ctone=rx[1],
                      dtcs_polarity=("R" if tx[2] else "N") + "N")
    else:
        return None, "combinação de tons que o IC-2730A não usa"
    niveis = list(feats.valid_power_levels)
    if niveis:
        campos["power"] = min(niveis, key=float) if c.potencia == "Baixa" else max(niveis, key=float)
    nome = "".join(ch for ch in (c.nome or "").upper() if ch in feats.valid_characters)
    campos["name"] = nome[:feats.valid_name_length]
    return campos, ""


def grava(radio, canais, mod, limpar=False):
    """Grava os canais nas memórias do IC-2730A (ainda sem gravar no rádio). Valida tudo antes.
    Com `limpar`, apaga os canais atuais antes. Devolve quantos canais foram gravados."""
    prontos = []
    for c in canais:
        campos, motivo = campos_de_canal(c, radio)
        if campos is None:
            raise mod.ErroIcom(f"O canal {c.numero} ({c.nome or c.rx}) não pode ser gravado: {motivo}.")
        m = radio.get_memory(c.numero).dupe()
        m.number = c.numero
        m.empty = False
        for k, v in campos.items():
            setattr(m, k, v)
        try:
            mod.valida(radio, m)
        except mod.ErroIcom as e:
            raise mod.ErroIcom(f"O canal {c.numero} ({c.nome or c.rx}) não pode ser gravado:\n{e}") from e
        prontos.append(m)
    if limpar:
        lo, hi = radio.get_features().memory_bounds
        for n in range(lo, hi + 1):
            if not radio.get_memory(n).empty:
                radio.erase_memory(n)
    for m in prontos:
        radio.set_memory(m)
    return len(prontos)
