# THC on Base bridge: security review

December 2026. Three rounds of in depth AI security review. Rounds 1 and 2 were done by the AI that helped write the code. Round 3 was done by a separate AI reviewer that had never seen the code or this report, together with a professional tool kit (static analysis, coverage, mutation testing, fuzzing and formal proof). This is not an outside audit firm's sign off; an outside audit comes before mainnet. Read the limits section.

## Scope

1. `contracts/HempCoinBase.sol`, the THC token on Base.
2. `relayer/bridge.js`, the relayer, cosigner and reserves services.
3. The guarded vault release path in the HempCoin wallet (`guardedsend`, approvals) as the bridge uses it.
4. The deposit path in the wallet (`sendtobase`) and the website redeem page.

## Method

Line by line review against the ways real bridges have been robbed: a single stolen key minting unbacked tokens (Ronin, Harmony, Multichain), forged or replayed messages (Wormhole, Nomad), fake deposits, amount and decimal errors, lying data providers, stuck funds, and admin powers that are bigger than advertised.

Then tests that try those attacks for real:
* 14 contract tests, including a fuzz test of 400 random actions by every role that checks after every step: no deposit mints twice, supply equals minted minus burned, never above 300M, never above the daily limit, and keys never change without the 2 day process.
* A full end to end run on a private HempCoin chain plus a local Base chain: deposit, two key mint, redeem, two signer release, then four attacks with a stolen relayer key, then the honest flow again.
* The wallet's guarded vault and messaging test suites.

## Findings

| # | Severity | Finding | Status |
| --- | --- | --- | --- |
| 1 | High | Minting needed only the relayer key, while releasing needed two. A stolen relayer key could mint a full day's limit of unbacked THC and sell it. | Fixed. Minting is now two steps: the bridge key asks, the attester key (run by the cosigner, a different person) checks the deposit on its own HempCoin node and approves. Tested: a made up deposit and an inflated real deposit were both refused, supply unchanged. |
| 2 | High | A stolen relayer key could build a release that pays a huge network fee. On a proof of stake chain the thief can stake and collect that fee, draining the vault. | Fixed. Approvers now see the fee of every request, computed from amounts the signatures commit to, and the cosigner refuses any fee above the 0.05 THC redeem fee. |
| 3 | Medium | Amounts were read as floating point numbers. Above about 90M THC a deposit could mint a few satoshis more or less than was locked. | Fixed. Every amount is read as exact text and converted to satoshis by hand. |
| 4 | Medium | A day based limit reset let a key holder mint the limit at 23:59 and again at 00:01, twice the limit in two minutes. | Fixed. The limit now refills smoothly over 24 hours and never exceeds one day's worth. |
| 5 | Medium | Lowering the limit in an emergency did not cancel an already proposed raise, which could then be executed. Key and limit proposals could not be cancelled. | Fixed. Lowering cancels a pending raise; `cancelProposals` drops any pending change. |
| 6 | Medium | The record of which burns were already paid lived only in the cosigner's file. | Improved. Each release now carries `THCR` + Base tx hash + log index on chain, and the cosigner requires it, so every payout is publicly matched to its burn. The cosigner's file is written atomically before it signs. Remaining: back up that file; a later explorer check can rebuild it from the chain. |
| 7 | Medium | The cosigner trusted one Base data provider. A lying provider could invent a burn. | Fixed when configured. `BASE_RPC2` names a second, independent provider; both must agree on the block and the event. Required for mainnet. |
| 8 | Medium | A forged mint request for a real deposit made the cosigner remember the deposit as refused, which blocked the honest request forever. Found by the end to end attack test. | Fixed. Refusals are remembered per exact request. |
| 9 | Medium | A declined release kept its coins reserved in the vault forever, so the bridge ran dry after a few attacks. Found by the end to end attack test. | Fixed in the wallet. Once too many approvers decline for a request to ever finish, it is marked declined and its coins are free again. |
| 10 | Low | Redeem failures from a down node were never retried. | Fixed. Temporary errors retry; only a bad address waits for a person. |
| 11 | Low | A deposit with two Base address tags was ambiguous. | Fixed. It is held for a person to return. |
| 12 | Low | Bech32 addresses typed in capitals would be declined. | Fixed. |
| 13 | Info | The guardian can replace both bridge keys after 2 days, which in effect lets a captured guardian mint after a public 2 day wait. The old comment said the guardian can "never mint". | Comment corrected. This is the price of being able to rotate a stolen key; the 2 day public wait plus cancel is the defense. Watch for `KeysProposed` events. |
| 14 | Info | A redeem to an address that is valid in form but unusable (for example a T address after Phase A) burns on Base and the release fails. | Open. Handled by a person today (refund by minting back). The website tells people to use a thc1 address. |
| 15 | Info | The guardian address is fixed forever in the contract. | Accepted. Use a Safe, whose owners can be rotated inside the Safe. |

No reentrancy exposure (the token makes no outside calls), no upgrade path, no owner, no admin mint. Permit replay is refused (tested).

## Test results

| Test | Result |
| --- | --- |
| Contract tests, incl. 400 step fuzz | 14 of 14 pass |
| End to end with four attacks | Mint 250 and 10, redeem 100 and 20 paid exactly; fake deposit refused; inflated deposit refused; release to the thief declined; replay declined; thief got 0; reserves 140.08 locked against 140 on Base |
| feature_thc_guarded.py, feature_thc_messaging.py | pass |

## Round 2: new angles

The second round attacked what the first did not: chain reorganizations, Base finality, the vault's recovery path, a cosigner fed a fake chain, fee exhaustion, stuck funds, bursts of traffic, monitoring, and a hijacked website.

| # | Severity | Finding | Status |
| --- | --- | --- | --- |
| 16 | High | The bridge vault's recovery path can bypass both bridge keys. In the first test setup the cosigner was the only guardian with a 1 day wait, so the cosigner alone could have taken the whole vault. | Fixed. The cosigner refuses to run unless the vault needs 2 or more of 3 or more guardians and a wait of 14 days or more. Launch setup: independent guardians, 2 required, the longest wait. Tested: the cosigner refused a weak vault. |
| 17 | High | The wallet trusted a vault owner's description of the vault when inviting a guardian or approver. A dishonest owner could claim 3 guardians and 24 days while the real script said 1 guardian and 1 day. This affected every guarded vault, not only the bridge. | Fixed in the wallet. An invite is accepted only if its claimed rules rebuild the exact vault script. Tested with a lying invite: refused. |
| 18 | Medium | A HempCoin reorganization up to the 500 block limit could undo a deposit minted at 120 confirmations. | Fixed. Deposits of 10,000 THC or more wait 500 confirmations, past the deepest possible reorganization. Tested. |
| 19 | Medium | Redeems were judged at 20 Base confirmations rather than Base finality. | Fixed. Both sides use Base finalized blocks, on both providers. |
| 20 | Medium | A cosigner whose HempCoin node is isolated and fed a fake chain could approve a fake deposit. | Fixed when configured. `THC_NODE2` names a second HempCoin node elsewhere; the deposit's block must be deep on both. Required for mainnet. |
| 21 | Medium | A redeem to an unpayable address (an old style T address, a typo that is still valid in form) burned the THC with no way back, because the bridge could not mint without a real deposit. | Fixed. Redeems pay only to post quantum vault addresses. Anything else is refunded on Base to the burner, after the cosigner checks the burn and that the address really is unpayable. A refund and a payout for the same burn exclude each other. Tested: 30 THC refunded; forged refunds of a paid redeem to the thief and to the burner both refused. |
| 22 | Medium | Many small deposits split the vault into many coins. A large redeem would then need more inputs than a release allows, and fees would exceed the redeem fee, so it could never be paid. | Fixed. The vault merges its 20 smallest coins when it holds more than 15. The cosigner approves a merge only if it pays only back into the vault, costs at most 0.5 THC, and is covered by fees saved from redeems (or an untagged donation). Tested: 19 coins merged into 1, reserves stayed backed; a payment to the thief disguised as a merge was refused. |
| 23 | Medium | Bursts of Base transactions could reuse a sequence number and fail. The cosigner marked those mints as done before they landed, so a deposit could get stuck. Found by the 16 deposit test. | Fixed. Both services count their own sequence numbers, and a failed approval is retried; the contract already makes a repeat mint impossible. |
| 24 | Low | Nobody would notice a guardian proposing new keys, a pause, or a reserves gap. | Fixed. New `watch` role alarms on all of them. Run it every few minutes on a machine of its own and wire it to a phone alert. Tested. |
| 25 | Low | The website had no HSTS, and the money pages could send data anywhere if a script were ever injected. | Fixed. HSTS on, and the four bridge pages only allow network calls to Base and the explorer. |
| 26 | Low | People could send THC to Base at an exchange deposit address that never credits it. | Fixed. The wallet's Send to Base screen warns. |

Round 2 tests: contract fuzz now runs 3 seeds of 500 actions each, including key changes and cancellations (16 of 16 pass). The full chain test now runs the launch vault setup with 7 attacks (fake mint, inflated mint, two forged refunds, release to the thief, replay, fake merge, lying invite), every one refused, and the honest flows (large deposit, redeem, refund, 16 small deposits, merge) all paid exactly. Wallet suites pass.

## Round 3: independent reviewer and the professional tool kit

A separate reviewer, given only the code and told not to read this report, attacked it and reported 17 findings. Every one was checked against the code, confirmed, and fixed.

| # | Severity | Finding | Status |
| --- | --- | --- | --- |
| 27 | Critical | The cosigner checked how many approvers and guardians the vault had, not who they were. An operator could add a second approver key of its own and spend without the cosigner, or name three guardians it controls. | Fixed. The cosigner refuses to run unless it is the vault's only approver and the guardians are exactly the agreed list (`BRIDGE_GUARDIANS`), none of them the relayer or the cosigner. The wallet now refuses invites listing the same key twice. Tested: an extra approver and a wrong guardian set were both refused. |
| 28 | High | If sending an approval returned an error, the cosigner forgot it had approved, even though the signatures may have gone out. A slow answer could then let the same burn be paid twice. | Fixed. An approval is recorded before any signature leaves, in both the cosigner and the wallet, and is never forgotten. It can only be sent again for the identical transaction. Approval records in the wallet are now write once. |
| 29 | High | Many large deposits in one block were each judged alone, so the 500 confirmation rule could be skipped. | Fixed. Every real deposit approved or waiting in the last 500 blocks counts together, whatever block it is in. Tested: three 90 THC outputs in one transaction, limit 200: only what stays under the limit went at 120 confirmations; the rest waited 500. |
| 30 | High | After losing its state file, the cosigner's rebuild missed releases it had signed that were not yet on chain. | Fixed. Rebuild first reads the cosigner wallet's own write once record of everything it signed. Tested: replay after a rebuild was refused. |
| 31 | Medium | Rebuild believed release markers in any transaction, so anyone could freeze a redeem by writing a fake marker. | Fixed. Only markers in transactions that spend the vault's coins count. Tested: a fake marker by an outsider blocked nothing. |
| 32 | Medium | The second HempCoin node only confirmed a block was deep, not that the deposit was in it. | Fixed. The deposit transaction must be byte for byte identical on both nodes, in the same block. |
| 33 | Medium | A brief node hiccup could turn into a permanent refusal and freeze a deposit or redeem. | Fixed. Only definite answers refuse; trouble with any data source means wait. An unknown burn is declined only after 2 hours. |
| 34 | Medium | A crash part way through a batch of mint requests lost the rest of the batch for good. | Fixed. Every new request is recorded first, then processed. |
| 35 | Medium | Two roles sharing one state file could overwrite each other's memory. | Fixed. Each role has its own file, the file records its role, and a lock allows one process per file. |
| 36 | Medium | Releases needing 7 or more inputs always cost more than the 0.05 THC fee and were always declined. | Fixed. The vault merges when it holds more than 6 coins, and a fee above 0.05 THC may draw on fee savings up to 0.5 THC. Tested. |
| 37 | Medium | Redeeming to a bad address and getting refunded could be repeated for free to use up the daily mint limit. | Fixed. The contract now accepts only addresses starting with the chain's vault prefix (thc1 on mainnet), and refunds keep the 0.05 THC fee. |
| 38 | Medium | A refund bigger than the daily limit could never be paid. | Fixed. The contract refuses any single redeem above the daily limit. |
| 39 | Medium | Cancelling an old release just as the cosigner approved it could freeze that redeem. | Fixed. The relayer reads the answer again right before cancelling, and a recorded approval can be sent again. |
| 40 | Low | A redeem naming the bridge vault itself was frozen. | Fixed. It is refunded. Tested. |
| 41 | Low | Stake rewards could be counted as deposits, and unripe ones picked for releases. | Fixed in both the cosigner and the wallet. |
| 42 | Low | Deposits that can not be minted (no tag, too small, too big) could never be sent back. | Fixed. New `return` command; the cosigner checks the payer, the amount and the marker, and the deposit can never be minted afterwards. Tested: 2.95 of 3 THC returned, a later mint request for it got nothing. |
| 43 | Low | Log queries were not split into chunks, which providers refuse over long ranges. | Fixed. |
| 44 | Info | Test overrides could be left on in production; watch did not alarm on unpause or cancel; "localhost" and "127.0.0.1" counted as two sources. | Fixed. Overrides only work on test chains; all guardian events alarm; hosts are compared properly. |

### Professional tool kit

| Check | What it does | Result |
| --- | --- | --- |
| Slither static analysis | Scans the contract for about 100 known classes of bugs | No medium or high findings. Lows are deliberate time delays or false alarms. |
| Coverage | Shows which code the tests exercise | 100% of lines, branches and functions |
| Mutation testing | Plants bugs one at a time and checks the tests catch each | 67 of 71 caught. The other 4 provably can not change behavior (for example "at least" in place of "more than" when clamping to the limit). The first run found 7, then 5 real gaps in the tests; each was closed with a new edge test. |
| Long fuzzing | Random actions by every role, rules checked after every step | 50,000 actions over 10 seeds plus 1,500 more, no rule broken |
| Formal proof (Z3) | Proves rules for every possible sequence of calls and inputs, not samples | 21 of 21 proven: supply never above 300M, minting never above the daily rate, keys always separate and set. A planted bug is caught. |
| Independent review | A reviewer that had never seen the code | 17 findings, all fixed above |
| Threat model and incident plan | Who could attack, what stops them, what to do when an alarm fires | Threat model published here; the incident runbook is kept private |

Round 3 chain test: 9 attacks (fake mint, inflated mint, two forged refunds, release to the thief, replay, fake merge, lying invite, fake marker with a state rebuild, replay after the rebuild), every one refused; vaults with an extra approver or a wrong guardian set refused; honest flows (large deposit, split deposit, redeem, two refunds, return, 8 small deposits, merge) all exact; reserves backed throughout.

## Limits of this review

* Rounds 1 and 2 were self review. Round 3's reviewer was separate but is the same kind of AI, so a paid human audit or a public audit contest still adds real value before large amounts are bridged.
* The Medusa and Echidna fuzzers could not run in this workspace; the long fuzz above uses a hand written fuzzer instead. Run Medusa with contracts/fuzz/HempCoinFuzz.sol before mainnet.
* The formal proof covers a model written line for line from the contract, not the compiled bytecode. Certora or Halmos on the bytecode would close that gap.
* No economic attack modelling of Base pools; not yet deployed on Base Sepolia.
* The C++ wallet and node code the bridge relies on belongs in the outside audit of the HempCoin chain.
* The cosigner's safety depends on it really being a different person on a different machine with its own HempCoin node (`-txindex=1`). If one person holds both keys, findings 1, 2 and 7 come back.

## Launch settings

Start with a small daily limit (for example 100,000 THC), raise it later through the 2 day process. Base guardian: a 2 of 3 Safe. Bridge vault: relayer as owner, cosigner as the only approver, exactly 3 agreed guardians (not the relayer or cosigner) set in BRIDGE_GUARDIANS, 2 required, 24 day wait. Token deployed with ADDR_PREFIX thc1. Relayer and cosigner: different people, machines and hosting, keys in files only they can read. Cosigner: two Base providers from different companies, its own HempCoin node with `-txindex=1` plus a second node elsewhere, its state file backed up. A small untagged donation into the vault as a merge buffer. The `watch` role on a third machine with phone alerts. Install with `npm ci` from the lock file. Pause first, ask questions after.
