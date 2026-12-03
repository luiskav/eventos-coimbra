"""Página myowncity.net/app (backlog A2): um só link para partilhar a app.

    Android  → Google Play (quando "app_android" estiver ligado na configuração remota)
    iPhone   → o site (até haver app na App Store)
    Computador (ou Android antes da aprovação) → página com o botão da loja e um QR code

O link nunca muda: quando a app chegar à App Store, só se muda esta página.
O GitHub Pages serve /app a partir de app.html. Gerada pelo scripts/splash.py.
"""

import html
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
URL_PLAY = "https://play.google.com/store/apps/details?id=net.myowncity.app"
QR = Path(__file__).resolve().parent / "qr-app.svg"   # aponta para https://myowncity.net/app

TEXTOS = {
    "pt": {"titulo": "Instala a app", "loja": "Disponível no Google Play",
           "breve": "A app Android chega em breve à Google Play.",
           "iphone": "No iPhone, usa o site enquanto a app não chega à App Store.",
           "qr": "Aponta a câmara do telemóvel para abrir este link.", "site": "Abrir o site"},
    "en": {"titulo": "Get the app", "loja": "Get it on Google Play",
           "breve": "The Android app is coming soon to Google Play.",
           "iphone": "On iPhone, use the website until the app reaches the App Store.",
           "qr": "Point your phone's camera here to open this link.", "site": "Open the website"},
}


def _svg_qr() -> str:
    texto = QR.read_text(encoding="utf-8")
    return texto[texto.index("<svg"):].replace('width="29mm" height="29mm"',
                                                 'width="180" height="180"')


def construir(cfg: dict) -> str:
    nome = html.escape(cfg.get("nome", "My Own City"))
    cor_fundo = cfg.get("cor_fundo", "#0A0A0A")
    base = (cfg.get("url_site") or "https://myowncity.net").rstrip("/")
    imagem_partilha = f"{base}/partilha.jpg"   # a mesma do site (ver seo.IMAGEM_PARTILHA)
    textos = json.dumps(TEXTOS, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="pt-PT" translate="no">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="google" content="notranslate">
<title>{nome} · App</title>
<meta name="description" content="Instala a app {nome}: toda a agenda de Coimbra num só sítio.">
<link rel="icon" href="/favicon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{nome}">
<meta property="og:title" content="{nome} · App">
<meta property="og:description" content="Toda a agenda de Coimbra num só sítio.">
<meta property="og:url" content="{base}/app">
<meta property="og:image" content="{imagem_partilha}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<style>
  body{{margin:0;min-height:100vh;background:{cor_fundo};color:#F5F5F7;
       font-family:system-ui,-apple-system,"Segoe UI",sans-serif;display:flex;
       align-items:center;justify-content:center;text-align:center}}
  main{{padding:32px 24px;max-width:420px}}
  img.logo{{width:120px;height:120px}}
  h1{{font-size:28px;margin:16px 0 8px}}
  p{{color:#A1A1A6;font-size:16px;line-height:1.4}}
  a.loja{{display:inline-block;margin:16px 0;padding:14px 22px;border-radius:999px;
         background:#F9C441;color:#0A0A0A;font-weight:600;text-decoration:none}}
  a.site{{color:#F5F5F7}}
  .qr{{background:#F5F5F7;border-radius:16px;padding:12px;display:inline-block;margin-top:8px}}
  .escondido{{display:none !important}}
</style>
</head>
<body>
<main>
  <img class="logo" src="/logo.png" alt="{nome}">
  <h1 id="titulo"></h1>
  <a id="loja" class="loja escondido" href="{URL_PLAY}"></a>
  <p id="aviso" class="escondido"></p>
  <div id="qr" class="escondido"><div class="qr">{_svg_qr()}</div><p id="qr-texto"></p></div>
  <p><a id="site" class="site" href="/"></a></p>
</main>
<script>
(function () {{
  var T = {textos};
  var L = (navigator.language || "pt").toLowerCase().indexOf("pt") === 0 ? "pt" : "en";
  var t = T[L], ua = navigator.userAgent || "";
  var android = /Android/i.test(ua), iphone = /iPhone|iPad|iPod/i.test(ua);
  function texto(id, valor) {{ document.getElementById(id).textContent = valor; }}
  function mostrar(id) {{ document.getElementById(id).classList.remove("escondido"); }}
  texto("titulo", t.titulo); texto("loja", t.loja); texto("site", t.site);
  texto("qr-texto", t.qr);
  if (iphone) {{ location.replace("/"); return; }}
  fetch("/config-remoto.json", {{cache: "no-store"}})
    .then(function (r) {{ return r.json(); }})
    .catch(function () {{ return {{}}; }})
    .then(function (c) {{
      var naLoja = !!(c && c.funcionalidades && c.funcionalidades.app_android === true);
      if (android && naLoja) {{ location.replace("{URL_PLAY}"); return; }}
      if (naLoja) {{ mostrar("loja"); }} else {{ texto("aviso", t.breve); mostrar("aviso"); }}
      if (!android) {{ mostrar("qr"); }}
    }});
}})();
</script>
</body>
</html>
"""


def gerar(pasta: Path) -> Path:
    cfg = json.loads((RAIZ / "src" / "conf" / "config.json").read_text(encoding="utf-8"))
    destino = pasta / "app.html"
    destino.write_text(construir(cfg), encoding="utf-8")
    return destino
