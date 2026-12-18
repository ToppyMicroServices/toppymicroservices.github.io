# Public page browser checks

Use Node 22 or later and a sandboxed Google Chrome stable installation. The browser uses an empty profile. The driver connects to an ephemeral loopback server. Routes outside that origin are blocked. The test never submits analytics or CSP reports to an external service.

Run from this directory.

    node --test server.test.cjs
    npm ci --ignore-scripts --no-audit --no-fund
    node check.cjs

The test probes the homepage, the research pages, the RFC indexes and both language versions of each RFC drill. For older drills it samples one multiple-choice question when available and checks the answer table where supported. For data-driven drills it exercises every question and checks scoring, opt-in state restoration and opt-out at both clean and file URLs in a narrow viewport. It disconnects the server and puts Chrome offline to check a cached lesson and the uncached fallback. A desktop profile cannot demonstrate installation on a phone.

The loopback server adds a Content-Security-Policy-Report-Only header for each measured page. It uses per-page hashes for the inline script and style blocks. The trial logs the number of distinct affected paths for each directive. A synthetic inline style on a separate test page must trigger a report. All measured pages must be free of inline style attributes. The theory page alone includes four fixed style hashes for the bundled MathJax 3.2.2. It inserts an SVG stylesheet and three context-menu stylesheets, even though the page disables the menu render action. After typesetting, the test verifies all four digests and checks that the equations render. If any digest changes, review the library and generated CSS before updating the hashes. Any report on the measured pages fails the check. Analytics delivery and custom origins on other hosts require separate checks.

These trial values are derived from the checkout. Never promote them automatically. No header or endpoint in this directory is deployed.
