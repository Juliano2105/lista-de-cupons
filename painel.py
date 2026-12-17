"""Gera o painel HTML da lista do dia (uma página só, sem nada externo)."""
import html
import json

MODELO = r"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cupons Mercado Livre · __DATA__</title>
<style>
:root{--bg:#f6f5f2;--card:#fff;--ink:#1d1d1b;--mute:#6b6a66;--line:#e6e3dc;--amar:#ffe14d;--verde:#1f8a4c;--azul:#2d5be3;--laranja:#c2620a}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--card:#1e1e1c;--ink:#f2f1ec;--mute:#a3a29c;--line:#33322f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{background:var(--amar);color:#1d1d1b;padding:22px 20px 18px}
.wrap{max-width:1040px;margin:0 auto;padding:0 20px}
h1{margin:0;font-size:24px;letter-spacing:-.01em}.sub{margin:4px 0 0;font-size:14px;opacity:.8}
.barra{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:18px auto 6px}
.chip{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:7px 14px;font:inherit;font-size:14px;cursor:pointer}
.chip[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.botao{border:0;border-radius:10px;padding:9px 14px;font:inherit;font-weight:600;cursor:pointer;background:var(--azul);color:#fff}
.botao.leve{background:transparent;color:var(--azul);border:1px solid var(--azul)}
.aviso{font-size:13px;color:var(--mute);margin:6px 0 14px}
.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px;padding-bottom:40px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:10px}
.topo{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.desc{font-size:30px;font-weight:800;line-height:1;letter-spacing:-.02em}
.onde{font-size:13px;color:var(--mute);margin-top:4px}
.selo{font-size:12px;font-weight:600;border-radius:999px;padding:3px 9px;white-space:nowrap}
.s2{background:#e3f4ea;color:var(--verde)}.s1{background:#fff1e0;color:var(--laranja)}.sx{background:#fde8e8;color:#b42318}
.codigo{display:flex;border:2px dashed var(--line);border-radius:10px;overflow:hidden}
.codigo span{flex:1;padding:10px 12px;font:700 17px ui-monospace,Menlo,Consolas,monospace;letter-spacing:.04em;word-break:break-all}
.codigo button{border:0;background:var(--ink);color:var(--bg);padding:0 14px;font:inherit;font-weight:600;cursor:pointer}
ul{margin:0;padding-left:18px;font-size:14px}li{margin:2px 0}
.rodape{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:auto;font-size:12px;color:var(--mute)}
.vazio{padding:40px;text-align:center;color:var(--mute)}
.falhas{font-size:13px;color:var(--mute);border-top:1px solid var(--line);padding:14px 0 30px}
.toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%) translateY(80px);background:var(--ink);color:var(--bg);padding:10px 16px;border-radius:10px;font-weight:600;transition:transform .2s}
.toast.on{transform:translateX(-50%) translateY(0)}
</style></head><body>
<header><div class="wrap"><h1>🎟️ Cupons Mercado Livre</h1><p class="sub">Lista de __DATA__ · <b id="total"></b></p></div></header>
<main class="wrap">
<div class="barra" id="filtros"></div>
<div class="barra"><button class="botao" id="tudo">Copiar todos os posts visíveis</button></div>
<p class="aviso">Nenhum cupom foi testado no carrinho. "2 fontes" quer dizer que dois lugares publicaram, não que funciona. Confira antes de divulgar.</p>
<div class="grade" id="grade"></div>
__FALHAS__
</main>
<div class="toast" id="toast"></div>
<script>
const CUPONS = __JSON__;
const grade = document.getElementById("grade"), toast = document.getElementById("toast");
let filtro = "todos";
function avisar(t){toast.textContent=t;toast.classList.add("on");clearTimeout(avisar.t);avisar.t=setTimeout(()=>toast.classList.remove("on"),1600)}
async function copiar(t,msg){try{await navigator.clipboard.writeText(t)}catch(e){const a=document.createElement("textarea");a.value=t;document.body.appendChild(a);a.select();document.execCommand("copy");a.remove()}avisar(msg)}
function el(tag,cls,txt){const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e}
function visiveis(){return CUPONS.filter(c=>filtro==="todos"||(filtro==="2"&&c.fontes.length>1)||(filtro==="hoje"&&c.vence_hoje))}
function desenhar(){
  grade.innerHTML="";const lista=visiveis();
  document.getElementById("total").textContent=CUPONS.length+" cupons";
  if(!lista.length){grade.appendChild(el("div","vazio","Nenhum cupom neste filtro."));return}
  for(const c of lista){
    const card=el("article","card"),topo=el("div","topo"),esq=el("div");
    esq.appendChild(el("div","desc",c.desconto+" OFF"));if(c.onde)esq.appendChild(el("div","onde","em "+c.onde));
    const selo=el("span","selo "+(c.conflito?"sx":c.fontes.length>1?"s2":"s1"),c.situacao);
    topo.append(esq,selo);
    const cod=el("div","codigo"),b=el("button",null,"Copiar");cod.append(el("span",null,c.codigo),b);
    b.onclick=()=>copiar(c.codigo,"Código "+c.codigo+" copiado");
    const ul=el("ul");for(const r of c.regras)ul.appendChild(el("li",null,r));
    const rod=el("div","rodape"),bp=el("button","botao leve","Copiar post");
    rod.append(el("span",null,c.fontes.join(" · ")),bp);
    bp.disabled=!c.post;bp.onclick=()=>copiar(c.post,"Post de "+c.codigo+" copiado");
    card.append(topo,cod,ul,rod);grade.appendChild(card);
  }
}
const ops=[["todos","Todos"],["2","Em 2+ fontes"],["hoje","Vencem hoje"]];
for(const [k,t] of ops){const b=el("button","chip",t);b.setAttribute("aria-pressed",k===filtro);b.onclick=()=>{filtro=k;document.querySelectorAll(".chip").forEach(x=>x.setAttribute("aria-pressed",x===b));desenhar()};document.getElementById("filtros").appendChild(b)}
document.getElementById("tudo").onclick=()=>{const p=visiveis().filter(c=>c.post).map(c=>c.post);copiar(p.join("\n\n"),p.length+" posts copiados")};
desenhar();
</script></body></html>"""


def gerar(dados, data, falhas):
    """dados: lista de dicts com codigo, desconto, onde, regras, situacao, fontes, post, conflito, vence_hoje."""
    bloco = ""
    if falhas:
        itens = "".join(f"<li>{html.escape(f)}</li>" for f in falhas)
        bloco = f'<div class="falhas"><b>Fontes sem resultado</b><ul>{itens}</ul></div>'
    js = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    return MODELO.replace("__DATA__", html.escape(data)).replace("__FALHAS__", bloco).replace("__JSON__", js)
