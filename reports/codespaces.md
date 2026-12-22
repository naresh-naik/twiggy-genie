# GitHub Codespaces deployment

**Prompt** — Make the authenticated MCP endpoint reachable for a live evaluation using GitHub only. Keep paid overage disabled and the database private.

**Setup** — Created a two-core Codespace using the project configuration. The startup script generates a private database password and starts Compose. The application origin follows the forwarded HTTPS address.

**Debug record** — GitHub CLI lacked the codespace scope and returned 403. The browser dashboard showed an active workspace, but its editor repeatedly timed out. The initial external health request returned HTTP 302. That response fails the evaluation check. GitHub CLI device authorization was initiated to manage port forwarding. The local Docker daemon had stopped. Restarting Docker and the two existing containers restored port 8078.

**Verification** — The new tests/check_remote.py passed on the local Docker service and the separate native test server. It rejects redirects, checks anonymous rejection, issues a synthetic profile, lists eight typed tools and verifies an empty cart with the official MCP SDK. Run it from outside the Codespace before sharing the endpoint. The endpoint is session-dependent.
