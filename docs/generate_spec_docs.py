#!/usr/bin/env python3
"""Gera documentação HTML (PT, enxuta) a partir dos CHANGES arquivados.

Fonte: `openspec/changes/archive/<change>/` (8 changes). Cada página é direta ao
ponto, com duas seções:
  • O que foi feito   -> seção "Scope" do proposal.md
  • Decisões técnicas -> design.md, filtrando seções de processo
                         (arquivos a criar, estratégia de testes, migration, …)

Um change pode reunir mais de uma capability (ex.: bootstrap-api =
api-foundation + database); elas aparecem como chips no cabeçalho. Os endpoints
são coletados dos specs do próprio change.

Saída:
  docs/specs/index.html              -> índice (cards por fase)
  docs/specs/view/<N>-<change>.html  -> uma página por change, numerada
  docs/specs/assets/styles.css|app.js

Uso:  python docs/generate_spec_docs.py
"""
from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "openspec" / "changes" / "archive"
OUT_DIR = ROOT / "docs" / "specs"
VIEW_DIR = OUT_DIR / "view"
ASSETS_DIR = OUT_DIR / "assets"

# 8 changes, em ordem cronológica de desenvolvimento (define numeração e navegação).
CHANGES = [
    {"id": "bootstrap-api", "title": "Bootstrap da API", "icon": "🚀", "phase": "Fundação",
     "hue": 244, "caps": ["api-foundation", "database"],
     "tagline": "Esqueleto FastAPI: app, PostgreSQL, Alembic, health checks e CORS."},
    {"id": "models-base", "title": "Modelos Base", "icon": "🧩", "phase": "Fundação",
     "hue": 269, "caps": ["data-model"],
     "tagline": "As 15 entidades do diagrama ER em SQLAlchemy, migration inicial e seeds."},
    {"id": "auth-jwt", "title": "Autenticação JWT", "icon": "🔐", "phase": "Fundação",
     "hue": 38, "caps": ["auth"],
     "tagline": "Login por email/senha com JWT, identidade e RBAC por papel."},
    {"id": "crud-usuarios", "title": "CRUD de Usuários e Cargos", "icon": "👥", "phase": "Fundação",
     "hue": 217, "caps": ["usuarios", "cargos"],
     "tagline": "Cadastro de colaboradores e cargos, com CPF, senha e soft delete."},
    {"id": "crud-empresas", "title": "CRUD de Empresas", "icon": "🏢", "phase": "Fundação",
     "hue": 152, "caps": ["empresas", "servicos"],
     "tagline": "Cadastro de contratantes, validação de CNPJ e vínculo com serviços."},
    {"id": "crud-propostas", "title": "CRUD de Propostas", "icon": "📄", "phase": "Núcleo do negócio",
     "hue": 25, "caps": ["propostas"],
     "tagline": "Propostas comerciais com máquina de estados de status."},
    {"id": "crud-contratos", "title": "CRUD de Contratos", "icon": "📝", "phase": "Núcleo do negócio",
     "hue": 345, "caps": ["contratos"],
     "tagline": "Contrato gerado ao aprovar proposta; prazo, recorrência e encerramento."},
    {"id": "documentos", "title": "Documentos", "icon": "📎", "phase": "Núcleo do negócio",
     "hue": 291, "caps": ["documentos"],
     "tagline": "Upload e validação de documentos da empresa (staff)."},
]
NUM = {c["id"]: i + 1 for i, c in enumerate(CHANGES)}
TOTAL = len(CHANGES)
PHASES = ["Fundação", "Núcleo do negócio"]

CAP_META = {
    "api-foundation": ("Fundação da API", "🚀"), "database": ("Banco de Dados", "🗄️"),
    "data-model": ("Modelo de Dados", "🧩"), "auth": ("Autenticação & Autorização", "🔐"),
    "usuarios": ("Usuários", "👥"), "cargos": ("Cargos", "🎖️"),
    "empresas": ("Empresas", "🏢"), "servicos": ("Serviços", "🧰"),
    "propostas": ("Propostas", "📄"), "contratos": ("Contratos", "📝"),
    "documentos": ("Documentos", "📎"),
}

# Seções do design que são processo/implementação (não "decisões") — omitidas.
DESIGN_OMIT = ["arquivos a criar", "arquivos a criar/alterar", "estratégia de testes",
               "estrategia de testes", "migration", "env.example", "estrutura de pastas"]


def fname(cid: str) -> str:
    return f"{NUM[cid]}-{cid}.html"


# --------------------------------------------------------------------------- #
# Realce inline (endpoints, status HTTP, códigos de erro, env vars, code spans)
# --------------------------------------------------------------------------- #
STATUS = {"200", "201", "202", "204", "301", "302", "304", "400", "401",
          "403", "404", "405", "409", "415", "422", "429", "500", "502", "503"}
ENV_VARS = {"JWT_SECRET", "JWT_ALGORITHM", "JWT_EXPIRE_MINUTES", "ALLOWED_ORIGINS",
            "DATABASE_URL", "ADMIN_EMAIL", "ADMIN_PASSWORD"}

EP_RE = re.compile(r"\b(GET|POST|PATCH|PUT|DELETE|OPTIONS)\s+(/[A-Za-z0-9_/{}\-]*)")
EP_FULL_RE = re.compile(r"^(GET|POST|PATCH|PUT|DELETE|OPTIONS)\s+(/[A-Za-z0-9_/{}\-]*)$")
STATUS_RE = re.compile(r"\b([1-5][0-9]{2})\b")
TOKEN_RE = re.compile(r"\b([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+)\b")


def _ep_badge(method: str, path: str) -> str:
    return (f'<span class="ep ep-{method.lower()}">'
            f'<span class="ep-m">{method}</span>{html.escape(path)}</span>')


def _token_badge(tok: str) -> str:
    return f'<span class="tok tok-{"env" if tok in ENV_VARS else "code"}">{tok}</span>'


def _status_badge(code: str) -> str:
    cls = "s2" if code[0] == "2" else ("s3" if code[0] == "3" else
                                       ("s4" if code[0] == "4" else "s5"))
    return f'<span class="status {cls}">{code}</span>'


def _render_code(inner: str) -> str:
    m = EP_FULL_RE.match(inner.strip())
    if m:
        return _ep_badge(m.group(1), m.group(2))
    if inner in STATUS:
        return _status_badge(inner)
    if TOKEN_RE.fullmatch(inner):
        return _token_badge(inner)
    return f"<code>{html.escape(inner)}</code>"


def _render_plain(escaped: str) -> str:
    escaped = EP_RE.sub(lambda m: _ep_badge(m.group(1), m.group(2)), escaped)
    escaped = STATUS_RE.sub(
        lambda m: _status_badge(m.group(1)) if m.group(1) in STATUS else m.group(0), escaped)
    escaped = TOKEN_RE.sub(lambda m: _token_badge(m.group(1)), escaped)
    return escaped


def enrich(text: str) -> str:
    out = []
    for part in re.split(r"(`[^`]+`)", text):
        if part.startswith("`") and part.endswith("`"):
            out.append(_render_code(part[1:-1]))
        else:
            out.append(_render_plain(html.escape(part)))
    return "".join(out)


def md_inline(text: str) -> str:
    out = []
    for part in re.split(r"(\*\*[^*]+\*\*)", text):
        if part.startswith("**") and part.endswith("**"):
            out.append("<strong>" + enrich(part[2:-2]) + "</strong>")
        else:
            out.append(enrich(part))
    return "".join(out)


# --------------------------------------------------------------------------- #
# Mini-conversor de Markdown
# --------------------------------------------------------------------------- #
LIST_RE = re.compile(r"^(\s*)[-*]\s+(.*)")
HEAD_RE = re.compile(r"^(#{2,5})\s+(.*)")


def _render_list(list_lines):
    items = []
    for ln in list_lines:
        m = LIST_RE.match(ln)
        if m:
            items.append((len(m.group(1)), m.group(2).strip()))
        elif items:
            items[-1] = (items[-1][0], items[-1][1] + " " + ln.strip())
    base = min((it[0] for it in items), default=0)
    lis = []
    for indent, text in items:
        sub = " md-li-sub" if indent > base else ""
        lis.append(f'<li class="{sub.strip()}">{md_inline(text)}</li>')
    return f'<ul class="md-ul">{"".join(lis)}</ul>'


def _render_table(rows):
    def cells(row):
        return [c.strip() for c in row.strip().strip("|").split("|")]
    th = "".join(f"<th>{md_inline(c)}</th>" for c in cells(rows[0]))
    body = "".join("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in cells(r)) + "</tr>"
                   for r in rows[1:])
    return f'<table class="md-table"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def md_to_html(md: str) -> str:
    lines = md.split("\n")
    n = len(lines)
    parts, para = [], []
    i = 0

    def flush():
        if para:
            parts.append("<p>" + md_inline(" ".join(para)) + "</p>")
            para.clear()

    while i < n:
        line = lines[i]
        s = line.strip()
        if s.startswith("```"):
            flush()
            buf = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            parts.append(f'<pre class="md-pre"><code>{html.escape(chr(10).join(buf))}</code></pre>')
            continue
        if s.startswith("|") and i + 1 < n and "---" in lines[i + 1] and lines[i + 1].strip().startswith(("|", ":", "-")):
            flush()
            rows = [s]
            i += 2
            while i < n and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            parts.append(_render_table(rows))
            continue
        if not s:
            flush()
            i += 1
            continue
        m = HEAD_RE.match(s)
        if m:
            flush()
            lvl = len(m.group(1))
            tag = {2: "h3", 3: "h4", 4: "h5", 5: "h6"}[lvl]
            parts.append(f'<{tag} class="md-h{lvl}">{md_inline(m.group(2))}</{tag}>')
            i += 1
            continue
        if s.startswith(">"):
            flush()
            q = []
            while i < n and lines[i].strip().startswith(">"):
                q.append(lines[i].strip().lstrip(">").strip())
                i += 1
            parts.append(f'<blockquote class="md-quote">{md_inline(" ".join(q))}</blockquote>')
            continue
        if LIST_RE.match(line):
            flush()
            block = []
            while i < n and (LIST_RE.match(lines[i]) or (lines[i].startswith("  ") and lines[i].strip() and block)):
                block.append(lines[i])
                i += 1
            parts.append(_render_list(block))
            continue
        para.append(s)
        i += 1
    flush()
    return "".join(parts)


# --------------------------------------------------------------------------- #
# Parsers de proposal/design
# --------------------------------------------------------------------------- #
def split_sections(md: str):
    sections, order, cur, buf = {}, [], None, []
    for line in md.split("\n"):
        m = re.match(r"^##\s+(.*)", line)
        if m and not line.startswith("###"):
            if cur is not None:
                sections[cur] = "\n".join(buf).strip()
            cur = m.group(1).strip()
            order.append(cur)
            buf = []
        elif line.startswith("# ") and not line.startswith("## "):
            continue
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        sections[cur] = "\n".join(buf).strip()
    return sections, order


def section(sections, name):
    for k, v in sections.items():
        if k.strip().lower() == name:
            return v
    return ""


def first_paragraph(md: str) -> str:
    for block in re.split(r"\n\s*\n", md.strip()):
        if block.strip():
            return block.strip()
    return ""


def render_decisions(design_md: str):
    """Renderiza só as seções de decisão do design (omite processo/implementação)."""
    sections, order = split_sections(design_md)
    kept = []
    for title in order:
        low = title.lower()
        if any(o in low for o in DESIGN_OMIT):
            continue
        kept.append(f"## {title}\n\n{sections[title]}")
    md = "\n\n".join(kept)
    n_dec = len(re.findall(r"(?m)^###\s", md))
    return md_to_html(md), n_dec


def collect_endpoints(text: str):
    seen, eps = set(), []
    for m in EP_RE.finditer(text):
        key = f"{m.group(1)} {m.group(2)}"
        if key not in seen:
            seen.add(key)
            eps.append((m.group(1), m.group(2)))
    return eps


def count_tasks(md: str):
    done = len(re.findall(r"-\s+\[[xX]\]", md))
    todo = len(re.findall(r"-\s+\[ \]", md))
    return done, done + todo


# --------------------------------------------------------------------------- #
# Componentes HTML
# --------------------------------------------------------------------------- #
def head(title: str, hue: int, prefix: str) -> str:
    return (
        "<!doctype html><html lang=\"pt-BR\" data-theme=\"light\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{html.escape(title)} · Climbe API Specs</title>\n"
        "<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">\n"
        "<link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>\n"
        "<link href=\"https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&"
        "family=JetBrains+Mono:wght@500;600&display=swap\" rel=\"stylesheet\">\n"
        f"<link rel=\"stylesheet\" href=\"{prefix}assets/styles.css\">\n"
        f"<style>:root{{--hue:{hue}}}</style>\n</head>\n"
    )


def topbar(prefix: str, active_home: bool) -> str:
    home_cls = " current" if active_home else ""
    return (
        "<header class=\"topbar\">"
        f"<a class=\"brand\" href=\"{prefix}index.html\">"
        "<span class=\"brand-mark\">▲</span>"
        "<span class=\"brand-txt\">Climbe API <em>Specs</em></span></a>"
        "<nav class=\"topnav\">"
        f"<a href=\"{prefix}index.html\" class=\"topnav-link{home_cls}\">Changes</a>"
        "<button class=\"theme-btn\" onclick=\"toggleTheme()\" aria-label=\"Alternar tema\" title=\"Tema claro/escuro\">"
        "<span class=\"theme-ico theme-sun\">☀</span><span class=\"theme-ico theme-moon\">☾</span>"
        "</button></nav></header>"
    )


def navcard(cid, direction):
    if not cid:
        return '<span class="navcard navcard-empty"></span>'
    c = next(x for x in CHANGES if x["id"] == cid)
    label = "Anterior" if direction == "prev" else "Próxima"
    arrow = "←" if direction == "prev" else "→"
    return (f'<a class="navcard navcard-{direction}" href="{fname(cid)}">'
            f'<span class="navcard-dir">{arrow} {label}</span>'
            f'<span class="navcard-name"><span class="navcard-seq">{NUM[cid]:02d}</span>'
            f'<span class="navcard-ico">{c["icon"]}</span>{html.escape(c["title"])}</span></a>')


def doc_section(sec_id, label, inner):
    return (f'<section class="doc-section" id="{sec_id}">'
            f'<div class="section-label"><span class="dot"></span>{html.escape(label)}</div>'
            f'<div class="doc-card md-body">{inner}</div></section>')


def build_change_page(change: dict):
    cid = change["id"]
    num = NUM[cid]
    base = ARCHIVE / cid
    sections, _ = split_sections((base / "proposal.md").read_text(encoding="utf-8"))
    intent = section(sections, "intent")
    scope = section(sections, "scope")
    decisions_html, n_dec = render_decisions((base / "design.md").read_text(encoding="utf-8"))
    t_done, t_total = count_tasks((base / "tasks.md").read_text(encoding="utf-8"))

    # endpoints dos specs do change
    spec_text = ""
    for cap in change["caps"]:
        p = base / "specs" / cap / "spec.md"
        if p.exists():
            spec_text += "\n" + p.read_text(encoding="utf-8")
    eps = collect_endpoints(spec_text)
    ep_chips = "".join(_ep_badge(m, p) for m, p in eps)
    ep_block = (f'<div class="ep-strip"><span class="ep-strip-label">Endpoints</span>'
                f'<div class="ep-list">{ep_chips}</div></div>') if eps else ""

    cap_chips = "".join(
        f'<span class="cap-chip"><span class="cap-chip-ico">{CAP_META[c][1]}</span>{html.escape(CAP_META[c][0])}</span>'
        for c in change["caps"])

    pos = [c["id"] for c in CHANGES].index(cid)
    prev_id = CHANGES[pos - 1]["id"] if pos > 0 else None
    next_id = CHANGES[pos + 1]["id"] if pos < TOTAL - 1 else None

    body = (
        f'{topbar("../", False)}'
        '<main class="page narrow"><div class="hero">'
        '<a class="crumb" href="../index.html">Changes</a>'
        '<div class="hero-top">'
        f'<div class="hero-ico"><span class="hero-ico-num">{num:02d}</span>{change["icon"]}</div>'
        '<div class="hero-meta"><div class="hero-kicker">'
        f'<span class="hero-seq">{num:02d} <span class="hero-seq-tot">/ {TOTAL}</span></span>'
        f'<span class="phase-tag">{html.escape(change["phase"])}</span>'
        f'<code class="slug">{cid}</code></div>'
        f'<h1 class="hero-title">{html.escape(change["title"])}</h1>'
        f'<p class="hero-tagline">{md_inline(first_paragraph(intent))}</p>'
        f'<div class="cap-chips">{cap_chips}</div>'
        '</div></div>'
        '<div class="hero-stats">'
        f'<div class="stat"><span class="stat-n">{len(eps)}</span><span class="stat-l">endpoints</span></div>'
        f'<div class="stat"><span class="stat-n">{n_dec}</span><span class="stat-l">decisões</span></div>'
        f'<div class="stat"><span class="stat-n">{t_done}/{t_total}</span><span class="stat-l">tarefas</span></div>'
        '</div>'
        f'{ep_block}</div>'
        f'{doc_section("feito", "O que foi feito", md_to_html(scope))}'
        f'{doc_section("decisoes", "Decisões técnicas", decisions_html)}'
        f'<nav class="pager">{navcard(prev_id, "prev")}{navcard(next_id, "next")}</nav>'
        '</main>'
        f'<footer class="foot">Change {num:02d} de {TOTAL} · '
        f'<code>openspec/changes/archive/{cid}/</code></footer>'
        '<script src="../assets/app.js"></script>'
    )
    page = head(change["title"], change["hue"], "../") + "<body>" + body + "</body></html>"
    return page, {"n_ep": len(eps), "n_dec": n_dec, "t_done": t_done, "t_total": t_total}


def build_index(stats: dict) -> str:
    groups = []
    for phase in PHASES:
        chs = [c for c in CHANGES if c["phase"] == phase]
        cards = []
        for c in chs:
            cid, num, st = c["id"], NUM[c["id"]], stats[c["id"]]
            caps_txt = " ".join(CAP_META[x][0] for x in c["caps"])
            search = html.escape(f'{num} {c["title"]} {cid} {c["phase"]} {c["tagline"]} {caps_txt}'.lower(), quote=True)
            cap_chips = "".join(
                f'<span class="cap-chip mini"><span class="cap-chip-ico">{CAP_META[x][1]}</span>{html.escape(CAP_META[x][0])}</span>'
                for x in c["caps"])
            cards.append(
                f'<a class="card" href="view/{fname(cid)}" data-card data-search="{search}" style="--hue:{c["hue"]}">'
                f'<div class="card-top"><span class="card-ico">{c["icon"]}</span>'
                f'<span class="card-num">{num:02d}<span class="card-num-tot">/{TOTAL}</span></span></div>'
                f'<h3 class="card-title">{html.escape(c["title"])}</h3>'
                f'<code class="card-slug">{cid}</code>'
                f'<p class="card-desc">{html.escape(c["tagline"])}</p>'
                f'<div class="cap-chips">{cap_chips}</div>'
                '<div class="card-foot">'
                f'<span class="chip"><b>{st["n_ep"]}</b> endpoints</span>'
                f'<span class="chip"><b>{st["n_dec"]}</b> decisões</span>'
                '<span class="card-go">Ver →</span></div></a>')
        groups.append(
            f'<section class="group" data-group><div class="group-head"><h2>{html.escape(phase)}</h2>'
            f'<span class="group-count">{len(chs)} changes</span></div>'
            f'<div class="grid">{"".join(cards)}</div></section>')

    body = (
        f'{topbar("", True)}'
        '<main class="page"><div class="index-hero">'
        '<span class="index-kicker">▲ Documentação de especificações</span>'
        '<h1>Climbe API <span class="grad">Specifications</span></h1>'
        '<p class="index-sub">Documentação gerada a partir dos <b>changes arquivados</b> do OpenSpec. '
        'Cada página é direta ao ponto: <b>o que foi feito</b> e as <b>decisões técnicas</b> tomadas. '
        'As páginas estão numeradas na ordem de desenvolvimento.</p>'
        '<div class="search-wrap"><span class="search-ico">⌕</span>'
        '<input id="search" type="search" placeholder="Filtrar changes…" autocomplete="off"></div>'
        '</div>'
        f'{"".join(groups)}</main>'
        '<footer class="foot">Gerado a partir de <code>openspec/changes/archive/</code> · Climbe API</footer>'
        '<script src="assets/app.js"></script>'
    )
    return head("Especificações", 244, "") + "<body class=\"is-index\">" + body + "</body></html>"


def main():
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "styles.css").write_text(STYLES, encoding="utf-8")
    (ASSETS_DIR / "app.js").write_text(APP_JS, encoding="utf-8")

    for f in OUT_DIR.glob("*.html"):
        f.unlink()
    if VIEW_DIR.exists():
        shutil.rmtree(VIEW_DIR)
    VIEW_DIR.mkdir(parents=True, exist_ok=True)

    stats = {}
    for change in CHANGES:
        page, st = build_change_page(change)
        (VIEW_DIR / fname(change["id"])).write_text(page, encoding="utf-8")
        stats[change["id"]] = st

    (OUT_DIR / "index.html").write_text(build_index(stats), encoding="utf-8")
    print(f"OK: index + {TOTAL} changes em {OUT_DIR}")


# --------------------------------------------------------------------------- #
# Assets (CSS / JS)
# --------------------------------------------------------------------------- #
STYLES = r"""
*,*::before,*::after{box-sizing:border-box}
:root{
  --hue:244;
  --bg:#f5f6fb; --bg-2:#eef0f8; --surface:#ffffff; --surface-2:#fbfcff;
  --text:#0e1525; --text-2:#475569; --muted:#8a94aa; --border:#e7eaf4;
  --ring:rgba(99,102,241,.35);
  --accent:hsl(var(--hue) 78% 55%); --accent-2:hsl(calc(var(--hue) + 26) 80% 60%);
  --accent-soft:hsl(var(--hue) 80% 96%);
  --code-bg:#eef1f8; --code-tx:#39415a; --when:#d97706; --when-bg:#fdf1dd;
  --shadow:0 1px 2px rgba(15,23,42,.05), 0 10px 30px -16px rgba(15,23,42,.22);
  --shadow-lg:0 30px 70px -32px rgba(15,23,42,.40);
  --radius:18px;
}
[data-theme="dark"]{
  --bg:#080d1c; --bg-2:#0b1226; --surface:#101a33; --surface-2:#0d162e;
  --text:#e9edf9; --text-2:#a9b3cd; --muted:#69748f; --border:#1e2b4c;
  --accent-soft:hsl(var(--hue) 60% 16%);
  --code-bg:#0d172f; --code-tx:#c7d0e6; --when:#f1b04c; --when-bg:#3a2a12;
  --shadow:0 1px 2px rgba(0,0,0,.4), 0 16px 40px -22px rgba(0,0,0,.7);
  --shadow-lg:0 40px 90px -40px rgba(0,0,0,.8);
}
html{scroll-behavior:smooth; scroll-padding-top:84px}
body{margin:0; font-family:'Inter',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  background:
    radial-gradient(1200px 600px at 100% -10%, hsl(var(--hue) 70% 92% / .55), transparent 60%),
    radial-gradient(1000px 600px at -10% 0%, hsl(calc(var(--hue) + 40) 70% 92% / .45), transparent 55%),
    var(--bg);
  color:var(--text); line-height:1.6; -webkit-font-smoothing:antialiased}
[data-theme="dark"] body{background:
    radial-gradient(1200px 600px at 100% -10%, hsl(var(--hue) 60% 22% / .40), transparent 60%),
    radial-gradient(1000px 600px at -10% 0%, hsl(calc(var(--hue) + 40) 60% 20% / .35), transparent 55%),
    var(--bg)}
code{font-family:'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,monospace;
  background:var(--code-bg); color:var(--code-tx); padding:.12em .42em; border-radius:7px; font-size:.86em; font-weight:600}
a{color:inherit; text-decoration:none}

.topbar{position:sticky; top:0; z-index:50; display:flex; align-items:center; justify-content:space-between;
  gap:16px; padding:13px 22px; background:hsl(0 0% 100% / .72); border-bottom:1px solid var(--border);
  backdrop-filter:saturate(180%) blur(14px); -webkit-backdrop-filter:saturate(180%) blur(14px)}
[data-theme="dark"] .topbar{background:hsl(222 40% 9% / .72)}
.brand{display:flex; align-items:center; gap:10px; font-weight:800; letter-spacing:-.02em}
.brand-mark{display:grid; place-items:center; width:30px; height:30px; border-radius:9px; color:#fff;
  background:linear-gradient(135deg,var(--accent),var(--accent-2)); box-shadow:0 6px 16px -6px var(--accent); font-size:14px}
.brand-txt em{font-style:normal; color:var(--accent); font-weight:700}
.topnav{display:flex; align-items:center; gap:8px}
.topnav-link{padding:7px 13px; border-radius:9px; font-weight:600; color:var(--text-2); font-size:14px}
.topnav-link:hover{background:var(--bg-2); color:var(--text)}
.topnav-link.current{color:var(--accent); background:var(--accent-soft)}
.theme-btn{cursor:pointer; width:38px; height:38px; border-radius:10px; border:1px solid var(--border);
  background:var(--surface); display:grid; place-items:center; color:var(--text); font-size:16px}
.theme-btn:hover{border-color:var(--accent)}
.theme-moon{display:none}
[data-theme="dark"] .theme-sun{display:none}
[data-theme="dark"] .theme-moon{display:block}

.page{max-width:1120px; margin:0 auto; padding:34px 22px 60px}
.page.narrow{max-width:880px}

.hero-seq{font-family:'JetBrains Mono',monospace; font-weight:700; font-size:12.5px; color:var(--accent);
  background:var(--accent-soft); border:1px solid hsl(var(--hue) 70% 86%); padding:3px 11px; border-radius:999px}
[data-theme="dark"] .hero-seq{border-color:hsl(var(--hue) 40% 32%)}
.hero-seq-tot{opacity:.6; font-weight:600}
.crumb{font-size:13px; color:var(--muted); font-weight:600}
.crumb::before{content:"← "}
.crumb:hover{color:var(--accent)}
.hero{margin-top:14px; padding:30px; border-radius:var(--radius);
  background:linear-gradient(180deg,var(--surface),var(--surface-2)); border:1px solid var(--border);
  box-shadow:var(--shadow); position:relative; overflow:hidden}
.hero::after{content:""; position:absolute; inset:0 0 auto auto; width:340px; height:340px;
  background:radial-gradient(circle at 70% 30%, hsl(var(--hue) 85% 60% / .18), transparent 65%); pointer-events:none}
.hero-top{display:flex; gap:20px; align-items:flex-start; position:relative}
.hero-ico{position:relative; flex:none; width:66px; height:66px; border-radius:17px; display:grid; place-items:center; font-size:32px;
  background:linear-gradient(135deg, hsl(var(--hue) 85% 96%), hsl(var(--hue) 80% 90%));
  border:1px solid hsl(var(--hue) 70% 84%); box-shadow:0 10px 24px -12px hsl(var(--hue) 80% 50% / .6)}
[data-theme="dark"] .hero-ico{background:linear-gradient(135deg, hsl(var(--hue) 50% 20%), hsl(var(--hue) 45% 14%)); border-color:hsl(var(--hue) 45% 30%)}
.hero-ico-num{position:absolute; top:-9px; left:-9px; min-width:26px; height:26px; padding:0 6px; display:grid; place-items:center;
  border-radius:9px; font-family:'JetBrains Mono',monospace; font-size:12.5px; font-weight:700; color:#fff;
  background:linear-gradient(135deg,var(--accent),var(--accent-2)); box-shadow:0 6px 14px -5px var(--accent); border:2px solid var(--surface)}
.hero-kicker{display:flex; align-items:center; gap:10px; margin-bottom:9px; flex-wrap:wrap}
.phase-tag{font-size:12px; font-weight:700; color:var(--accent); background:var(--accent-soft);
  border:1px solid hsl(var(--hue) 70% 86%); padding:3px 10px; border-radius:999px}
[data-theme="dark"] .phase-tag{border-color:hsl(var(--hue) 40% 30%)}
.slug{font-size:12px}
.hero-title{margin:0; font-size:33px; line-height:1.12; letter-spacing:-.03em; font-weight:800}
.hero-tagline{margin:12px 0 0; color:var(--text-2); font-size:16px; max-width:66ch}
.cap-chips{display:flex; flex-wrap:wrap; gap:8px; margin-top:15px}
.cap-chip{display:inline-flex; align-items:center; gap:7px; font-size:13px; font-weight:600; color:var(--text);
  background:var(--bg-2); border:1px solid var(--border); padding:5px 11px; border-radius:999px}
.cap-chip.mini{font-size:12px; padding:3px 9px; background:var(--surface-2)}
.cap-chip-ico{font-size:14px}
.hero-stats{display:flex; gap:30px; margin-top:24px; position:relative; flex-wrap:wrap}
.stat{display:flex; flex-direction:column}
.stat-n{font-size:25px; font-weight:800; letter-spacing:-.02em; line-height:1}
.stat-l{font-size:12px; color:var(--muted); font-weight:600; text-transform:uppercase; letter-spacing:.05em; margin-top:5px}
.ep-strip{display:flex; gap:12px; align-items:flex-start; margin-top:22px; padding-top:20px; border-top:1px dashed var(--border); position:relative; flex-wrap:wrap}
.ep-strip-label{font-size:12px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; padding-top:5px}
.ep-list{display:flex; flex-wrap:wrap; gap:8px}

.doc-section{margin-top:34px}
.section-label{display:flex; align-items:center; gap:9px; font-size:13px; font-weight:700; text-transform:uppercase;
  letter-spacing:.06em; color:var(--muted); margin-bottom:16px}
.section-label .dot{width:8px; height:8px; border-radius:50%; background:var(--accent)}
.doc-card{background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); padding:24px 28px; box-shadow:var(--shadow)}

/* inline badges */
.ep{display:inline-flex; align-items:center; gap:7px; font-family:'JetBrains Mono',monospace; font-size:12.5px;
  font-weight:600; background:var(--surface); border:1px solid var(--border); border-radius:8px; padding:2px 9px 2px 2px;
  color:var(--text); white-space:nowrap; vertical-align:middle}
.ep-m{font-size:10.5px; font-weight:700; color:#fff; padding:3px 7px; border-radius:6px; letter-spacing:.03em}
.ep-get .ep-m{background:#0ea5e9} .ep-post .ep-m{background:#22c55e}
.ep-patch .ep-m,.ep-put .ep-m{background:#f59e0b} .ep-delete .ep-m{background:#ef4444} .ep-options .ep-m{background:#8b5cf6}
.ep-get{border-color:#bae6fd} .ep-post{border-color:#bbf7d0} .ep-patch,.ep-put{border-color:#fde6b0} .ep-delete{border-color:#fecaca}
[data-theme="dark"] .ep{background:#0c1730; border-color:#1f2c4d}
.status{display:inline-block; font-family:'JetBrains Mono',monospace; font-weight:700; font-size:12px; padding:1px 8px; border-radius:6px; vertical-align:middle}
.status.s2{color:#067a52; background:#d7f5e8} .status.s3{color:#1d63c9; background:#dde9ff}
.status.s4{color:#b45309; background:#fdeccb} .status.s5{color:#c81e1e; background:#fcdcdc}
[data-theme="dark"] .status.s2{color:#5fe3b0; background:#0d3a2c} [data-theme="dark"] .status.s3{color:#8fb3ff; background:#13224a}
[data-theme="dark"] .status.s4{color:#facc6b; background:#3a2a10} [data-theme="dark"] .status.s5{color:#ff9a9a; background:#3d1414}
.tok{font-family:'JetBrains Mono',monospace; font-size:12px; font-weight:600; padding:1px 7px; border-radius:6px; vertical-align:middle}
.tok-code{color:#b4257a; background:#fce7f3} .tok-env{color:#5b3bc4; background:#ece8fd}
[data-theme="dark"] .tok-code{color:#f6a6d5; background:#3a1230} [data-theme="dark"] .tok-env{color:#c3b3ff; background:#241a4d}

/* markdown body */
.md-body{font-size:14.5px}
.md-body>:first-child{margin-top:0}
.md-h2{font-size:18px; font-weight:780; margin:26px 0 8px; letter-spacing:-.01em; padding-bottom:8px; border-bottom:1px solid var(--border)}
.md-h3{font-size:15.5px; font-weight:700; margin:20px 0 6px}
.md-h4,.md-h5{font-size:13.5px; font-weight:700; margin:14px 0 4px; color:var(--text-2)}
.md-body p{margin:9px 0; color:var(--text-2)}
.md-ul{margin:9px 0; padding-left:22px}
.md-ul li{margin:6px 0; color:var(--text-2)}
.md-li-sub{margin-left:14px; list-style:circle}
.md-pre{background:var(--code-bg); border:1px solid var(--border); border-radius:12px; padding:14px 16px; overflow:auto; font-size:12.5px; line-height:1.55; margin:12px 0}
.md-pre code{background:none; padding:0; color:var(--code-tx); font-size:inherit; font-weight:500}
.md-table{width:100%; border-collapse:collapse; margin:14px 0; font-size:13px}
.md-table th,.md-table td{border:1px solid var(--border); padding:8px 11px; text-align:left; vertical-align:top}
.md-table th{background:var(--bg-2); font-weight:700; color:var(--text)}
.md-table td{color:var(--text-2)}
.md-quote{border-left:3px solid var(--when); background:var(--when-bg); padding:10px 15px; border-radius:0 10px 10px 0; margin:13px 0; font-size:14px; color:var(--text)}

.pager{display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:30px}
.navcard{display:flex; flex-direction:column; gap:6px; padding:16px 18px; border-radius:14px; border:1px solid var(--border);
  background:var(--surface); box-shadow:var(--shadow); transition:.2s}
.navcard:hover{border-color:var(--accent); transform:translateY(-2px)}
.navcard-next{text-align:right; align-items:flex-end}
.navcard-empty{visibility:hidden}
.navcard-dir{font-size:12px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.04em}
.navcard-name{display:flex; align-items:center; gap:9px; font-weight:700; font-size:15px}
.navcard-seq{font-family:'JetBrains Mono',monospace; font-size:11px; font-weight:700; color:var(--accent); background:var(--accent-soft); padding:2px 7px; border-radius:6px}
.navcard-ico{font-size:18px}
.foot{text-align:center; color:var(--muted); font-size:13px; padding:30px 20px 50px}

/* index */
.index-hero{text-align:center; padding:46px 10px 30px; max-width:820px; margin:0 auto}
.index-kicker{font-size:13px; font-weight:700; color:var(--accent); letter-spacing:.03em}
.index-hero h1{font-size:clamp(34px,6vw,54px); margin:14px 0 0; letter-spacing:-.035em; line-height:1.05; font-weight:800}
.grad{background:linear-gradient(120deg,var(--accent),hsl(calc(var(--hue) + 50) 85% 60%)); -webkit-background-clip:text; background-clip:text; color:transparent}
.index-sub{color:var(--text-2); font-size:16.5px; margin:18px auto 0; max-width:66ch}
.search-wrap{position:relative; max-width:440px; margin:30px auto 0}
.search-ico{position:absolute; left:16px; top:50%; transform:translateY(-50%); color:var(--muted); font-size:18px}
#search{width:100%; padding:14px 18px 14px 44px; border-radius:13px; border:1px solid var(--border); background:var(--surface);
  color:var(--text); font-size:15px; font-family:inherit; box-shadow:var(--shadow)}
#search:focus{outline:none; border-color:var(--accent); box-shadow:0 0 0 4px var(--ring)}
.group{max-width:1120px; margin:46px auto 0; padding:0 22px}
.group-head{display:flex; align-items:baseline; gap:14px; margin-bottom:20px}
.group-head h2{font-size:21px; font-weight:800; letter-spacing:-.02em; margin:0}
.group-count{font-size:13px; color:var(--muted); font-weight:600}
.grid{display:grid; grid-template-columns:repeat(auto-fill,minmax(330px,1fr)); gap:18px}
.card{position:relative; display:flex; flex-direction:column; padding:22px; border-radius:var(--radius); background:var(--surface);
  border:1px solid var(--border); box-shadow:var(--shadow); overflow:hidden; transition:transform .2s, box-shadow .2s, border-color .2s}
.card::before{content:""; position:absolute; inset:0 0 auto 0; height:3px; background:linear-gradient(90deg,var(--accent),hsl(calc(var(--hue) + 40) 85% 62%))}
.card:hover{transform:translateY(-4px); box-shadow:var(--shadow-lg); border-color:hsl(var(--hue) 60% 78%)}
[data-theme="dark"] .card:hover{border-color:hsl(var(--hue) 45% 40%)}
.card-top{display:flex; align-items:center; justify-content:space-between; margin-bottom:14px}
.card-ico{width:48px; height:48px; border-radius:14px; display:grid; place-items:center; font-size:24px;
  background:linear-gradient(135deg, hsl(var(--hue) 85% 95%), hsl(var(--hue) 80% 88%)); border:1px solid hsl(var(--hue) 70% 85%)}
[data-theme="dark"] .card-ico{background:linear-gradient(135deg, hsl(var(--hue) 50% 20%), hsl(var(--hue) 45% 14%)); border-color:hsl(var(--hue) 45% 30%)}
.card-num{font-family:'JetBrains Mono',monospace; font-weight:800; font-size:20px; color:var(--accent); line-height:1}
.card-num-tot{font-size:12px; font-weight:600; color:var(--muted)}
.card-title{margin:0 0 4px; font-size:18.5px; font-weight:750; letter-spacing:-.01em}
.card-slug{font-size:11.5px; align-self:flex-start}
.card-desc{margin:10px 0 0; color:var(--text-2); font-size:14px}
.card .cap-chips{margin-top:13px}
.card-foot{display:flex; align-items:center; gap:8px; margin-top:16px; padding-top:14px; border-top:1px solid var(--border); flex-wrap:wrap}
.chip{font-size:12px; color:var(--text-2); background:var(--bg-2); border:1px solid var(--border); padding:3px 9px; border-radius:999px}
.chip b{color:var(--text)}
.card-go{margin-left:auto; font-size:13px; font-weight:700; color:var(--accent)}

@media (max-width:560px){
  .hero{padding:22px}
  .hero-top{flex-direction:column; gap:14px}
  .doc-card{padding:18px}
  .pager{grid-template-columns:1fr}
}
"""

APP_JS = r"""
(function () {
  var KEY = 'climbe-specs-theme';
  var root = document.documentElement;
  var saved = localStorage.getItem(KEY);
  if (saved) root.setAttribute('data-theme', saved);
  else if (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches) root.setAttribute('data-theme', 'dark');
  window.toggleTheme = function () {
    var cur = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', cur);
    localStorage.setItem(KEY, cur);
  };
})();
document.addEventListener('DOMContentLoaded', function () {
  var search = document.getElementById('search');
  if (!search) return;
  search.addEventListener('input', function () {
    var q = search.value.trim().toLowerCase();
    document.querySelectorAll('[data-card]').forEach(function (c) {
      c.style.display = c.getAttribute('data-search').indexOf(q) !== -1 ? '' : 'none';
    });
    document.querySelectorAll('[data-group]').forEach(function (g) {
      var any = Array.prototype.slice.call(g.querySelectorAll('[data-card]')).some(function (c) { return c.style.display !== 'none'; });
      g.style.display = any ? '' : 'none';
    });
  });
});
"""

if __name__ == "__main__":
    main()
