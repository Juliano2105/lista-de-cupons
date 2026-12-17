import unittest
from datetime import datetime
import buscar_cupons as b

AGORA = datetime(2026, 12, 17, 19, 0, tzinfo=b.BRT)
def msg(texto, data="2026-12-17T15:05:04+00:00"):
    return (f'<div data-post="c/1"><div class="tgme_widget_message_text js-message_reply_text">VELHO10<br>10% OFF</div>'
            f'<div class="tgme_widget_message_text js-message_text">{texto}</div><time datetime="{data}"></time></div>')

class T(unittest.TestCase):
    def tg(self, *a): return b.extrair_html(msg(*a), "telegram", "tg", AGORA)
    def test_regra_antes(self):
        r = self.tg("CUPONS MERCADO LIVRE<br><br>10% OFF acima de R$999, limite de R$150<br><code>MELIAF</code><br><br>20% OFF acima de R$200, limite de R$60<br><code>MELIBY</code>")
        self.assertEqual([(x.codigo, x.desconto, x.minimo, x.teto) for x in r], [("MELIAF","10%",999,150),("MELIBY","20%",200,60)])
    def test_regra_depois_e_valor_fixo(self):
        r = self.tg("Mercado Livre<br>MNIFLI<br>R$220 OFF acima de R$1.599<br>MELI12<br>10% OFF, limite R$30")
        self.assertEqual([(x.codigo, x.desconto, x.minimo, x.teto) for x in r], [("MNIFLI","R$ 220",1599,None),("MELI12","10%",None,30)])
    def test_ignora_antiga_outra_loja_esgotado(self):
        self.assertEqual(self.tg("Mercado Livre<br>10% OFF<br>MELI12", "2026-12-15T15:00:00+00:00"), [])
        self.assertEqual(self.tg("Shopee<br>80% OFF<br>C4SHB24"), [])
        self.assertEqual(self.tg("Mercado Livre<br>10% OFF ESGOTADO<br>MELI12"), [])
    def test_tabela_e_validade(self):
        h = "<table><tr><th>Código</th><th>Descrição</th></tr><tr><td>BKMELI</td><td>25% OFF (limite de R$ 50 de desconto) — válido hoje (17/12) até 23h59</td></tr><tr><td>VELHO25</td><td>25% OFF — válido até 16/12/2026</td></tr><tr><td>LEVE35</td><td>35% OFF válido até 10/01</td></tr></table>"
        r = b.extrair_html(h, "pagina", "s", AGORA)
        self.assertEqual([(x.codigo, x.teto, x.validade.year) for x in r], [("BKMELI",50,2026),("LEVE35",None,2027)])
    def test_junta_e_aponta_conflito(self):
        A = b.Achado
        c = b.juntar([A("X1AB","a","10%"),A("X1AB","b","10%"),A("Y2AB","a","10%"),A("Y2AB","b","15%"),A("Z3AB","a","5%"),A("Z3AB","a","5%")])
        self.assertEqual([(x.codigo, x.situacao) for x in c], [("X1AB","2 fontes"),("Z3AB","1 fonte"),("Y2AB","conferir: fontes divergem")])
    def test_onde_vale_e_meli_mais(self):
        a = b.ler_regras("25% OFF em Queima de Estoque (limite de R$ 50)", AGORA)
        c = b.ler_regras("10% OFF em Tecnologia, exclusivo Meli+", AGORA)
        self.assertEqual((a["onde"], a["meli_mais"], c["onde"], c["meli_mais"]), ("Queima de Estoque", False, "Tecnologia", True))
        cupom = b.juntar([b.Achado("X1AB", "a", "10%", onde="Tecnologia", meli_mais=True)])[0]
        self.assertIn("Vale em Tecnologia", b.post(cupom, {})); self.assertIn("Meli+", b.post(cupom, {}))
    def test_telegram_real_codigo_na_mesma_linha(self):
        h = ('<div data-post="c/9"><div class="tgme_widget_message_text js-message_text"><b>CUPONS MERCADO LIVRE</b><br>Em produtos selecionados<br><br>(esportes)<br>'
             '<b>10% OFF acima de R$999, limite de R$150:</b> <code>MELIAF</code><br><br>(itens bebês e pets)<br>'
             '<b>20% OFF acima de R$200, limite de R$60:</b> <code>MELIBY</code><br><br>ATIVE AQUI:<br><a href="https://meli.la/x">https://meli.la/x</a></div>'
             '<time datetime="2026-12-17T15:05:04+00:00"></time></div>')
        r = b.extrair_html(h, "telegram", "tg", AGORA)
        self.assertEqual([(x.codigo, x.desconto, x.minimo, x.teto, x.onde) for x in r],
                         [("MELIAF", "10%", 999, 150, "esportes"), ("MELIBY", "20%", 200, 60, "itens bebês e pets")])
    def test_telegram_meli_mais(self):
        h = ('<div data-post="c/8"><div class="tgme_widget_message_text js-message_text"><b>CUPOM MERCADO LIVRE</b><br>Tecnologia<br><br>(Exclusivo meli+) <br>'
             '<b>10% OFF acima de R$199, limite de R$100:</b> <code>TECHMELIMAIS</code></div><time datetime="2026-12-17T12:00:02+00:00"></time></div>')
        r = b.extrair_html(h, "telegram", "tg", AGORA)
        self.assertEqual([(x.codigo, x.minimo, x.teto, x.meli_mais) for x in r], [("TECHMELIMAIS", 199, 100, True)])
    def test_cuponation_real(self):
        card = ('<li><div role="button"><div><span>Verificado há 3h</span></div><div><span><span>25%</span> <span>OFF</span></span></div>'
                '<h3>Finalize sua compra com 25% OFF no Meli</h3><button><span>Ver Cupom</span></button><button>Detalhes</button>'
                '<div><span>Expira em 4 dias</span></div><div hidden><ol><li><p>Verificado por editores no carrinho</p><p>Editores verificaram há 3h</p></li></ol>'
                '<div><p>O voucher {c} é aplicável somente em compras a partir de R$1. Desconto máximo de R$500.</p></div></div></div></li>')
        r = b.extrair_html("<ol>" + card.format(c="ECONOMIANACOMPRA25") + card.replace("25%", "22%").format(c="OFERTAS22") + "</ol>", "pagina", "cn", AGORA)
        self.assertEqual([(x.codigo, x.desconto, x.minimo, x.teto, x.validade.day) for x in r],
                         [("ECONOMIANACOMPRA25", "25%", 1, 500, 21), ("OFERTAS22", "22%", 1, 500, 21)])
    def test_onde_generico_some(self):
        self.assertEqual(b.ler_regras("25% OFF em compras a partir de R$ 79", AGORA)["onde"], "")
    def test_moeda(self):
        self.assertEqual((b.reais(1599), b.reais(12.5), b.numero("1.599,90")), ("R$ 1.599", "R$ 12,50", 1599.9))
unittest.main()
