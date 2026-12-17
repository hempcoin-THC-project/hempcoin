# Appendix C. Compliance facts for exchanges and analytics firms

Part of the HempCoin (THC) chain audit, December 2026. DRAFT. These are technical facts about the chain, not legal
advice or a legal opinion.

## C.1 A public, traceable ledger

* Every transaction, address and amount is public on the chain, as on Bitcoin. The chain has no mixing, no hidden
  amounts, no stealth addresses and no ring signatures.
* Post quantum vault addresses (thc1z, thc1y, thc19, thc1r) are ordinary public addresses. Only the signature type is
  new; they are as traceable as any Bitcoin address.
* An open block explorer with a public API: explorer.hempcoin.org (claims, jackpots, vault totals, the canary and
  migration countdowns, rich list).

## C.2 No one can control funds

* No admin keys, no blacklist and no way for anyone (including the project) to freeze, seize or move a person's coins.
* The only freeze is the published, rule based one for unmoved old style coins (appendix A.4), applied to everyone.
* Supply is fixed by code: at most 300M THC, and nobody receives coins except stakers (block rewards).

## C.3 Wallet messaging (off chain)

The node can relay short wallet to wallet messages, end to end encrypted with post quantum keys (ML-KEM-768 and
ML-DSA-44). Messages carry no value and are never written to the chain. They expire after 7 days, and every message
needs proof of work, with rate limits and size caps to stop spam. Every payment stays on the public ledger.

Planned: a node setting to turn message relay off, so exchange nodes can choose not to carry messages.

## C.4 Smart contracts and other components

* The chain runs Ethereum style smart contracts (from Qtum). Anyone can deploy a contract, including tokens. Tokens
  issued by others are not THC and are not covered by this report.
* THC on Base (a bridge to the Base network) is a separate component with its own security review and threat model
  (bridge/base in the code repository).

## C.5 Blockchain analytics coverage

Exchanges usually need their analytics provider to support a chain before they list it. The project will ask
Chainalysis, Elliptic and TRM Labs to add THC, and will give them node access, the address formats (see the exchange
integration guide) and this report. Status: not yet contacted.

## C.6 What exchanges handle themselves

Customer identity checks, sanctions screening, Travel Rule messages and transaction monitoring are the exchange's
own duties. THC is a standard public ledger, so the usual tools work once an analytics provider supports it.

## C.7 Project facts

* Founded 2013; public fair launch by mining in early 2014. No premine, presale, ICO or outside funding.
* Code: github.com/hempcoin-THC-project/hempcoin (GPLv3 as distributed).
* Contact: info@hempcoin.org (security reports: subject "Security").
