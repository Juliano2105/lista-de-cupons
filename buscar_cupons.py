#!/usr/bin/env python3
"""Busca cupons do Mercado Livre em fontes públicas e gera a lista do dia.

Uso:
  python buscar_cupons.py                         busca nas FONTES e grava em ./listas
  python buscar_cupons.py --texto site=pagina.txt usa um texto salvo, sem internet

Não faz login, não aplica cupom e não publica nada.
As fontes e as regras de leitura ficam em cupons_base.py.
"""
import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from cupons_base import *  # noqa: F401,F403
import painel
from cupons_base import AGENTE, BRT, FONTES, PAUSA, extrair, extrair_html, reais, Cupom

def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Language": "pt-BR"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(5_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")


def robots_permite(url):
    base = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    try:
        regras = baixar(base + "/robots.txt")
    except urllib.error.HTTPError as e:
        return e.code in (404, 410)  # sem robots.txt: liberado; outros erros: não insiste
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(regras.splitlines())
    return rp.can_fetch(AGENTE, url)


def juntar(achados):
    cupons = {}
    for a in achados:
        cupons.setdefault(a.codigo, Cupom(a.codigo)).achados.append(a)
    return sorted(cupons.values(), key=lambda c: (bool(c.conflitos), -len(c.fontes), c.codigo))


def descrever(c):
    partes = [" ou ".join(c.valores("desconto")) + " OFF"]
    if v := c.valores("onde"):
        partes.append("vale em " + v[0])
    if any(a.meli_mais for a in c.achados):
        partes.append("só para assinantes Meli+")
    if v := c.valores("minimo"):
        partes.append("compra mínima " + " ou ".join(map(reais, v)))
    if v := c.valores("teto"):
        partes.append("desconto até " + " ou ".join(map(reais, v)))
    if v := c.valores("validade"):
        partes.append("até " + min(v).strftime("%d/%m/%Y"))
    return partes


def post(c, config):
    link = config.get("links", {}).get(c.codigo) or config.get("link_padrao") or "[COLE SEU LINK DE AFILIADO]"
    d = descrever(c)
    linhas = [f"🎟️ *{d[0]} no Mercado Livre*", f"Cupom: *{c.codigo}*"]
    linhas += ["• " + p[0].upper() + p[1:] for p in d[1:]]
    linhas += [link, "Só em itens participantes. Pode esgotar antes do prazo.", "#publi · link de afiliado"]
    return "\n".join(linhas)


def gravar(cupons, falhas, pasta, config, agora):
    pasta.mkdir(parents=True, exist_ok=True)
    dia = agora.astimezone(BRT)
    md = [f"# Cupons Mercado Livre, {dia:%d/%m/%Y %H:%M}", "",
          "Nenhum destes cupons foi testado no carrinho.", "",
          "| Código | Regras | Situação | Fontes |", "|---|---|---|---|"]
    md += [f"| {c.codigo} | {', '.join(descrever(c))} | {c.situacao} | {', '.join(c.fontes)} |" for c in cupons]
    if falhas:
        md += ["", "## Fontes sem resultado", ""] + [f"- {f}" for f in falhas]
    prontos = [c for c in cupons if not c.conflitos]
    md += ["", "## Textos para os grupos", ""]
    for c in prontos:
        md += ["```", post(c, config), "```", ""]
    base = pasta / f"cupons-{dia:%Y-%m-%d}"
    base.with_suffix(".md").write_text("\n".join(md), encoding="utf-8")
    with base.with_suffix(".csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["codigo", "desconto", "minimo", "teto", "validade", "vale_em", "so_meli_mais", "situacao", "fontes", "trecho_original"])
        for c in cupons:
            w.writerow([c.codigo, " ou ".join(c.valores("desconto")), " ou ".join(map(reais, c.valores("minimo"))),
                        " ou ".join(map(reais, c.valores("teto"))),
                        " ou ".join(v.strftime("%d/%m/%Y") for v in c.valores("validade")),
                        " / ".join(c.valores("onde")), "sim" if any(a.meli_mais for a in c.achados) else "",
                        c.situacao, ", ".join(c.fontes), c.achados[0].contexto])
    dados = []
    for c in cupons:
        d = descrever(c)
        validade = c.valores("validade")
        dados.append({
            "codigo": c.codigo, "desconto": " ou ".join(c.valores("desconto")),
            "onde": (c.valores("onde") or [""])[0], "regras": [p[0].upper() + p[1:] for p in d[1:]],
            "situacao": c.situacao, "fontes": c.fontes, "conflito": bool(c.conflitos),
            "post": "" if c.conflitos else post(c, config),
            "vence_hoje": bool(validade) and min(validade).date() == dia.date(),
        })
    pagina = painel.gerar(dados, f"{dia:%d/%m/%Y %H:%M}", falhas)
    (pasta / "painel.html").write_text(pagina, encoding="utf-8")
    base.with_suffix(".html").write_text(pagina, encoding="utf-8")
    return base.with_suffix(".md")


def main():
    ap = argparse.ArgumentParser(description="Gera a lista diária de cupons do Mercado Livre.")
    ap.add_argument("--texto", action="append", metavar="NOME=ARQUIVO", help="lê um texto salvo em vez da internet")
    ap.add_argument("--saida", type=Path, default=Path("listas"))
    ap.add_argument("--config", type=Path, default=Path("config.json"))
    args = ap.parse_args()
    agora = datetime.now(BRT)
    config = json.loads(args.config.read_text(encoding="utf-8")) if args.config.exists() else {}
    achados, falhas = [], []
    if args.texto:
        for item in args.texto:
            nome, _, arquivo = item.partition("=")
            achados += extrair(Path(arquivo).read_text(encoding="utf-8"), nome, agora)
    else:
        for n, (nome, tipo, url) in enumerate(FONTES):
            if n:
                time.sleep(PAUSA)
            try:
                if not robots_permite(url):
                    falhas.append(f"{nome}: o site não autoriza a leitura automática")
                    continue
                novos = extrair_html(baixar(url), tipo, nome, agora)
                print(f"{nome}: {len(novos)} cupons")
                achados += novos
                if not novos:
                    falhas.append(f"{nome}: nenhum cupom reconhecido")
            except (OSError, ValueError) as e:
                falhas.append(f"{nome}: {e}")
    for f in falhas:
        print("AVISO", f, file=sys.stderr)
    if not achados:
        print("Nenhum cupom encontrado; nenhuma lista foi gravada.", file=sys.stderr)
        return 1
    cupons = juntar(achados)
    print(f"{len(cupons)} cupons em {gravar(cupons, falhas, args.saida, config, agora)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
