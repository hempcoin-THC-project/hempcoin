# Appendix H. The project's servers and websites, checked from outside

Part of the HempCoin (THC) chain audit, December 2026. Checked from a GitHub server with no access to the project's
machines (.github/workflows/audit-ports.yml and audit-live-network.yml on branch claude/audit), December 17, 2026.

## H.1 Open ports on the project's five servers

TCP ports 1 to 10,000 plus the node ports (36777, 36778, 36877, 36878) were scanned.

| Server | Open | Node RPC ports (36778, 36878) |
|---|---|---|
| seed1, seed2, seed3 | SSH (22), testnet peers (36877) | blocked |
| explorer | SSH (22), web (80, 443), testnet peers (36877) | blocked |
| play | SSH (22), web (80, 443) | blocked |

Nothing else is reachable. On every server the node's RPC port listens only on the machine itself, SSH accepts keys
only (no passwords) behind fail2ban, and a firewall allows only the ports above (project server checks, December 13).
Operating system security updates were installed on all five on December 16.

## H.2 Websites

| Site | TLS 1.0 and 1.1 | TLS 1.2 and 1.3 | Certificate valid until | http redirects to https |
|---|---|---|---|---|
| hempcoin.org | refused | accepted | April 15, 2027 | yes |
| explorer.hempcoin.org | refused | accepted | March 11, 2027 (renews itself) | yes |
| play.hempcoin.org | refused | accepted | March 10, 2027 (renews itself) | yes |

## H.3 Findings

| # | Finding | Status |
|---|---|---|
| H-1 | None of the three sites sends the standard browser protection headers: Strict-Transport-Security, Content-Security-Policy, X-Frame-Options and X-Content-Type-Options | OPEN: add to the web server settings (a few lines each) |
| H-2 | The explorer and play servers show their web server version | OPEN: turn off the version banner |
| H-3 | SSH is reachable from the whole internet (keys only) | Acceptable; a cloud firewall rule limiting SSH to known addresses would remove it |
