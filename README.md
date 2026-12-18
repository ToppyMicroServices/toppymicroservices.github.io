<div align="center">

# toppymicroservices.github.io

**ToppyMicroServices OÜ** — Software and independent research.

This repository contains the source for the public website of ToppyMicroServices OÜ.  
The README is written for readers who want to understand the site structure, intent, and scope.

</div>

## Contents
- [toppymicroservices.github.io](#toppymicroservicesgithubio)
  - [Contents](#contents)
  - [Overview](#overview)
  - [Public Pages](#public-pages)
  - [Publication Standard](#publication-standard)
  - [AI-readable Context](#ai-readable-context)
  - [Interactive Quizzes](#interactive-quizzes)
  - [Research References](#research-references)
  - [Compliance & Governance Mapping](#compliance--governance-mapping)
  - [Local Development](#local-development)
  - [Deployment](#deployment)
  - [Contact](#contact)
  - [Changelog](#changelog)

## Overview
This repository hosts the static website for **ToppyMicroServices OÜ**, deployed via GitHub Pages.

The homepage puts core R&D first: Agents Secure Binding, YOLOZU, and mAI Economy, with Thermo-Credit nested as its measurement work. Each project shows its scope, current maturity, and links to the available work. Existing software is distinguished from planned experiments.

Public resources follow the core projects: the Japanese-language Ransomware Observatory, the synthetic identity-data demo, released Beads Git Graph software, and the founder's workshop poster. Only RFC learning materials remain in a disclosure. Experimental profiles are not presented as adopted standards or production guarantees.

Observatory's listings lead the resources; its sign-in-required administration link stays in the footer. The copy emphasizes observation history and distinguishes listing claims from confirmed breaches. YOLOZU's detailed commands and schemas are reached through its documentation hub, not separate homepage cards.

## Public Pages
The site consists of standalone product, research, education, and policy pages.

Primary site: https://toppymicroservices.github.io (CNAME → https://www.toppymicros.com)

Selected standalone pages:

- `index.html` — selected public software, research, learning materials, and company information
- `ai/` — source guide with project status, primary sources, and machine-readable formats
- `zk-license-demo.html` and `zk-license-demo-en.html` — Japanese and English introductions for general readers to the fictional-licence demo, with links to code and validation records
- `news.html` — selected technical releases and research results, linked to primary sources
- `agents-secure-binding.html` — ASB technical introduction and source links
- `yolozu/` — vision-prediction validation and evaluation toolkit
- `education/rfc_quizzes.html` and `education/rfc_quizzes_ja.html` — RFC learning guides and quizzes
- `contact.html` — business contact and product support information
- `Economy_AI_ERA.html` — mAI Economy / Window Guidance as Code (EN): credit-based research program and next experiment
- `Economy_AI_ERA_ja.html` — 同上（JA）
- `theory.html` — current Thermo-Credit measurement scope and the earlier analogy note
- `education/quiz_finance_terms.html` — Finance terminology quiz (JA)
- `education/quiz_finance_terms_en.html` — Finance terminology quiz (EN)

## Publication Standard
The public site is selective. A technical update must identify a specific Toppy contribution that readers can inspect through a released artifact or primary source.

Eligible updates include material engineering releases, reproducible measurements, accepted research, and technical notes that state their method, evidence, maturity, and limits. Routine additions, item counts, generic explainers, marketing-only summaries, and unreviewed generated text are not company updates. Planned work must be labeled and tied to a concrete research plan.

Every entry in `news.html` has a stable ID and an external primary source. New or edited entries require explicit owner approval and an intentional update to the approved entry set and copy in `scripts/test_homepage.py`. The same test runs before deployment. It detects changes to the recorded entries; source review and owner approval remain editorial steps.

Write for a busy human reader. Start with what the work does, use short headlines, and put the main fact before implementation details. Avoid repeated introductions, duplicate navigation, and examples that add no useful distinction. Keep evidence and material limits close to the claim. Detailed mechanisms belong in linked documentation or clearly labelled disclosures; required instructions and educational reasoning must remain available. Apply the same standard to English and Japanese pages.

For articles, check the order by reading the headline and first paragraph alone: readers should know what happened or what is available now. Put supporting facts before background and plans. News briefs should name the project and its main change before listing technical details. Tutorials, reference pages, and policies should keep the structure their readers need. Automated checks do not establish that prose meets this editorial standard.

The [YOLOZU source revision](https://github.com/ToppyMicroServices/YOLOZU/tree/6b1315e9a54cfb4c873d8abf5418aac00f0c7617) generates all 20 files in `yolozu/docs/`, including the mobile command-card layout, introductions and search summaries. Run `python3 tools/generate_web_docs.py --check --json` in the upstream checkout. Copy the complete `docs/generated/web_docs/` bundle and verify every file against that checkout. Update the revision link on the next refresh. Keep wording and CSS changes upstream.

## AI-readable Context

`ai/catalog.json` is the reviewed source for `llms.txt`, `llms-full.txt`, the `/ai/` HTML and Markdown guide, and the summaries in `ai/projects/`. The catalog is site documentation, not a tool registry or callable API. It links to project-owned agent guides and capability descriptions where available.

To update it, check the linked primary sources, edit the catalog and its `reviewed` date, then regenerate:

```bash
python3 scripts/build_ai_context.py
python3 scripts/build_ai_context.py --check
python3 -m unittest discover -s scripts -p 'test_*.py'
```

The deployment tests reject stale generated files. They check structure and consistency, not whether a release or research claim remains current; that still needs source review. Keep the homepage and project-page copy aligned when status changes. Do not edit generated summaries by hand.

The short index helps readers choose a project; full context combines the same source-backed facts. HTML and Markdown expose the same information. Company and founder identifiers remain separate in structured data. These formats support discovery and accurate citation, but do not guarantee indexing, model training, recommendations or search placement. They do not change crawler permissions in `robots.txt`.

## Interactive Quizzes
This repository includes client-side quizzes for RFCs, protocol design, and finance terminology in Japanese and English.

These quizzes are educational materials, not certification exams.

### Quiz authoring policy (required)
These quizzes are not designed for certifications or rote memorization. Their purpose is to help developers build durable engineering skill in an AI-first era.

**Purpose**
- Organize what developers should already understand when using AI to implement or review related themes.
- Prioritize learning-by-reading the explanations: the explanation is part of the curriculum, not just an answer key.

**Question policy**
- Avoid memorization of commands/flags/options as a primary goal (AI can look these up). Instead, test the meanings behind them: concepts, design philosophy, thought frameworks, key terms, metric meanings, common misconceptions, and typical errors.
- Let the question count follow the concepts that need review. There is no quota; do not add questions merely to increase the count.

**Explanation policy (must)**
- Explanations are learning-first: a reader should be able to study by reading them.
- Include (at minimum):
  - (1) Context / why the question exists ("問題を出した背景") and what skill it trains
  - (2) What is being asked (definitions + the core concept)
  - (3) Real-world usage: when/where you would face this in practice
  - (4) Term/word explanations (mini glossary when needed)
  - (5) Especially important keywords must be **bold**
  - (6) A careful explanation for every option (including why each incorrect option is wrong); do not end with a one-line summary
  - (7) Related topics / adjacent concepts to connect the learning (briefly)
- Author the question and explanation blocks so Markdown-like formatting is safely/consistently rendered by the quiz template.

### Bilingual drill maintenance

The RFC drill pages use ASCII periods and commas in Japanese questions, hints, choices and explanations. The convention is limited to `education/quiz_rfc*_ja.html`. Other quiz families, page metadata and Japanese navigation can retain their normal typography. Use natural Japanese and preserve literal protocol values.

New multiple-choice drills use paired sources under `scripts/quizzes/`. The shared template produces complete HTML for indexing, offline use and readers without JavaScript. The existing quiz runtime still handles scoring and optional progress storage. See [the authoring guide](education/QUIZ_TEMPLATE.md) for migration, review and rebuild steps. A change to the meaning or order of a stored answer requires a progress-version change in both languages.

### Offline quizzes

Open either course index online before installing the quiz app in a supporting browser. The worker is limited to `/education/`. It keeps the two indexes, the RFC 8470 pair and required static files for offline use, plus up to 32 recently fetched public quiz pages. The first visit to another quiz needs a connection. A failed connection falls back to the saved copy. Server errors remain visible. Reload online to refresh a page. When an updated offline bundle takes over, the worker replaces its previous public file cache. Revisit optional lessons while online to save them again. This does not clear saved answers.

The app manifest is `education/quiz.webmanifest`. The root `manifest.json` describes authoring policy. The worker stores static resources only. It excludes external sites, authorization headers, range requests, non-GET traffic, private responses and unknown query parameters. The separate, opt-in progress control manages answers. Clear browser site data to remove local copies. No service worker is registered for the root site.

## Research References
Some pages reference external research outputs associated with ToppyMicroServices.

- EIML workshop at ICML 2026: [official accepted-papers listing](https://sites.google.com/view/eimlicml2026/accepted-papers_1), including the founder's accepted poster. This is workshop acceptance, not an ICML main-conference paper or evidence of attendance.
- Related preprint: https://arxiv.org/abs/2510.14925. Keep this source distinct from the workshop listing; the listing does not link a paper version.
- Thermo-Credit indicators are referenced from the research pages where their current scope and limits are stated.

## Compliance & Governance Mapping
Selected pages reference external frameworks such as the EU AI Act, ISO/IEC 42001, and the NIST AI Risk Management Framework.

These references are provided for alignment and context only. They do not imply certification, regulatory approval, or formal compliance claims.

## Local Development
The site can be served locally for inspection using a simple static file server:

```bash
python3 -m http.server 8080
# Open http://localhost:8080
```

Or with Node:

```bash
npx serve .
```

Lint / format suggestions (optional, not enforced yet):
```bash
brew install tidy-html5
tidy -qe Economy_AI_ERA.html
```

## Deployment

Both `.github/workflows/static.yml` (GitHub Pages) and `.github/workflows/cloudflare-pages.yml` (www) run the following command before they package a deployment.

```sh
python3 -m unittest discover -s scripts -p 'test_*.py'
```

The suite checks public HTML structure, IDs, local file and fragment references, stylesheet assets, paired quiz sources, the offline worker and the RFC corpus. It uses Python 3 and Node 22. Run `python3 scripts/validate_public.py` for a quick links and markup check. Static checks cover this repository's published paths. Separately assembled research and distribution files have their own build checks. External URL checks run independently in `links.yml`.

The www job publishes the checked artifact only from the main branch. See [the publishing runbook](scripts/cloudflare/README.md) for source verification and edge responsibilities. The GitHub Pages job cancels obsolete runs on the same ref. Keep `www.toppymicros.com` canonical. Verify the permanent redirect from the apex, including an existing path and query string.

### Sitemap and publication order

When URLs change, run `python3 scripts/site_sitemap.py --write` and include the
updated URL list in the same PR. The read-only sitemap job checks the list
against indexable public HTML. A full checkout supplies Git dates. A shallow
checkout omits dates because its history is incomplete.

Both publishing jobs check the tracked URLs, then refresh the modification
dates in their own build directories before packaging. No job pushes an
extra sitemap commit to `main`. This keeps the deployment's revision check
valid. If another merge advances the branch, publish the newer revision.

### Launch and release records

1. **Prepare the change.** For a new product page or material launch, include the intended audience, user-visible change, supported versions, limitations, public URL, primary source and rollback revision in the PR. Link the product repository's immutable release tag or package digest where one exists. A page edit does not create a product version.
2. **Review the evidence.** Record the source reviewer and the owner who approved any proposed News copy. Keep the stable ID and primary link aligned with the approved set in `scripts/test_homepage.py`. A launch can proceed without a News item. Leave routine edits and unpublished claims in the PR.
3. **Publish the reviewed revision.** Require the relevant checks to pass before merge. Use the merged commit and deployment run URL as the site release identifier. Keep product tags in the product repository. An independently versioned site launch can use an owner-approved annotated tag of the form `site-YYYY-MM-DD-N` on the verified merged revision.
4. **Check the public result.** Record the UTC check time, final canonical URL, main task on the page, language links, linked artifact version and deployment outcome in the launch record. Include mobile and keyboard checks for new interactions. Do not mark publication complete from a successful build alone.
5. **Recover and document.** If the public check fails, identify the affected revision, revert only that change through a reviewed PR or restore the previously verified artifact, and repeat the public checks. Keep the failure and recovery evidence with the original launch. A separate announcement requires explicit approval of the destination and final copy.

### Local equation rendering

The theory page loads the unmodified `es5/tex-svg.js` from the npm package `mathjax@3.2.2` under `assets/mathjax-3.2.2/`, together with the upstream Apache 2.0 license. On upgrade, obtain the package with lifecycle scripts disabled, verify the registry integrity, update the versioned path, license and SHA-256 test together, and compare all displayed formulas with the preceding revision while external resources are blocked. The proof and economy pages use local font stacks.

## Contact
For inquiries: **info@toppymicros.com**

## Changelog
This changelog records major structural or publication-related updates to the site.

- 2026-02: Added YOLOZU release links (PyPI + Zenodo software/manual records) to the homepage.
- 2025-11: Added bilingual AI Economy proof-artifact pages and Thermo-Credit theory summary.
- 2025-10: Initial public site structure and deployment workflow.

---
© 2026 ToppyMicroServices OÜ — Registry code 16551297 — Tallinn, Estonia.
