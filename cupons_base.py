#!/usr/bin/env python3
"""Leitura das páginas e das regras dos cupons (usado por buscar_cupons.py).

Uso:
  python buscar_cupons.py                         busca nas FONTES e grava em ./listas
  python buscar_cupons.py --texto site=pagina.txt usa um texto salvo, sem internet

Não faz login, não aplica cupom e não publica nada.
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

# (nome, tipo, endereço). Acrescente ou apague linhas à vontade.
FONTES = [
    ("Telegram cupons_mercadolivre", "telegram", "https://t.me/s/cupons_mercadolivre"),
    ("Telegram promocoesdodia", "telegram", "https://t.me/s/promocoesdodia"),
    ("Cuponation", "pagina", "https://www.cuponation.com.br/cupom-de-desconto-mercado-livre"),
]
AGENTE = "ListaDeCupons/1.0 (uso pessoal; uma consulta por dia)"
PAUSA = 3  # segundos entre consultas
IDADE_MAXIMA = timedelta(hours=24)  # mensagens de Telegram mais antigas são ignoradas
BRT = timezone(timedelta(hours=-3))

OUTRAS_LOJAS = ("amazon", "shopee", "aliexpress", "magalu", "kabum", "shein", "temu", "casas bahia")
NAO_SAO_CODIGOS = set(
    "CUPOM CUPONS DESCONTO DESCONTOS MERCADO LIVRE MERCADOLIVRE MELI OFERTA OFERTAS FRETE GRATIS "
    "CODIGO COPIAR PEGAR LINK APROVEITE ATENCAO NOVO NOVOS HOJE AGORA CORRE VALIDO PROMOCAO "
    "EXCLUSIVO TECNOLOGIA BELEZA MODA ESPORTES CASA LIVROS JOGOS VERIFICADO REGRAS".split()
)
VALOR = r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)"
RE_CODIGO = re.compile(r"[A-Z0-9]{4,24}")
RE_CODIGO_NA_FRASE = re.compile(r"(?i:cupom|c[oó]digo|voucher)\s*[:\-–]?\s*([A-Z0-9]{4,24})\b")
RE_EXPIRA_DIAS = re.compile(r"expira em (\d{1,3}) dias?", re.I)
RE_CATEGORIA = re.compile(r"(?:^|\n )\(([^()\n]{3,40})\)(?= \n|$)")
ONDE_GENERICO = ("compra", "produto", "iten", "toda", "todo", "vári", "vari", "seleç", "selecion", "oferta", "carrinho", "site")
RE_PORCENTO = re.compile(r"(\d{1,2})\s*%")
RE_REAIS_OFF = re.compile(VALOR + r"\s*(?:OFF|de desconto)", re.I)
RE_MINIMO = re.compile(r"(?:acima de|a partir de|m[ií]nim[oa](?: de)?:?)\s*" + VALOR, re.I)
RE_TETO = re.compile(r"(?:limitad[oa] a|limite(?: de)?:?|at[eé]|m[aá]ximo(?: de)?:?)\s*" + VALOR, re.I)
RE_VALIDADE = re.compile(r"(?:v[aá]lid[oa]|validade|expira)[^\n|]{0,40}?(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", re.I)

RE_ONDE = re.compile(r"(?:OFF|de desconto)\s+em\s+([^(|,;.\n—–·]{3,60}?)(?=\s+(?:acima|a partir|com|at[eé]|limitad|v[aá]lid)|[(|,;.\n—–·]|$)", re.I)


@dataclass
class Achado:
    codigo: str
    fonte: str
    desconto: str = ""
    minimo: float | None = None
    teto: float | None = None
    validade: datetime | None = None
    contexto: str = ""
    onde: str = ""
    meli_mais: bool = False


@dataclass
class Cupom:
    codigo: str
    achados: list = field(default_factory=list)

    @property
    def fontes(self):
        return sorted({a.fonte for a in self.achados})

    def valores(self, campo):
        vistos = []
        for a in self.achados:
            v = getattr(a, campo)
            if v not in (None, "") and v not in vistos:
                vistos.append(v)
        return vistos

    @property
    def conflitos(self):
        return [c for c in ("desconto", "minimo", "teto") if len(self.valores(c)) > 1]

    @property
    def situacao(self):
        if self.conflitos:
            return "conferir: fontes divergem"
        return f"{len(self.fontes)} fontes" if len(self.fontes) > 1 else "1 fonte"


class Texto(HTMLParser):
    """Converte HTML em linhas; células de tabela ficam separadas por '|'."""
    QUEBRAS = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "button", "section", "article"}
    IGNORAR = {"script", "style", "noscript"}

    def __init__(self):
        super().__init__()
        self.partes, self.ignorando = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORAR:
            self.ignorando += 1
        elif tag in self.QUEBRAS:
            self.partes.append("\n")
        elif tag in ("td", "th"):
            self.partes.append(" | ")

    def handle_endtag(self, tag):
        if tag in self.IGNORAR:
            self.ignorando = max(0, self.ignorando - 1)
        elif tag in self.QUEBRAS:
            self.partes.append("\n")

    def handle_data(self, data):
        if not self.ignorando:
            self.partes.append(data)


class Telegram(HTMLParser):
    """Extrai (texto, data) de cada mensagem da prévia pública de um canal."""

    def __init__(self):
        super().__init__()
        self.mensagens, self.prof = [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if a.get("data-post"):
            self.mensagens.append({"texto": "", "data": None})
        if self.prof:
            if tag == "div":
                self.prof += 1
            elif tag == "br":
                self.mensagens[-1]["texto"] += "\n"
            elif tag == "code":  # o canal marca o código com <code>: vira uma linha própria
                self.mensagens[-1]["texto"] += "\n"
        elif (tag == "div" and self.mensagens and "tgme_widget_message_text" in classes
              and "js-message_reply_text" not in classes):
            self.prof = 1
        if tag == "time" and a.get("datetime") and self.mensagens:
            try:
                self.mensagens[-1]["data"] = datetime.fromisoformat(a["datetime"])
            except ValueError:
                pass

    def handle_endtag(self, tag):
        if tag == "div" and self.prof:
            self.prof -= 1
        elif tag == "code" and self.prof:
            self.mensagens[-1]["texto"] += "\n"

    def handle_data(self, data):
        if self.prof:
            self.mensagens[-1]["texto"] += data


def numero(texto):
    return float(texto.replace(".", "").replace(",", "."))


def reais(valor):
    s = f"{valor:,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")
    return "R$ " + s.removesuffix(",00")


def ler_regras(trecho, agora):
    """Desconto, compra mínima, teto e validade citados em um trecho."""
    r = {"desconto": "", "minimo": None, "teto": None, "validade": None, "onde": "", "meli_mais": False}
    if m := RE_PORCENTO.search(trecho):
        r["desconto"] = f"{int(m[1])}%"
    elif m := RE_REAIS_OFF.search(trecho):
        r["desconto"] = reais(numero(m[1]))
    if m := RE_MINIMO.search(trecho):
        r["minimo"] = numero(m[1])
    if r["desconto"].endswith("%") and (m := RE_TETO.search(trecho)):
        r["teto"] = numero(m[1])
    if (m := RE_CATEGORIA.search(trecho)) and "meli" not in m[1].lower():
        r["onde"] = m[1].strip()
    elif (m := RE_ONDE.search(trecho)) and not m[1].strip().lower().startswith(ONDE_GENERICO):
        r["onde"] = m[1].strip()
    r["meli_mais"] = bool(re.search(r"meli\s?(?:\+|mais)", trecho, re.I))
    if m := RE_EXPIRA_DIAS.search(trecho):
        r["validade"] = (agora + timedelta(days=int(m[1]))).replace(hour=23, minute=59)
    elif re.search(r"expira hoje|v[aá]lido (?:s[oó] )?hoje", trecho, re.I):
        r["validade"] = agora.replace(hour=23, minute=59)
    elif m := RE_VALIDADE.search(trecho):
        try:
            fim = datetime(int(m[3] or agora.year), int(m[2]), int(m[1]), 23, 59, tzinfo=BRT)
            # "válido até 05/01" lido em dezembro é do ano seguinte
            if not m[3] and fim < agora - timedelta(days=180):
                fim = fim.replace(year=fim.year + 1)
            r["validade"] = fim
        except ValueError:
            pass
    return r


def codigos_da_linha(linha):
    achados = []
    for celula in linha.split("|"):
        c = re.sub(r"\s+copiar$", "", celula.strip(), flags=re.I)
        c = re.sub(r"^[^\w]+|[^\w]+$", "", c)
        if RE_CODIGO.fullmatch(c):
            achados.append(c)
    achados += RE_CODIGO_NA_FRASE.findall(linha)
    return [c for c in dict.fromkeys(achados)
            if c not in NAO_SAO_CODIGOS and any(x.isalpha() for x in c)]


def extrair(texto, fonte, agora):
    """Acha códigos e associa cada um às regras escritas perto dele."""
    linhas = [re.sub(r"\s+", " ", l).strip() for l in texto.splitlines()]
    linhas = [l for l in linhas if l]
    com_codigo = [(i, codigos_da_linha(l)) for i, l in enumerate(linhas)]
    com_codigo = [(i, c) for i, c in com_codigo if c]
    if not com_codigo:
        return []
    # Algumas fontes põem a regra antes do código, outras depois.
    antes = any(ler_regras(l, agora)["desconto"] for l in linhas[:com_codigo[0][0]])
    achados = []
    for n, (i, codigos) in enumerate(com_codigo):
        if ler_regras(linhas[i], agora)["desconto"]:
            trecho = linhas[i]
        elif antes:
            inicio = com_codigo[n - 1][0] + 1 if n else 0
            trecho = " \n ".join(linhas[max(inicio, i - 12):i + 1])
        else:
            fim = com_codigo[n + 1][0] if n + 1 < len(com_codigo) else len(linhas)
            trecho = " \n ".join(linhas[i:min(fim, i + 6)])
        regras = ler_regras(trecho, agora)
        baixo = trecho.lower()
        if not regras["desconto"] or "esgotad" in baixo or "expirad" in baixo:
            continue
        if any(loja in baixo for loja in OUTRAS_LOJAS):
            continue
        if regras["validade"] and regras["validade"] < agora:
            continue
        contexto = trecho.replace(" \n ", " · ")[:200]
        achados += [Achado(c, fonte, contexto=contexto, **regras) for c in codigos]
    return achados


def eh_mercado_livre(texto):
    t = texto.lower()
    nosso = sum(t.count(p) for p in ("mercado livre", "mercadolivre", "meli.la"))
    return nosso > 0 and nosso >= sum(t.count(l) for l in OUTRAS_LOJAS)


def extrair_html(html, tipo, fonte, agora):
    if tipo == "telegram":
        p = Telegram()
        p.feed(html)
        achados = []
        for m in p.mensagens:
            recente = m["data"] and agora - m["data"] <= IDADE_MAXIMA
            if recente and eh_mercado_livre(m["texto"]):
                achados += extrair(m["texto"], fonte, agora)
        return achados
    p = Texto()
    p.feed(html)
    return extrair("".join(p.partes), fonte, agora)
