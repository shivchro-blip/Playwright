# Security audit — AutoPlay web app, engine, runners and CI

Audited: `main` @ `48c8df5` (after #79), 29 Nov 2026. Approach: attacker's view of every entry point (sign-in, single
sign-on, REST API, runner API, the NiceGUI websocket UI, served run artifacts, the app's own browsers, outbound
integrations, files on disk, CI and dependencies). Each finding was proven against the code as it runs (a request, a
browser, a file on disk) and each fix is pinned by a test that fails on `main` (`tests/unit/test_security_hardening.py`,
`tests/unit/test_users_auth.py`). Nothing in these tests contacts a real cloud metadata service: a local page on
127.0.0.2 stands in for it.

## Verdict

**Two High and three Medium vulnerabilities found and fixed; no Critical. With this change merged there is no open
Critical or High finding.** Remaining items are Low/informational and need deployment settings, not code.

| Severity | Found | Fixed here | Open |
|---|---|---|---|
| Critical | 0 | — | 0 |
| High | 2 | 2 | 0 |
| Medium | 3 | 3 | 0 |
| Low | 3 | 3 | 0 |
| Informational / deployment | 6 | — | 6 (see below) |

## Findings fixed

### H1 — Stored XSS in the app's origin through run artifacts (High on Windows/macOS hosts)
- **Where:** `webapp/security.py` `RunArtifactHeadersMiddleware`.
- **What:** files under `/runs` that may hold attacker HTML (DOM snapshots of tested pages, Allure attachments, the
  built-in report) got `Content-Security-Policy: sandbox` only when the path contained `/allure-results/`,
  `/allure-report/data/attachments/` or `/report.html` spelled exactly. On Windows and macOS file names are
  case-insensitive (and Windows also takes `\` as a separator), so `/runs/<run>/Allure-Results/<id>-attachment.html`
  or `…/allure-results\<id>-attachment.html` served the same file with no sandbox.
- **Evidence:** the middleware answered `CSP=None` for `…/data/Attachments/…`, `…/Allure-Results/…`,
  `…/allure-results\…` and `…/REPORT.HTML` (sandbox only for the exact spellings).
- **Attack:** a page under test (or a test an editor points at a page they control) fails; its DOM snapshot holds a
  script. Anyone who can see the run (viewer role) sends an admin the case-variant link; the script runs as the admin in
  the app's origin (HttpOnly does not matter: same-origin requests carry the cookie) and can drive the REST API or the
  UI: change settings, delete runs, start runs, manage users. Viewer → admin.
- **Root cause:** a deny-list of folders, matched by exact string, for a file server whose file system does not
  compare names that way.
- **Fix:** the opposite rule: every document under `/runs` is sandboxed except the exact Allure report page
  (`/runs/<run>/allure-report/` or `…/index.html`), whose scripts the report needs. Another spelling of it is
  sandboxed too.

### H2 — SSRF to the cloud metadata service from the app's own browsers (High in cloud deployments)
- **Where:** `webapp/services/locator_check.py`, `page_scan.py`, `studio.py`.
- **What:** the locator check and the page scan (role **runner**, permission `check`) and the Studio (permission
  `record`) open any http(s) address typed into their "Page URL" field in a server-side Chromium and return a
  screenshot, the page title or a scan of it. Nothing kept them away from `169.254.169.254`, directly or through a
  redirect from an innocent-looking page.
- **Evidence (safe stand-in):** an internal-only page on 127.0.0.2 playing the metadata service, behind a redirect
  from 127.0.0.1: the locator check returned `title shown to the user: AccessKeyId FAKEKEY123 | screenshot bytes: 8614`.
- **Attack:** on a cloud VM with IMDSv1, a runner-role user types
  `http://169.254.169.254/latest/meta-data/iam/security-credentials/<role>` (or a URL that redirects there) and reads
  the instance's cloud credentials from the screenshot.
- **Root cause:** only the scheme was checked; Playwright routes do not see redirect hops.
- **Fix:** `webapp/services/outbound.py`: a typed address that is, or resolves to, a metadata/link-local address is
  refused before a browser starts; those browsers refuse such documents (pages and frames); and before a screenshot,
  a title, a scan or a pick goes back, every frame's final address is checked, so a redirect shows nothing either.
  Addresses of the sites under test are untouched.

### M1 — Open redirect after signing in (Medium)
- **Where:** `webapp/auth.py` `_safe_next` (the `next` of `/login` and `/login/sso`).
- **Evidence:** `_safe_next("/\\evil.example")` returned it unchanged; a browser resolves `/\evil.example` against the
  app to `https://evil.example/`. End to end, `POST /login` with that `next` answered `303 Location: /\evil.example`.
- **Attack:** a link to the real sign-in page sends the person, right after a real sign-in, to a look-alike page that
  asks for the password again.
- **Fix:** `next` must be a path of the app: no `\`, no control characters (browsers drop tabs and line breaks),
  no `//`, no scheme or host.

### M2 — Secret files readable by every account on the machine (Medium on shared hosts)
- **Where:** `webapp/services/env_config.py` (.env), `users.py` (users.json, session key), `runners.py`.
- **Evidence:** a `.env` made private (`chmod 600`) was `0o644` after one Settings save; `users.json` (password and token
  hashes) and `runners.json` were created `0o644`; the session key was written, then `chmod 600`.
- **Attack:** another local account reads `.env` (API keys, webhook URLs, issue-tracker tokens), the password hashes
  for offline cracking, or the session key during its first moment (forged sessions = any user, admin included).
- **Root cause:** atomic saves through a plain temporary file, which gets default permissions.
- **Fix:** `webapp/services/private_files.py`: a save keeps the file's permissions (a private `.env` stays private);
  `users.json`, `runners.json` and the session key are this account's only (`0600`), the key from its first byte.

### M3 — Account takeover through single sign-on name matching (Medium, configuration-dependent)
- **Where:** `webapp/services/users.py` `sso_user`, `webapp/auth.py` SSO callback.
- **What:** a single sign-on whose name claim equals an existing local account signed in as that account, with its
  role. The default name claim is `email`; providers that do not verify emails (or let people choose them, the
  "nOAuth" pattern of multi-tenant setups) could hand someone an admin's account.
- **Fix:** an account that has a local password is only used by single sign-on when the provider vouches for the name
  (a claim other than `email`, or `email_verified: true`). Accounts created by single sign-on are unchanged, and the
  person keeps signing in with the password otherwise, so no one is locked out.

### L1 — Clickjacking (Low)
No page sent `X-Frame-Options`; another site could frame the app (the local no-login app above all) and trick a click
onto Run or Delete. Now `DENY` for the app and `SAMEORIGIN` under `/runs` (the Allure report frames its attachments).

### L2 — Two save handlers trusted the permission check made when their dialog opened (Low)
Automations and runner labels saved without checking again; someone whose role was lowered while the dialog was open
could still save. Both check again.

### L3 — GitHub Actions pinned by movable tags (Low, supply chain)
`checkout`, `setup-python`, `cache` and `upload-artifact` are pinned to commit SHAs (v5.1.0, v6.3.0, v5.1.0, v5.0.0).

## Verified sound (attacked, held)

- **Sign-in:** scrypt hashes, constant-time comparison, a dummy hash for unknown names (no user enumeration by timing or
  message), throttling per name and per address, session cleared at sign-in (no fixation), 12-hour signed HttpOnly
  SameSite=Lax cookie, `Secure` behind https; API and runner tokens are 256-bit, stored as SHA-256 hashes.
- **Single sign-on:** authorization code with PKCE (S256), state and nonce compared in constant time, issuer, audience,
  `azp`, expiry checked; the ID token comes from the token endpoint over TLS (OpenID Connect Core 3.1.3.7).
- **Authorization:** every REST route requires a permission, scoped grants checked per system and environment; UI
  actions are guarded where their editors open, and NiceGUI only accepts events for elements rendered for that user.
  Settings can write only a fixed list of typed run settings (no secrets, no `SECRET_COMMAND`, no
  `RANDGEN_ALLOW_UNSAFE_CODE`), so an app admin cannot turn Settings into command execution.
- **CSRF / DNS rebinding:** Origin check on HTTP and the websocket, Host allow-list.
- **Runner API:** token on every call, a runner only touches the run it claimed, upload size limits, zip extraction
  refuses links, absolute paths and `..`; the agent refuses plain http to a remote server.
- **Injection:** SQL is parameterised; every subprocess gets an argument list (git refs validated, vault names
  validated); no `eval`/`pickle`/YAML loading; scripts sent to the browser carry only numbers, booleans and
  JSON-escaped text; no raw HTML in the UI, help Markdown sanitised; Excel uploads refuse DTDs; outbound integrations
  refuse metadata addresses (#79).
- **Secrets:** none committed; run options cannot carry credentials; secrets are masked in run output and the context log.
- **Dependencies:** hash-locked install (2 035 hashes), `pip-audit`: no known vulnerabilities; CI token `contents: read`,
  no `pull_request_target`.

## Informational — deployment, not code

| Item | Recommendation |
|---|---|
| Test runs browse wherever the tests say (that is the product). | Run the app and its runners in a network segment without access to sensitive internal services; on cloud VMs require IMDSv2 (hop limit 1) or block 169.254.169.254 for the runner account. |
| Chromium's debug port (pause on failure) listens on 127.0.0.1. | On a machine shared with untrusted accounts, don't use pause on failure. |
| Signed-cookie sessions end on their own after 12 h; signing out clears the browser's copy only. | Disable a user (checked on every request) to cut a stolen session short. |
| A remote runner receives the login values of the runs it claims (over https). | Give runner tokens only to machines you trust; revoke unused ones. |
| `requirements-dev.txt` (lint/audit tools in CI) is pinned by version, not hash. | Acceptable (read-only CI token); hash it if CI ever gets secrets. |
| Branch protection on `main`. | Require Lint, the three Tests jobs and Dependency audit before merging. |

## Verification

| Suite | Before (`main`) | After |
|---|---|---|
| New security tests (`test_security_hardening.py`) | 16 of 27 fail (the vulnerable paths) | 27 passed |
| Open redirect end to end (`/login`) | `Location: /\evil.example` | `Location: /` |
| Unit | 850 passed | 878 passed |
| End-to-end (4 workers) | 161 passed | 161 passed |
| Lint (CI config), AutomationLite check | pass | pass |
