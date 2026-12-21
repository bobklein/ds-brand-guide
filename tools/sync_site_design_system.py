#!/usr/bin/env python3
"""Regenerate the brand guide's website design-system section from the site repo.

The site repo (digitalscientists/digitalscientists.com) is the single source of
truth for the website design system (Bob, 19 Dec 2026). This script copies its
committed export, docs/design-system/export/, at one commit into
docs/web-design-system/ and builds docs/web-design-system/index.html, the one
page the guide's GitHub Pages site serves for it.

Usage (from the root of this repo, on a fresh branch):

    python3 tools/sync_site_design_system.py                 # origin/main of the site repo
    python3 tools/sync_site_design_system.py --sha a0b4bfc1a # a given commit
    python3 tools/sync_site_design_system.py --site-repo ~/Documents/github/digitalscientists

--site-repo can be a local clone or a git URL. A local clone is only fetched
and read with `git archive`; its working tree and branch are never touched.
With no --site-repo the script uses ~/Documents/github/digitalscientists if it
exists, else clones github.com/digitalscientists/digitalscientists.com into a
temp directory (needs read access to that private repo).

It also writes two small extras from the same commit, so they cannot drift:
csp.json and a "Content Security Policy" section, from the CSP header in the
site's netlify.toml; and a "Building and checking pages" section, from the
"Where it lives" and "Workflow" parts of the site's design-system skill
(.claude/skills/ds-design-system/SKILL.md).

Every file under docs/web-design-system/ is generated. Do not edit them by
hand: change the source in the site repo, then rerun this script.
Standard library only.
"""

import argparse
import html
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

EXPORT_PATH = "docs/design-system/export"
SKILL_PATH = ".claude/skills/ds-design-system/SKILL.md"
NETLIFY_PATH = "netlify.toml"
OUT_DIR = os.path.join("docs", "web-design-system")
DEFAULT_LOCAL = os.path.expanduser("~/Documents/github/digitalscientists")
DEFAULT_URL = "https://github.com/digitalscientists/digitalscientists.com.git"


def header_text(sha):
    return ("Generated from digitalscientists.com docs/design-system/export at %s; "
            "do not edit by hand." % sha)


def git(repo, *args, binary=False):
    out = subprocess.run(["git", "-C", repo] + list(args), check=True,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return out.stdout if binary else out.stdout.decode().strip()


def resolve_repo(site_repo, tmp):
    if site_repo is None:
        site_repo = DEFAULT_LOCAL if os.path.isdir(DEFAULT_LOCAL) else DEFAULT_URL
    if os.path.isdir(os.path.expanduser(site_repo)):
        repo = os.path.expanduser(site_repo)
        git(repo, "fetch", "--quiet", "origin")
        return repo, True
    repo = os.path.join(tmp, "site")
    subprocess.run(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout",
                    site_repo, repo], check=True)
    return repo, False


def extract_export(repo, sha, dest):
    data = git(repo, "archive", "--format=tar", sha, EXPORT_PATH, binary=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for member in tar.getmembers():
            if not member.name.startswith(EXPORT_PATH + "/"):
                continue
            rel = member.name[len(EXPORT_PATH) + 1:]
            if not rel or ".." in rel.split("/"):
                continue
            target = os.path.join(dest, rel)
            if member.isdir():
                os.makedirs(target, exist_ok=True)
            elif member.isfile():
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "wb") as fh:
                    fh.write(tar.extractfile(member).read())


def show(repo, sha, path):
    """A file's text at a commit, or None if it is not there."""
    try:
        return git(repo, "show", "%s:%s" % (sha, path))
    except subprocess.CalledProcessError:
        return None


# ---------------------------------------------------------------- extras

# Readable names for the domains in the CSP. A domain not listed shows as itself.
CSP_SERVICES = [
    ("'self'", "Our site"), ("'unsafe-inline'", "Inline code"), ("data:", "Data URIs"),
    ("blob:", "Blob URLs"), ("'none'", "Nobody"),
    ("formspree.io", "Formspree"), ("pipedrive", "Pipedrive"), ("jsdelivr", "jsDelivr CDN"),
    ("googletagmanager", "Google Tag Manager"), ("google-analytics", "Google Analytics"),
    ("analytics.google", "Google Analytics"), ("googleadservices", "Google Ads"),
    ("doubleclick", "Google Ads"), ("fonts.gstatic", "Google Fonts"), ("gstatic", "Google"),
    ("www.google.com", "Google"), ("statcounter", "StatCounter"), ("workable", "Workable"),
    ("licdn", "LinkedIn"), ("linkedin", "LinkedIn"), ("youtube", "YouTube"),
    ("ytimg", "YouTube"), ("ahrefs", "Ahrefs"), ("posthog", "PostHog"), ("openai", "OpenAI"),
    ("bing.com", "Bing"), ("tinyspark", "Tinyspark"), ("figma", "Figma"), ("vimeo", "Vimeo"),
    ("slideshare", "SlideShare"), ("eventscribe", "EventScribe"), ("cdc.gov", "CDC"),
    ("ip-api", "ip-api (location lookup)"), ("media.digitalscientists.com", "Our media host (Cloudflare R2)"),
]


def csp_from_netlify(text):
    """The CSP header in netlify.toml as {directive: [sources]}, in header order."""
    if not text:
        return None
    m = re.search(r'Content-Security-Policy\s*=\s*"([^"]*)"', text)
    if not m:
        return None
    out = {}
    for part in m.group(1).split(";"):
        bits = part.split()
        if bits:
            out[bits[0]] = bits[1:]
    return out


def service_names(sources):
    names = []
    for src in sources:
        name = next((n for key, n in CSP_SERVICES if key in src), src)
        if name not in names:
            names.append(name)
    return names


def skill_sections(text, wanted=("Where it lives", "Workflow")):
    """The named "## " sections of the site's design-system skill, as markdown."""
    if not text:
        return None
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    parts = re.split(r"(?m)^## ", text)
    keep = [p for p in parts[1:] if p.split("\n", 1)[0].strip() in wanted]
    return "\n".join("### " + p.rstrip() + "\n" for p in keep) if keep else None


def write_extras(out_dir, csp, workflow, sha):
    if csp is not None:
        import json
        data = {"source": "%s at %s" % (NETLIFY_PATH, sha),
                "directives": [{"directive": d, "services": service_names(s), "sources": s}
                               for d, s in csp.items()]}
        with open(os.path.join(out_dir, "csp.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.write("\n")
    if workflow is not None:
        with open(os.path.join(out_dir, "site-workflow.md"), "w", encoding="utf-8") as fh:
            fh.write("# Building and checking pages\n\nFrom %s.\n\n%s" % (SKILL_PATH, workflow))


def extras_html(csp, workflow):
    parts = []
    if workflow is not None:
        parts.append('<h2 id="building-pages">Building and checking pages</h2>\n'
                     '<p>From the site repo&rsquo;s design-system skill (<code>%s</code>).</p>\n%s'
                     % (SKILL_PATH, md_to_html(workflow, id_prefix="building-")))
    if csp is not None:
        rows = "".join(
            "<tr><td><code>%s</code></td><td>%s</td><td>%s</td></tr>"
            % (html.escape(d), html.escape(", ".join(service_names(s))),
               " ".join("<code>%s</code>" % html.escape(x) for x in s))
            for d, s in csp.items())
        parts.append('<h2 id="csp">Content Security Policy: allowed services</h2>\n'
                     '<p>From the <code>Content-Security-Policy</code> header in the site&rsquo;s '
                     '<code>netlify.toml</code>. A service that is not listed here is blocked by the browser. '
                     'Machine-readable copy: <a href="csp.json">csp.json</a>.</p>\n'
                     '<div class="tw"><table><thead><tr><th>Directive</th><th>Services</th><th>Sources</th>'
                     '</tr></thead><tbody>%s</tbody></table></div>' % rows)
    return "\n".join(parts)


# ---------------------------------------------------------------- headers

def stamp(path, sha):
    text = header_text(sha)
    with open(path, encoding="utf-8") as fh:
        body = fh.read()
    if path.endswith(".md"):
        lines = body.split("\n")
        if lines and lines[0].startswith("# "):
            body = "\n".join([lines[0], "", "> " + text] + lines[1:])
        else:
            body = "> " + text + "\n\n" + body
    elif path.endswith(".css"):
        body = "/* " + text + " */\n" + body
    elif path.endswith(".html"):
        m = re.match(r"(?is)\s*<!doctype[^>]*>\n?", body)
        cut = m.end() if m else 0
        body = body[:cut] + "<!-- " + text + " -->\n" + body[cut:]
    elif path.endswith(".json"):
        if not body.lstrip().startswith("{"):
            raise SystemExit("unexpected JSON shape in " + path)
        i = body.index("{") + 1
        body = body[:i] + '\n  "_synced": "%s",' % text + body[i:]
    else:
        return
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)


# ---------------------------------------------------------------- markdown

def inline(text, link_map):
    parts = re.split(r"(`[^`]*`)", text)
    out = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) >= 2:
            out.append("<code>" + html.escape(part[1:-1], quote=False) + "</code>")
            continue
        s = html.escape(part, quote=False)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)

        def link(m):
            href = link_map(m.group(2))
            return '<a href="%s">%s</a>' % (html.escape(href), m.group(1))
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
        out.append(s)
    return "".join(out)


def md_to_html(md, link_map=lambda h: h, id_prefix="", shift=0):
    lines = md.split("\n")
    out, i = [], 0
    para = []

    def flush():
        if para:
            joined = "\n".join(para)
            joined = re.sub(r"  \n", "<br>\n", inline(joined, link_map))
            out.append("<p>" + joined + "</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            flush()
            lang = line[3:].strip()
            buf = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i])
                i += 1
            cls = ' class="language-%s"' % lang if lang else ""
            out.append("<pre><code%s>%s</code></pre>" % (cls, html.escape("\n".join(buf), quote=False)))
            i += 1
            continue
        m = re.match(r"(#{1,6}) (.*)", line)
        if m:
            flush()
            level = min(len(m.group(1)) + shift, 6)
            title = m.group(2).strip()
            slug = id_prefix + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
            out.append('<h%d id="%s">%s</h%d>' % (level, slug, inline(title, link_map), level))
            i += 1
            continue
        if line.startswith(">"):
            flush()
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip(">").strip())
                i += 1
            out.append("<blockquote><p>" + inline(" ".join(buf), link_map) + "</p></blockquote>")
            continue
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|\s*$", lines[i + 1]):
            flush()
            head = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            t = ['<div class="tw"><table><thead><tr>']
            t += ["<th>%s</th>" % inline(c, link_map) for c in head]
            t.append("</tr></thead><tbody>")
            for r in rows:
                t.append("<tr>" + "".join("<td>%s</td>" % inline(c, link_map) for c in r) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
            continue
        lm = re.match(r"^(\s*)(- |\d+\. )(.*)", line)
        if lm:
            flush()
            ordered = lm.group(2)[0].isdigit()
            tag = "ol" if ordered else "ul"
            items = []
            while i < len(lines):
                mm = re.match(r"^(\s*)(- |\d+\. )(.*)", lines[i])
                if mm:
                    items.append(mm.group(3))
                elif lines[i].startswith("  ") and lines[i].strip() and items:
                    items[-1] += " " + lines[i].strip()
                else:
                    break
                i += 1
            out.append("<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % inline(x, link_map) for x in items), tag))
            continue
        if not line.strip():
            flush()
            i += 1
            continue
        para.append(line)
        i += 1
    flush()
    return "\n".join(out)


# ---------------------------------------------------------------- the page

PAGE_CSS = """
:root{--blue:#304FFF;--teal:#26D9C4;--lime:#D1F259;--black:#050505;--gray:#F5F5F5;--ink:#374151;--muted:#4B5563;--line:#E5E7EB}
*{box-sizing:border-box}
body{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:#fff;font-size:1.0625rem;line-height:1.6}
a{color:var(--blue)}
header.top{background:var(--black);color:#fff;padding:2.5rem 1.5rem}
header.top .in,main{max-width:64rem;margin:0 auto}
header.top h1{margin:0;color:#fff;font-size:2.25rem;line-height:1.1;letter-spacing:-.02em}
header.top p{color:#D1D5DB;margin:.75rem 0 0;max-width:46rem}
header.top a{color:var(--teal)}
header.top code{background:rgba(255,255,255,.12);color:#fff}
.stamp{margin-top:1rem;padding-left:.75rem;border-left:3px solid var(--lime);font-size:.9375rem;color:#D1D5DB}
nav.toc{border-bottom:1px solid var(--line);padding:.5rem 1.5rem;position:sticky;top:0;background:#fff;z-index:5}
nav.toc .in{max-width:64rem;margin:0 auto;display:flex;flex-wrap:wrap;gap:.25rem 1rem}
nav.toc a{display:inline-flex;align-items:center;min-height:44px;color:var(--ink);text-decoration:none;font-size:.9375rem;font-weight:500}
nav.toc a:hover{color:var(--blue)}
main{padding:1rem 1.5rem 4rem}
h1,h2,h3,h4{color:var(--black);letter-spacing:-.02em;line-height:1.2}
h2{font-size:1.875rem;margin:3rem 0 1rem;padding-top:1rem;border-top:1px solid var(--line)}
h3{font-size:1.375rem;margin:2rem 0 .75rem}
h4{font-size:1.125rem;margin:1.5rem 0 .5rem}
.tw{overflow-x:auto;margin:1rem 0}
table{border-collapse:collapse;width:100%;font-size:.9375rem}
th,td{text-align:left;vertical-align:top;padding:.6rem .75rem;border-bottom:1px solid var(--line)}
th{color:var(--black);border-bottom:2px solid var(--black)}
code{font-family:"Roboto Mono",ui-monospace,monospace;font-size:.875em;background:var(--gray);padding:.1em .35em;border-radius:.25rem}
pre{background:var(--black);color:#D1D5DB;padding:1rem;border-radius:.75rem;overflow-x:auto;font-size:.8125rem;line-height:1.5}
pre code{background:none;padding:0;color:inherit}
blockquote{margin:1rem 0;padding:.25rem 0 .25rem .9rem;border-left:3px solid var(--blue);color:var(--muted)}
.component{margin-top:2.5rem}
.preview{margin:1rem 0;border:1px solid var(--line);border-radius:.75rem;overflow:hidden}
.preview iframe{display:block;width:100%;height:480px;border:0;background:#fff}
.preview .bar{display:flex;justify-content:space-between;gap:1rem;padding:.5rem .9rem;border-top:1px solid var(--line);font-size:.9375rem;background:var(--gray)}
.preview .bar a{display:inline-flex;align-items:center;min-height:44px}
.files li{margin:.25rem 0}
@media (max-width:639px){header.top h1{font-size:1.875rem}h2{font-size:1.5rem}}
"""

AUTOSIZE_JS = """
document.querySelectorAll('.preview iframe').forEach(function(f){
  f.addEventListener('load',function(){
    try{var h=f.contentDocument.documentElement.scrollHeight;if(h>80){f.style.height=Math.min(h+8,1400)+'px';}}catch(e){}
  });
});
"""


def build_page(out_dir, sha, short, extras=""):
    with open(os.path.join(out_dir, "README.md"), encoding="utf-8") as fh:
        book = fh.read()
    comp_root = os.path.join(out_dir, "components")
    names = sorted(d for d in os.listdir(comp_root) if os.path.isdir(os.path.join(comp_root, d)))

    # Order components as the brand book lists them; anything new goes last.
    listed = re.findall(r"\(components/([a-z0-9-]+)/README\.md\)", book)
    order = [n for n in listed if n in names] + [n for n in names if n not in listed]

    def book_links(href):
        m = re.match(r"components/([a-z0-9-]+)/README\.md$", href)
        return "#component-" + m.group(1) if m else href

    # Drop the brand book's H1 and its own generated note; the page header replaces them.
    book_body = re.sub(r"\A# [^\n]*\n", "", book)
    book_body = re.sub(r"\A\s*(>[^\n]*\n\s*)+", "", book_body)
    book_html = md_to_html(book_body, book_links)

    comp_html = []
    for n in order:
        with open(os.path.join(comp_root, n, "README.md"), encoding="utf-8") as fh:
            md = fh.read()
        title = re.match(r"# (.*)", md).group(1).strip()
        body = re.sub(r"\A# [^\n]*\n", "", md)
        body = re.sub(r"\A\s*(>[^\n]*\n\s*)+", "", body)
        # The preview gets its own frame below, so drop the "## Preview" block.
        body = re.sub(r"## Preview\n.*?(?=\n## |\Z)", "", body, flags=re.S)

        def comp_links(href, n=n):
            if re.match(r"^[a-z]+:", href) or href.startswith("#"):
                return href
            return "components/%s/%s" % (n, href)
        prev = "components/%s/preview.html" % n
        comp_html.append(
            '<section class="component" id="component-%s"><h3>%s</h3>\n%s\n'
            '<div class="preview"><iframe src="%s" title="%s preview" loading="lazy"></iframe>'
            '<div class="bar"><span>Preview, self-contained</span><a href="%s">Open full size</a></div></div>'
            '</section>' % (n, html.escape(title), md_to_html(body, comp_links, "component-%s-" % n, shift=2),
                            prev, html.escape(title), prev))

    text = header_text(sha)
    page = """<!DOCTYPE html>
<!-- %(stamp)s -->
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex">
<title>Website design system | Digital Scientists brand guide</title>
<style>%(css)s</style></head>
<body>
<header class="top"><div class="in">
<p><a href="../../">Brand guide</a> / Website design system</p>
<h1>Website design system</h1>
<p>How digitalscientists.com looks and behaves: tokens, components with their rules, Bob's 14 decisions, imagery by section, motion and search rules. The site repo is the source of truth; this page is copied from it and wins over any older website guidance elsewhere in the brand guide. Logo, voice, palette and image generation rules for other media stay in the main guide.</p>
<p class="stamp">%(stamp)s Site commit <code>%(short)s</code>.</p>
</div></header>
<nav class="toc" aria-label="On this page"><div class="in">
<a href="#palette">Palette</a><a href="#type">Type</a><a href="#spacing-radius-breakpoints">Spacing</a><a href="#bob-s-14-decisions">14 decisions</a><a href="#imagery-by-section">Imagery</a><a href="#motion">Motion</a><a href="#search-rules-hard">Search rules</a><a href="#components">Components</a><a href="#building-pages">Workflow</a><a href="#csp">CSP</a><a href="#files">Files</a>
</div></nav>
<main>
%(book)s
<h2 id="component-details">Component details and previews</h2>
%(comps)s
%(extras)s
<h2 id="files">Files</h2>
<ul class="files">
<li><a href="tokens.json">tokens.json</a>: palette, neutrals, themes, type scale, spacing, radius, breakpoints</li>
<li><a href="ds-components.css">ds-components.css</a>: the component CSS</li>
<li><a href="README.md">README.md</a>: the brand book as markdown</li>
<li><a href="csp.json">csp.json</a>: the CSP allowed services, from the site&rsquo;s netlify.toml</li>
<li><a href="site-workflow.md">site-workflow.md</a>: where the design system lives and how pages are built and checked</li>
<li>To update this page, run <code>python3 tools/sync_site_design_system.py</code> in the brand guide repo and open a PR. Never edit these files by hand.</li>
</ul>
</main>
<script>%(js)s</script>
</body></html>
""" % {"stamp": html.escape(text), "short": short, "css": PAGE_CSS, "book": book_html,
       "comps": "\n".join(comp_html), "extras": extras, "js": AUTOSIZE_JS}
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sha", default="origin/main", help="site repo commit or ref (default origin/main)")
    ap.add_argument("--site-repo", default=None, help="local clone path or git URL of the site repo")
    args = ap.parse_args()

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(root)
    with tempfile.TemporaryDirectory() as tmp:
        repo, _local = resolve_repo(args.site_repo, tmp)
        ref = args.sha
        if ref == "origin/main" and not _local:
            ref = "HEAD"
        sha = git(repo, "rev-parse", "--verify", ref + "^{commit}")
        short = sha[:9]
        export = os.path.join(tmp, "export")
        os.makedirs(export)
        extract_export(repo, sha, export)
        if not os.path.exists(os.path.join(export, "README.md")):
            raise SystemExit("no %s at %s" % (EXPORT_PATH, sha))

        out = os.path.join(root, OUT_DIR)
        if os.path.exists(out):
            shutil.rmtree(out)
        shutil.copytree(export, out)
        csp = csp_from_netlify(show(repo, sha, NETLIFY_PATH))
        workflow = skill_sections(show(repo, sha, SKILL_PATH))
        write_extras(out, csp, workflow, sha)
        for d, _, files in os.walk(out):
            for f in files:
                stamp(os.path.join(d, f), sha)
        build_page(out, sha, short, extras_html(csp, workflow))

    count = sum(len(f) for _, _, f in os.walk(out))
    print("Synced %s (%d files) from site commit %s" % (OUT_DIR, count, sha))
    print("Next: git add %s && git commit, then open a PR. Do not edit the generated files." % OUT_DIR)


if __name__ == "__main__":
    sys.exit(main())
