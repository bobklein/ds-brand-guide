# Building and checking pages

> Generated from digitalscientists.com docs/design-system/export at 93c35cb1040274d6702f4f43f92b59411c85a176; do not edit by hand.

From .claude/skills/ds-design-system/SKILL.md.

### Where it lives

| What | File |
|---|---|
| Tokens (palette, AA neutrals, type, spacing, radius) | `site/design-system/tokens.json` (read by `tailwind.config.js`) |
| Component manifest (classes, partials, rules) | `site/design-system/components.json` |
| Rules (decisions, motion, imagery, search, checks) | `site/design-system/rules.json` |
| Component CSS | `src/design-system/components.css` (Tailwind components layer) |
| Markup | `site/templates/design-system/*.html` |
| Closing form | `site/tools/lead_form.py` `render(...)`, never hand-copied |
| Scaffold / check / guide + export | `site/tools/new_page.py`, `check_design_system.py`, `build_style_guide.py` |
| Plain export (brand book, list tokens, component previews) | `docs/design-system/export/` |

After changing classes in a page or in `components.css`: `npm run build:css`, then
`python3 site/tools/render_includes.py`. After changing anything in `site/design-system/` or a partial:
`python3 site/tools/build_style_guide.py` (regenerates this skill and the export).

### Workflow

New page:
```
python3 site/tools/new_page.py --path services/new-thing/ --type service --title "New thing" --h1 "New thing"
npm run build:css && python3 site/tools/render_includes.py
python3 site/tools/check_design_system.py public/services/new-thing/index.html --render
```
Fill every `[[TODO: ...]]` (the check fails until they are gone). The page is `noindex` until Bob
approves the copy; on publish remove the robots meta, then `generate_sitemap.py --write` and
`build_search_index.py`, then `validate_content.py` and `validate_csp.py`.

Editing an existing page: the hook compares against `site/design-system/baseline.json`, so old pages
only fail on violations you add. After migrating a page, clear its violations and re-run
`python3 site/tools/check_design_system.py --baseline --css --render`.

Before committing: `python3 site/tools/check_design_system.py --changed` (exits 1 on new violations).
