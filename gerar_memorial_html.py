# -*- coding: utf-8 -*-
import re
import html
import argparse
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SRC = HERE / "mem_sub.txt"
DEFAULT_OUT = HERE / "memorial_solar.html"

NOME_EMPRESA = "inoWatts Engenharia"
SITE_EMPRESA = "www.inowattsengenharia.com.br"
ANUNCIO_EMPRESA = ("Na inoWatts Engenharia, desenvolvemos soluções inteligentes para otimizar "
                   "processos, reduzir custos e resolver desafios técnicos com inovação e eficiência. "
                   "Conheça nossos serviços e descubra como podemos agregar valor ao seu negócio.")
TITULO_DOC = "CADERNO DE ORIENTAÇÕES TÉCNICAS"
TITULO_MEMORIAL = "MEMORIAL DESCRITIVO"
TITULO_SOLAR = "ENERGIA SOLAR"
VERSAO_DOC = "Documento. Versão 01, 2019"

AUTORES = [
    ("Andreison de Castro", ["Técnico em Eletrônica", "Engenheiro Eletricista", "Mestre em Computação Aplicada"]),
    ("Cristian Borges", ["Técnico em Eletrônica", "Engenheiro Eletricista", "Pós Graduado em Segurança do Trabalho"]),
]

RE_H1 = re.compile(r"^(\d+)\.\s+(.+)$")
RE_H2 = re.compile(r"^(\d+\.\d+)\.?\s+(.+)$")
RE_H3 = re.compile(r"^(\d+\.\d+\.\d+)\.?\s+(.+)$")
RE_ITEM = re.compile(r"^(\d+)\)\s+(.+)$")
RE_INCISO = re.compile(r"^([IVX]+)\s+[–—-]\s+(.+)$")
RE_FOOTER = re.compile(r"^\s*\d+\s+Cap[íi]tulo\b", re.IGNORECASE)


def esc(txt):
    return html.escape(txt, quote=False)


def parse(src: Path):
    lines = src.read_text(encoding="utf-8").splitlines()
    body_start = 0
    for i, ln in enumerate(lines):
        if ln.strip().upper().startswith("1. GENERALIDADES"):
            body_start = i
            break

    toks = []
    p_buf = []
    last_li = None

    def flush_p():
        nonlocal p_buf
        if p_buf:
            toks.append(("p", "<br>".join(esc(x) for x in p_buf)))
            p_buf = []

    for raw in lines[body_start:]:
        ln = raw.rstrip()
        st = ln.strip()
        if not st or RE_FOOTER.match(st):
            flush_p()
            last_li = None
            continue
        m = RE_H1.match(st)
        if m:
            flush_p()
            toks.append(("h1", m.group(1), esc(m.group(2))))
            last_li = None
            continue
        m = RE_H3.match(st)
        if m:
            if re.search(r"\s\d+\s*$", m.group(2)):
                last_li = None
                continue
            if p_buf and m.group(2).rstrip().endswith((".", ")", ";", ":")):
                p_buf.append(ln)
                last_li = None
                continue
            flush_p()
            toks.append(("h3", m.group(1), esc(m.group(2))))
            last_li = None
            continue
        m = RE_H2.match(st)
        if m:
            if re.search(r"\s\d+\s*$", m.group(2)):
                last_li = None
                continue
            if p_buf and m.group(2).rstrip().endswith((".", ")", ";", ":")):
                p_buf.append(ln)
                last_li = None
                continue
            flush_p()
            toks.append(("h2", m.group(1), esc(m.group(2))))
            last_li = None
            continue
        m = RE_ITEM.match(st)
        if m:
            flush_p()
            toks.append(("item", m.group(1), esc(m.group(2))))
            last_li = ("item", m.group(1))
            continue
        m = RE_INCISO.match(st)
        if m:
            flush_p()
            toks.append(("inc", m.group(1), esc(m.group(2))))
            last_li = ("inc", m.group(1))
            continue
        if st.startswith("|"):
            flush_p()
            cells = [c.strip() for c in st.strip("|").split("|")]
            toks.append(("tbl", None, cells))
            last_li = None
            continue
        if raw[:1] in (" ", "\t") and last_li is not None:
            t, v, txt = toks[-1]
            toks[-1] = (t, v, txt + "<br>" + esc(ln))
            continue
        p_buf.append(ln)
        last_li = None
    flush_p()
    return toks


def solar_chapter(toks, only_solar=True):
    h1_idx = [i for i, t in enumerate(toks) if t[0] == "h1"]
    for j, i in enumerate(h1_idx):
        if re.search(r"FOTOVOLTAICO", toks[i][2], re.IGNORECASE):
            if not only_solar:
                return toks
            end = h1_idx[j + 1] if j + 1 < len(h1_idx) else len(toks)
            base = toks[i][1]
            out = []
            for t in toks[i:end]:
                kind = t[0]
                if kind == "h1":
                    out.append(("h1", "1", t[2]))
                elif kind in ("h2", "h3"):
                    num = t[1]
                    if base and num.startswith(base + "."):
                        num = num[len(base) + 1:]
                    out.append((kind, ("1." + num) if num else "1", t[2]))
                else:
                    out.append(t)
            return out
    return toks


def render(toks):
    rendered = []
    ol_open = None
    table_rows = []

    def flush_table():
        nonlocal table_rows
        if table_rows:
            head = table_rows[0]
            body = table_rows[1:]
            thead = "".join(f"<th>{c}</th>" for c in head)
            tbody = "".join(
                "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>"
                for row in body
            )
            rendered.append(f'<table class="dt"><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>')
            table_rows = []

    for tok in toks:
        kind = tok[0]
        if kind == "tbl":
            if ol_open:
                rendered.append("</ol>")
                ol_open = None
            table_rows.append(tok[2])
            continue
        if kind in ("item", "inc"):
            if ol_open != kind:
                if ol_open:
                    rendered.append("</ol>")
                rendered.append('<ol class="inc">' if kind == "inc" else "<ol>")
                ol_open = kind
            if kind == "inc":
                rendered.append(f'<li class="inciso" value="{tok[1]}">{tok[2]}</li>')
            else:
                rendered.append(f'<li value="{tok[1]}">{tok[2]}</li>')
        else:
            if ol_open:
                rendered.append("</ol>")
                ol_open = None
            if kind == "h1":
                rendered.append(f'<h1 id="cap-{tok[1]}">{tok[2]}</h1>')
            elif kind == "h2":
                rendered.append(f'<h2 id="sec-{tok[1].replace(".", "-")}">{tok[2]}</h2>')
            elif kind == "h3":
                rendered.append(f'<h3 id="sec-{tok[1].replace(".", "-")}">{tok[2]}</h3>')
            else:
                rendered.append(f"<p>{tok[1]}</p>")
        if kind != "tbl":
            flush_table()
    if ol_open:
        rendered.append("</ol>")
    flush_table()
    return "\n".join(rendered)


def build_toc(rendered_html):
    items = []
    for m in re.finditer(r'<h(\d) id="(cap|sec)-([^"]+)">([^<]*)</h\d>', rendered_html):
        level = int(m.group(1))
        blockid, num, title = m.group(3), m.group(3), m.group(4)
        cls = "toc-h1" if level == 1 else ("toc-h2" if level == 2 else "toc-h3")
        items.append(f'<a class="{cls}" href="#{blockid}"><span class="toc-num">{num}</span>{title}</a>')
    return "\n".join(items)


def capa_html():
    autores = "".join(
        f'<li><b>{esc(nome)}</b>'
        + "".join(f'<span class="perfil">{esc(p)}</span>' for p in titulos)
        + "</li>"
        for nome, titulos in AUTORES
    )
    ficha = f"""
    <section class="ficha">
      <h2>Engenheiros Responsáveis</h2>
      <ul class="autores">
        {autores}
      </ul>
      <div class="empresa">
        <div class="empresa-nome">{esc(NOME_EMPRESA)}</div>
        <div class="empresa-site">{esc(SITE_EMPRESA)}</div>
        <p>{esc(ANUNCIO_EMPRESA)}</p>
        <p>Saiba mais: https://inowattsengenharia.com.br</p>
      </div>
      <p class="direitos">Todos os direitos reservados para este modelo. Nenhuma parte desta publicação
      poderá ser reproduzida ou transmitida de qualquer modo ou por qualquer outro tipo de sistema de
      armazenamento e transmissão de informação, sem prévia autorização expressa da {esc(NOME_EMPRESA)}.</p>
      <p class="versao">{esc(VERSAO_DOC)}</p>
    </section>
    """
    capa = f"""
    <section class="cover">
      <div class="cover-inner">
        <div class="brand">{esc(NOME_EMPRESA)} &middot; Soluções em Engenharia</div>
        <svg class="sun-svg" viewBox="0 0 120 120" role="img" aria-label="Sol">
          <g fill="none" stroke="currentColor" stroke-width="3">
            <circle cx="60" cy="60" r="18"/>
            <g stroke-linecap="round">
              <line x1="60" y1="8"  x2="60" y2="20"/>
              <line x1="60" y1="100" x2="60" y2="112"/>
              <line x1="8"  y1="60"  x2="20" y2="60"/>
              <line x1="100" y1="60"  x2="112" y2="60"/>
              <line x1="23" y1="23" x2="32" y2="41"/>
              <line x1="88" y1="23" x2="97" y2="41"/>
              <line x1="23" y1="97" x2="32" y2="79"/>
              <line x1="88" y1="97" x2="97" y2="79"/>
              <line x1="9"  y1="36" x2="20" y2="44"/>
              <line x1="9"  y1="84" x2="20" y2="76"/>
              <line x1="111" y1="36" x2="100" y2="44"/>
              <line x1="111" y1="84" x2="100" y2="76"/>
            </g>
          </g>
        </svg>
        <div class="cover-kicker">{esc(TITULO_DOC)}</div>
        <h1 class="cover-title">MEMORIAL DESCRITIVO</h1>
        <div class="cover-sub">ENERGIA SOLAR</div>
        <div class="cover-rule"></div>
        <ul class="cover-meta">
          <li>Projeto fotovoltaico &mdash; conexão distribuída</li>
          <li>Norma Técnica CPFL nº 15303 &middot; REN ANEEL nº 1.000/2021</li>
        </ul>
      </div>
    </section>
    """
    return capa, ficha


def build_page(rendered, toc_items):
    capa, ficha = capa_html()
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{TITULO_MEMORIAL} &mdash; {TITULO_SOLAR}</title>
<style>
:root{{
  --bg:#07090d; --panel:#10161f; --line:#202a35;
  --gold:#e8b435; --gold2:#ffd97a; --text:#e9e7e0; --muted:#93a0ad;
}}
*{{margin:0;padding:0;box-sizing:border-box}}
html{{scroll-behavior:smooth}}
body{{
  background:var(--bg);
  background-image:radial-gradient(1100px 520px at 50% -8%, rgba(232,180,53,.10), transparent 60%);
  color:var(--text);
  font-family:"Segoe UI","Inter",system-ui,sans-serif;
  line-height:1.65;
}}
.wrap{{max-width:860px;margin:0 auto;padding:0 24px 90px}}
a{{color:var(--gold)}}

.topbar{{
  position:sticky;top:0;z-index:50;
  display:flex;align-items:center;justify-content:space-between;gap:16px;
  background:rgba(7,9,13,.86);backdrop-filter:blur(8px);
  border-bottom:1px solid var(--line);padding:12px 24px;
}}
.topbar .tb{{font-size:13px;letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}}
.topbar .tb b{{color:var(--gold)}}
.btn-pdf{{
  border:1px solid var(--gold);background:transparent;color:var(--gold);
  padding:10px 24px;border-radius:999px;font-weight:600;font-size:14px;
  cursor:pointer;letter-spacing:.08em;transition:.2s;
}}
.btn-pdf:hover{{background:var(--gold);color:#111}}

.cover{{
  min-height:88vh;display:flex;align-items:center;justify-content:center;text-align:center;
  padding:64px 24px;position:relative;overflow:hidden;
  background:radial-gradient(900px 420px at 50% 0%, rgba(232,180,53,.12), transparent 55%);
  border-bottom:1px solid var(--line);
}}
.cover-inner{{max-width:780px}}
.cover .brand{{font-size:12px;letter-spacing:.32em;text-transform:uppercase;color:var(--muted);margin-bottom:24px}}
.sun-svg{{width:110px;color:var(--gold);margin-bottom:26px;filter:drop-shadow(0 0 30px rgba(232,180,53,.35))}}
.cover-kicker{{font-size:13px;letter-spacing:.38em;text-transform:uppercase;color:var(--muted)}}
.cover-title{{
  font-family:Georgia,"Times New Roman",serif;
  font-size:clamp(42px,9vw,82px);font-weight:700;letter-spacing:.05em;
  margin:4px 0 0;color:var(--text);
}}
.cover-sub{{font-size:clamp(14px,2.2vw,19px);letter-spacing:.46em;text-transform:uppercase;color:var(--gold);margin-top:10px}}
.cover-rule{{width:130px;height:2px;background:linear-gradient(90deg,transparent,var(--gold),transparent);margin:26px auto}}
.cover-meta{{list-style:none;font-size:13.5px;color:var(--muted)}}
.cover-meta li{{margin:6px 0}}

.toc{{
  background:linear-gradient(180deg,var(--panel),rgba(0,0,0,0));
  border:1px solid var(--line);border-radius:18px;
  padding:34px 38px;margin:46px 0 10px;
}}
.toc h2{{font-size:12px;letter-spacing:.3em;text-transform:uppercase;color:var(--muted);margin-bottom:14px}}
.toc-content{{display:flex;flex-direction:column}}
.toc a{{display:flex;gap:14px;padding:8px 4px;border-bottom:1px dashed var(--line);color:var(--text);transition:.15s}}
.toc a:hover{{color:var(--gold);padding-left:10px}}
.toc .toc-num{{color:var(--gold);font-variant-numeric:tabular-nums;min-width:30px}}
.toc .toc-h2{{padding-left:14px;font-size:14px}}
.toc .toc-h3{{padding-left:44px;font-size:13px;border-bottom:none;color:var(--muted)}}
.toc .toc-h3 .toc-num{{min-width:38px}}
.toc .toc-h3:hover{{color:var(--gold)}}

.ficha{{
  display:block;border:1px solid var(--line);border-radius:18px;
  padding:36px 40px;margin:34px 0 14px;
  background:linear-gradient(180deg,var(--panel),rgba(0,0,0,0));
}}
.ficha h2{{font-size:12px;letter-spacing:.3em;text-transform:uppercase;color:var(--muted);margin-bottom:14px}}
.ficha .autores{{list-style:none}}
.ficha .autores li{{margin:12px 0}}
.ficha .autores b{{color:var(--gold)}}
.ficha .perfil{{display:block;font-size:13px;color:var(--muted)}}
.ficha .empresa{{margin-top:18px;font-size:13.5px;color:var(--muted)}}
.ficha .empresa-nome{{color:var(--gold);font-weight:600}}
.ficha .direitos{{margin-top:18px;font-size:12px;color:var(--muted)}}
.ficha .versao{{margin-top:14px;font-size:12px;color:var(--muted);text-align:right}}

main{{margin-top:46px}}
main h1{{
  font-family:Georgia,"Times New Roman",serif;
  font-size:clamp(24px,3.6vw,32px);letter-spacing:.02em;
  margin:52px 0 16px;padding-bottom:10px;border-bottom:1px solid var(--line);position:relative;
}}
main h1::after{{content:"";position:absolute;left:0;bottom:-1px;width:90px;height:2px;background:var(--gold)}}
main h2{{font-size:15.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--gold);margin:32px 0 8px}}
main h3{{font-size:14.5px;font-weight:700;color:var(--text);margin:26px 0 8px;letter-spacing:.04em;border-left:3px solid var(--gold);padding-left:10px}}
main p{{margin:10px 0;text-align:justify}}
ol{{margin:12px 0;list-style:none}}
ol li{{position:relative;padding:4px 0 4px 40px}}
ol li::before{{
  content:attr(value)")";
  position:absolute;left:0;color:var(--gold);font-variant-numeric:tabular-nums;
}}
ol.inc li{{padding-left:34px;font-style:italic;color:var(--muted)}}
ol.inc li::before{{content:attr(value);color:var(--gold);font-style:normal}}

table.dt{{width:100%;border-collapse:collapse;margin:14px 0 20px;font-size:13.5px}}
table.dt th,table.dt td{{border:1px solid var(--line);padding:7px 10px;text-align:left;vertical-align:top}}
table.dt thead th{{color:var(--gold);text-transform:uppercase;font-size:12px;letter-spacing:.06em;background:rgba(232,180,53,.06)}}
table.dt tbody tr:nth-child(even){{background:rgba(255,255,255,.025)}}
table.dt td:first-child{{font-weight:600;color:var(--gold);white-space:nowrap}}

footer{{margin-top:70px;padding-top:20px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);text-align:center;letter-spacing:.05em}}
footer a{{color:var(--muted)}}

@media print{{
  :root{{--bg:#ffffff;--panel:#f7f7f5;--line:#cfcfcb;--gold:#7a6416;--text:#141414;--muted:#444}}
  *{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
  body{{background:#fff;background-image:none;line-height:1.45}}
  .topbar,.no-print{{display:none!important}}
  .cover{{min-height:0;background:#fff;border-bottom:1px solid #ccc}}
  .cover-title{{font-size:42px;color:#111}}
  .cover-sub{{color:#7a6416}}
  .cover-rule{{background:linear-gradient(90deg,transparent,#8a6d1d,transparent)}}
  .sun-svg{{filter:none;width:80px}}
  .toc,.ficha{{border-color:#ccc;background:#fff;border-radius:8px}}
  .toc a{{border-color:#e0e0e0;color:#222}}
  main h1{{break-before:page;page-break-before:always}}
  main h1[id="cap-1"]{{break-before:auto;page-break-before:auto}}
  ol li::before{{color:#7a6416}}
  table.dt th,table.dt td{{border-color:#ccc;background:#fff;color:#222}}
  table.dt thead th{{color:#7a6416;background:#f3efdf}}
  table.dt td:first-child{{color:#3a3a3a;font-weight:600}}
  h3,a{{color:#3a3a3a}}
}}
@page{{size:A4;margin:16mm 14mm}}
</style>
</head>
<body>
<div class="topbar">
  <div class="tb">Memorial Descritivo <b>&middot; Energia Solar</b></div>
  <button class="btn-pdf" onclick="window.print()">Gerar PDF</button>
</div>
{capa}
<div class="wrap">
  <section class="toc">
    <h2>Tópicos deste memorial</h2>
    <div class="toc-content">
    {toc_items}
    </div>
  </section>
  {ficha}
  <main>
  {rendered}
  </main>
  <footer>
    &copy; {esc(NOME_EMPRESA)} &bullet; {esc(SITE_EMPRESA)} &middot; {esc(VERSAO_DOC)}
  </footer>
</div>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Gera o memorial de energia solar em HTML com tema solar.")
    ap.add_argument("--input", default=str(DEFAULT_SRC), help="arquivo .txt do memorial")
    ap.add_argument("--output", default=str(DEFAULT_OUT), help="arquivo .html de saída")
    ap.add_argument("--tudo", action="store_true", help="inclui todos os capítulos do memorial")
    args = ap.parse_args()

    src = Path(args.input)
    fn = args.output if args.output else str(DEFAULT_OUT)
    toks = solar_chapter(parse(src), only_solar=not args.tudo)
    rendered = render(toks)
    toc_items = build_toc(rendered)
    page = build_page(rendered, toc_items)
    Path(fn).write_text(page, encoding="utf-8")
    print(f"OK: {fn}")


if __name__ == "__main__":
    main()