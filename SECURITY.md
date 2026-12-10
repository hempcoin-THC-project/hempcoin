# Security policy

## Reporting a problem

Please report security problems privately first, by email to **info@hempcoin.org** with the subject "Security". Include what you found, how to reproduce it, and what it could be used for. Give us time to fix it before telling anyone else. We will answer, keep you informed, and credit you publicly if you want.

Please do not open a public GitHub issue for a security problem.

HempCoin will never ask you for a seed phrase or a private key, never messages first, and runs no presale, airdrop or claim site.

## Scope

* The HempCoin node and wallet in `src/`: consensus, vaults, staking, the quantum canary, messaging, guarded vaults.
* THC on Base in `bridge/base/`: the token contract and the relayer and cosigner services.
* The explorer, agent server and tools in this repository.

## Status

The THC on Base bridge has had three rounds of in depth AI security review with static analysis, full coverage, mutation testing, fuzzing and a formal proof. Every finding is fixed and published: [security review](bridge/base/THC_Bridge_Security_Review.md), [threat model](bridge/base/THC_Bridge_Threat_Model.md), [hempcoin.org/security.html](https://hempcoin.org/security.html).

The chain and the bridge have not yet had an outside audit firm's sign off. That comes before mainnet, and its report will be published here.

Qtum's own security policy is kept in [doc/SECURITY.qtum.md](doc/SECURITY.qtum.md).
