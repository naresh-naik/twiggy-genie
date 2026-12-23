# GitHub Codespaces deployment

**Prompt** — Make the authenticated MCP endpoint reachable for a live evaluation using GitHub only. Keep paid overage disabled and the database private.

**Setup** — Created a two-core Codespace using the project configuration. The startup script generates a private database password and starts Compose. The application origin follows the forwarded HTTPS address.

**Debug record** — GitHub CLI lacked the codespace scope and returned 403. The browser dashboard showed an active workspace, but its editor repeatedly timed out. The initial external health request returned HTTP 302. That response fails the evaluation check. GitHub CLI device authorization was initiated to manage port forwarding. The local Docker daemon had stopped. Restarting Docker and the two existing containers restored port 8078.

**Verification** — The new tests/check_remote.py passed on the local Docker service and the separate native test server. It rejects redirects, checks anonymous rejection, issues a synthetic profile, lists eight typed tools and verifies an empty cart with the official MCP SDK. Run it from outside the Codespace before sharing the endpoint. The endpoint is session-dependent.

## Authorization and regional retry

GitHub granted the CLI codespace scope. The account API listed an available workspace, resolving the original authorization error. The Central India tunnel service timed out during TLS setup. Stopped that workspace and provisioned a two-core West Europe workspace. GitHub reported Available there too, but the editor timed out and both listing ports and changing visibility failed on the regional TLS connection. The external health check still returned HTTP 302. The local Docker MCP check passed again.

**Decision** — Public access is unverified. Stop idle workspaces to save included compute. Keep the newer Twiggy MCP demo workspace for a retry from a network that can reach GitHub Codespaces tunnels. Verify the service inside the workspace, publish only port 8000 and rerun the remote test before sharing. No new machine or authorization is needed for this retry.

## Recovery attempt

The West Europe workspace transitioned from ShuttingDown through Starting to Available. The GitHub API worked, but SSH and the separate port visibility command failed at the regional tunnel service. A new tunnel still failed the TLS handshake. External health returned HTTP 302. Local MCP verification passed. The recovery command in tests/publish_demo.py passed mocked lifecycle and repository checks. Its live run remains blocked before publication. Retry from a connection that can reach GitHub Codespaces tunnels.

## Successful remote verification and restart limits

The regional connection recovered. The forwarded port was initially private and no container was listening. The noninteractive SSH session lacked CODESPACE_NAME. Passing the validated name to the startup script fixed the launch. Docker created the database and the web service, which verified 120 restaurants, 3,000 dishes and 40 intents. Only port 8000 was published.

The external root returned HTTP 200. The standalone check passed without a GitHub login, including anonymous rejection, fresh token issuance, eight typed tools and a cart read. Both test_mcp_live and test_live_chat_double_confirmation passed remotely in 15.78 seconds. They exercised all eight tools, cross-user isolation, replay rejection, cancellation and the two-step approval flow.

After a later idle shutdown, the endpoint returned 404. Restarting the Codespace restored its Available state, but the port redirected with 302 and CLI tunnel requests timed out again. Available alone does not establish public readiness. For a demo, run the following from the repository root with its Python dependencies and the owner's authenticated GitHub CLI, then check the URL immediately before evaluation.

```sh
python tests/publish_demo.py twiggy-mcp-demo-vxpwg4pgw7rhwwgw
```

## Recovery verified after idle shutdown

The next run of tests/publish_demo.py restored public access on port 8000. GitHub CLI reported the port as public. An external client received HTTP 200 from the web app and health endpoint. The anonymous MCP request was rejected as expected. A fresh profile received a token, discovered all eight typed tools and read its empty cart. The remote MCP lifecycle and chat double-confirmation tests both passed in 16.89 seconds. The configured 30-minute idle timeout still applies. Recheck health before evaluation.
