# Code signing policy

Free code signing provided by [SignPath.io](https://signpath.io), certificate by
[SignPath Foundation](https://signpath.org).

Until SignPath Foundation approves the project, HempCoin Windows builds are unsigned. Each release lists SHA256
checksums, and the builds are reproducible, so anyone can rebuild them from this repository and compare.

## What is signed

Only the Windows programs built from this repository by its own GitHub Actions workflow
(`.github/workflows/hempcoin-mainnet-release.yml`), for tagged mainnet releases:

* `hempcoin-qt.exe` (the HempCoin wallet)
* `hempcoind.exe` (the node)
* `hempcoin-cli.exe` (the command line tool)

Product name: HempCoin. Nothing built outside this workflow, and nothing from another project, is signed with this
certificate. Third party libraries are compiled into the programs from source by the same build.

## Team roles

| Role | Members | What they do |
|---|---|---|
| Committers and reviewers | Tim Renzetti (GitHub: hempcoin-THC-project) | Write or review every change before it is merged. Changes prepared with AI assistance are reviewed the same way |
| Approvers | Tim Renzetti (GitHub: hempcoin-THC-project) | Approve each signing request by hand, after checking the release build |

All team members use multi factor authentication on GitHub and on SignPath.

## Privacy

The HempCoin wallet and node connect to other HempCoin nodes on the peer to peer network to send and receive blocks
and transactions, which is how a cryptocurrency node works. They send no usage data, crash reports or analytics to
the project or to anyone else. This program will not transfer any information to other networked systems unless
specifically requested by the user or the person installing or operating it.

Privacy policy for the website, explorer and faucet: https://hempcoin.org/privacy.html

## Uninstalling

The Windows wallet is a zip file with no installer. To remove it:

1. In the wallet, turn off "Start HempCoin Core on system login" if you turned it on (Settings, Options). This removes
   its shortcut from your Startup folder.
2. Close the wallet and delete the folder you unzipped.
3. Optional: delete its settings in the Windows registry, `HKEY_CURRENT_USER\Software\HempCoin`.
4. Optional: delete its data folder, `%LOCALAPPDATA%\HempCoin` (older installs: `%APPDATA%\HempCoin`). **Back up
   your wallet or write down your 24 words first**, or the coins in it are lost.

## Reporting a problem

Security issues: see [SECURITY.md](SECURITY.md) or https://hempcoin.org/.well-known/security.txt. Problems with a
signed file: info@hempcoin.org.
