"""Teste das fontes gratuitas que trazem produto + cupom. Só lê; respeita robots.txt."""
import json, re, sys, urllib.request, urllib.robotparser, urllib.error
from urllib.parse import urlsplit, urlunsplit

UA = "ListaDeCupons/1.0 (uso pessoal; teste de fontes)"
robots = {}

def permitido(url):
    base = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    if base not in robots:
        rp = urllib.robotparser.RobotFileParser(base + "/robots.txt")
        try:
            rp.read()
        except Exception:
            rp = None
        robots[base] = rp
    rp = robots[base]
    return rp is None or rp.can_fetch(UA, url)

def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pt-BR"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.status, r.geturl(), r.read(6_000_000).decode("utf-8", "replace")

class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

def destino(url, saltos=6):
    abre = urllib.request.build_opener(SemRedirecionar)
    for _ in range(saltos):
        if not permitido(url):
            return None, "robots.txt não permite " + url
        try:
            abre.open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20)
            return None, "sem redirecionamento"
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location")
            if not loc:
                return None, f"HTTP {e.code}"
            url = urllib.parse.urljoin(url, loc)
            if "mercadolivre.com.br" in url or "mercadolibre.com" in url:
                p = urlsplit(url)
                return urlunsplit((p.scheme, p.netloc, p.path, "", "")), None
    return None, "muitos saltos"

out = ["# Teste das fontes gratuitas", ""]

# 1) Promobit: promoções do Mercado Livre, com produto e cupom no mesmo item
url = "https://www.promobit.com.br/promocoes/loja/mercado-livre/"
out.append("## Promobit")
if not permitido(url):
    out.append("robots.txt não permite a página.")
else:
    try:
        st, _, html = baixar(url)
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
        ofertas = []
        if m:
            d = json.loads(m.group(1))
            ofertas = [o for o in (d.get("props", {}).get("pageProps", {}).get("serverOffers", {}) or {}).get("offers", []) or []
                       if o.get("storeDomain") == "mercadolivre.com.br"]
        com = [o for o in ofertas if o.get("offerCoupon")]
        out.append(f"HTTP {st}. {len(ofertas)} ofertas do Mercado Livre, {len(com)} com cupom.")
        out.append("")
        out.append("| Produto | Preço | Antes | Cupom | Link do produto |")
        out.append("|---|---|---|---|---|")
        for o in (com + [x for x in ofertas if not x.get("offerCoupon")])[:12]:
            link, erro = destino(f"https://www.promobit.com.br/Redirect/to/{o.get('offerId')}/") if o in com[:6] else (None, "não testado")
            out.append(f"| {str(o.get('offerTitle',''))[:70]} | {o.get('offerPrice')} | {o.get('offerOldPrice')} | {o.get('offerCoupon') or ''} | {link or erro} |")
        if ofertas:
            out += ["", "Campos disponíveis em cada oferta: " + ", ".join(sorted(ofertas[0].keys()))]
    except Exception as e:
        out.append(f"Falhou: {e}")

# 2) Página Ofertas do dia do próprio Mercado Livre
out += ["", "## Mercado Livre, Ofertas do dia"]
url = "https://www.mercadolivre.com.br/ofertas"
if not permitido(url):
    out.append("robots.txt não permite a página.")
else:
    try:
        st, final, html = baixar(url)
        cards = len(re.findall(r'poly-card', html))
        cupom = re.findall(r'[^<>]{0,60}[Cc]upom[^<>]{0,60}', html)
        out.append(f"HTTP {st}, terminou em {final}. Cartões de produto: {cards}. Trechos com 'cupom': {len(cupom)}.")
        for t in cupom[:5]:
            out.append("- " + re.sub(r"\s+", " ", t).strip()[:120])
    except Exception as e:
        out.append(f"Falhou: {e}")

texto = "\n".join(out)
print(texto)
import os
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(texto + "\n")
