# Digital Scientists — Reference Documents

Detailed reference documents that extend the [Brand & Site Guide](https://bobklein.github.io/ds-brand-guide/).

| Document | Description |
|----------|-------------|
| [brand-guide.md](brand-guide.md) | Master brand guide — identity, visual system, voice & tone, all channels |
| [web-design-system/](web-design-system/README.md) | Website design system, generated from the site repo (tokens, components with previews, decisions, imagery by section, motion, search rules). Served at https://bobklein.github.io/ds-brand-guide/docs/web-design-system/. Do not edit by hand; run `python3 tools/sync_site_design_system.py` |
| [web-implementation.md](web-implementation.md) | Website build, deployment, SEO, CSP and forms reference. Component styling now lives in web-design-system/ |
| [image-generation.md](image-generation.md) | LLM prompt construction for blog heroes, LinkedIn graphics, OG images |
| [content-strategy.md](content-strategy.md) | Content strategy, editorial calendar, LinkedIn playbook, publishing workflows |
| [method-illustration-prompts.md](method-illustration-prompts.md) | Nano Banana (Google Gemini) prompts for METHOD figure plate illustrations |

## Usage

These documents are the authoritative reference for anyone — internal team or agency — working on the DS brand. The web-based Brand & Site Guide provides the visual overview; these markdown files contain the deep implementation details.

Cross-references between documents use relative links (e.g., `web-implementation.md`).
