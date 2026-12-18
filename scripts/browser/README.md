# Public page browser checks

Use Node 22 or later and a sandboxed Google Chrome stable installation. The browser uses an empty profile. The driver connects to an ephemeral loopback server. Routes outside that origin are blocked. The test never submits analytics or CSP reports to an external service.

Run from this directory.

    node --test server.test.cjs
    npm ci --ignore-scripts --no-audit --no-fund
    node check.cjs

The test probes the homepage, the research pages, the RFC indexes and both language versions of each data-driven RFC drill. It checks scoring, opt-in state restoration and opt-out at both clean and file URLs in a narrow viewport. It disconnects the server and puts Chrome offline to check a cached lesson and the uncached fallback. A desktop profile cannot demonstrate installation on a phone.

The loopback server adds a Content-Security-Policy-Report-Only header for each measured page. It uses per-page hashes for the inline script and style blocks. The trial logs the number of distinct affected paths for each directive. A strict style policy is deliberate. A style attribute should produce a report and the typeset equations must still render. Unexpected non-style reports require review. Selectively replace inline styles or supply a reviewed hash or nonce before testing enforcement. Analytics delivery and custom origins on other hosts require separate checks.

These trial values are derived from the checkout. Never promote them automatically. No header or endpoint in this directory is deployed.
