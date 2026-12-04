# Publishing www

The **Publish www to Cloudflare Pages** workflow builds on pull requests, pushes to main, manual dispatches and a three-hour schedule. For a manual dry run, leave **publish** unchecked. The build needs public source access and the normal read-only GitHub Actions token. It can also run anonymously on Ubuntu 24.04 with Python, Node, GnuPG and dpkg installed.

    python3 scripts/cloudflare/build.py /tmp/new-www-site
    node scripts/cloudflare/test-worker.cjs /tmp/new-www-site

The build directory must be new. Its homepage comes from the checked-out revision. The APT site comes from the latest published ASB preview archive, checked with the upstream verifier and signing policy pinned in `sources.py`. That verifier checks both signatures, the indexes, package metadata and package bytes. A package over the Pages static asset limit must match an official GitHub Release asset by digest and size. Its Worker URL comes from that release. A signing-key change requires review of the pin.

The research site follows the latest successful official GitHub Pages deployment from the study repository's main branch. A new deployment requires its actual Actions ZIP and the SHA-256 reported by GitHub. If the automatic token cannot download a public cross-repository artifact, the build can request that ZIP anonymously from nightly.link and verify the same GitHub digest. An unchanged deployment is recovered from the fixed Pages site using the file hashes in its publication record. The first build uses the checked-in inventory of the December 2 publication. Historical monthly paths remain available. A missing new artifact, an older source revision or older regional observations makes the build fail. Rerun the upstream **Build & Publish** workflow to publish a new artifact if its one-day retention has elapsed before it was synchronized.

The authenticated deploy job runs only from this repository's current main revision. It verifies and extracts the exact tarball produced by the build. Configure the repository Actions secret `TOPPY_WWW_PAGES_API_TOKEN` with **Cloudflare Pages Edit** limited to the account that owns `toppy-web-staging`. The account ID, project and production branch are fixed in the workflow. The build job does not receive this token. Keep the existing Cloudflare domain, DNS, TLS and routing settings.

The publication record at `/.well-known/toppy-publication.json` identifies the deployed external inputs. The workflow preserves the previous release if verification fails. The run's **verified-www-site** artifact contains the complete static files, runtime Worker and Pages routing rules.
