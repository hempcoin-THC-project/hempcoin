# THC on Base bridge: threat model

What we protect, who might attack it, what each part can do if it is stolen, and what stops it.

## What we protect

1. The THC locked in the bridge vault on the HempCoin chain. This backs every THC on Base.
2. The rule that THC on Base never exceeds THC locked (one for one backing).
3. People's ability to move THC both ways (no stuck funds).
4. People's ability to tell the real THC token from fakes.

## The parts and who holds them

| Part | Held by | What it can do alone |
| --- | --- | --- |
| Relayer key (Base) and vault owner key (HempCoin) | Bridge operator, its own server | Ask for mints, ask for releases. Nothing happens without the cosigner. |
| Attester key (Base) and vault approver key (HempCoin) | Cosigner, a different operator on a different server | Approve what the relayer asked. Can not start a mint or release on its own. |
| Guardian Safe on Base, 2 of 3 | Independent guardians on hardware wallets | Pause at once, lower the limit at once. Replace keys or raise the limit only after a public 2 day wait. Can never mint or move coins directly. |
| Vault guardians on HempCoin, 2 of 3 | Independent guardians on hardware wallets (never the relayer or cosigner) | Recover the vault only after its coins have rested 24 days. Disaster recovery only. |
| Watcher | Anyone, on another server | Read only. Raises alarms. |

## Attackers and what stops them

| Attacker | Goal | What stops it | Tested |
| --- | --- | --- | --- |
| Steals the relayer server | Mint unbacked THC on Base | Every mint needs the attester, which checks the deposit on its own two HempCoin nodes | Fake and inflated mints refused |
| Steals the relayer server | Pay itself from the vault | Every release needs the cosigner, which checks a final burn on two Base providers, the exact address and amount, the on chain marker, a capped fee, and that it was never paid | Thief release, replay, fake merge refused |
| Steals the relayer server | Drain the vault through fees | Fee capped at 0.05 THC per release, merges paid only from saved fees | Yes |
| Steals the cosigner server | Anything | The cosigner can only approve requests; the relayer key must ask first. Both servers must fall together | By design |
| Steals both servers | Mint up to the daily limit, empty the vault | Daily limit caps the Base damage; the watcher alarms and the guardians pause. Keep the daily limit small | Limit tested |
| Lying Base data provider | Invent a burn | Two independent providers must agree, finalized blocks only | Disagreement path in code |
| Isolates the cosigner's HempCoin node (fake chain) | Invent a deposit | Second HempCoin node elsewhere must agree, 500 confirmations for large deposits | Depth tested |
| Deep HempCoin reorganization | Undo a deposit after minting | Large deposits wait past the 500 block reorganization limit | Yes |
| Dishonest vault owner | Mislead guardians about the vault rules | Wallet rebuilds the vault script from the claimed rules and refuses a mismatch | Lying invite refused |
| Dishonest relayer operator | Add a second approver key of its own, or guardians it controls, to bypass the cosigner | The cosigner refuses to run unless it is the only approver and the guardians are exactly the agreed list | Both refused |
| Anyone | Freeze a redeem with a fake release marker | Markers count only in transactions that spend the vault's coins | Fake marker blocked nothing |
| Cosigner loses its disk | Pay a burn twice after a rebuild | Rebuild reads the wallet's write once record of everything signed, plus the chains | Replay after rebuild refused |
| Redeemer | Use refunds to burn through the daily limit | Contract accepts only vault address prefixes; refunds keep the 0.05 THC fee | Contract refusal tested |
| Captures 2 of 3 guardians on Base | Install their own keys and mint | Public 2 day wait, watcher alarm, cancel by the honest guardian is not possible with only 1 of 3, so the defense is the alarm plus people redeeming. Keep guardians on hardware wallets in different places | Alarm tested |
| Captures 2 of 3 vault guardians | Take the vault | Only after 24 days of no movement; the vault moves with every release, and the watcher sees any recovery. Hardware wallets, different places | By design |
| Spam | Jam the bridge | 1 THC minimum both ways, merge of small coins, daily limit | 16 deposit test |
| Fake token on Base | Trick buyers | One official address in the wallet binary, the website, CMC, CoinGecko, Basescan, X and Telegram; the website says any other is fake | Website built |
| Website hijack | Swap the official address | The wallet's built in address does not change with the website; registrar lock, DNSSEC, two factor, HSTS, content policy on bridge pages | Headers built |
| Phishing | Steal users' seed phrases | We never DM first, no claim site, no presale, no airdrop, stated everywhere | Copy built |

## What a stolen key can never do

* Mint THC on Base without a real, deep enough deposit, unless both bridge servers are taken.
* Pay out of the vault without a real final burn, unless both bridge servers are taken.
* Push supply on Base past 300M, ever.
* Freeze or move anyone's THC on Base (a pause stops minting and redeeming, never transfers).

## Residual risks we accept

* Both bridge servers taken at once: loss capped by the daily limit on Base and by how fast the guardians pause.
* 2 of 3 guardians taken: a 2 day public window to react.
* Bugs nobody has found yet: reduced by the independent review, a bug bounty, and starting with a small limit.
