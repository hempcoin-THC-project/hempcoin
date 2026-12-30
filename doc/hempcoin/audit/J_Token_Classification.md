# Appendix J. Token classification analysis: is THC a security?

Part of the HempCoin (THC) chain audit, December 17, 2026 (second pass: hemp law, payments outside hemp, bridge fee, website wording, scope).

**What this is, and what it is not.** This is the project's own legal analysis, prepared with AI help in the format an
exchange's legal team uses to review a token. It is **not a legal opinion**. No lawyer wrote it, reviewed it or
signed it, and no exchange or regulator has endorsed it. Exchanges do their own legal review of every asset. Some ask
for a memo from outside U.S. counsel as well; this document is built so a licensed lawyer can check it against the
sources and adopt it, change it or reject it with far less work than starting from nothing. Nothing here is legal,
tax or investment advice to anyone.

Every fact below comes from the chain's code, the snapshot data or the project's records. Section J.2 lists them.
Every legal source is a public document listed in J.13. Where we are unsure, we say so.

## J.1 Summary

| Question | Our view | How confident | What could change it |
|---|---|---|---|
| Is THC a security under U.S. federal law? | No. It fits the SEC's 2026 description of a digital commodity. | Fairly confident | Project promises about profits, a project treasury, or the project running most of the network after mainnet |
| Was the 2014 launch a securities offering? | No. It was a public mining launch with no sale by the project. | Confident, if the project's records hold | Evidence of a presale or of coins sold by the founder with promises |
| Is the carry over to the new chain a securities offering? | No. Address owners pay nothing and get the same asset on a new ledger. | Fairly confident | A requirement to pay or do something for the project to receive coins |
| Are staking rewards securities? | No. They are protocol staking rewards paid by the rules. | Confident | A project run staking service that decides for customers when and how much to stake |
| Are jackpot blocks a lottery? | No. Nothing is paid to enter. | Fairly confident | Selling tickets, entries or "jackpot cards" for money |
| Is the project a money transmitter? | No, as long as it never holds or moves other people's coins. | Fairly confident | Running the Base bridge or any custodial service itself |
| Can THC be listed in the EU? | Yes, with a MiCA white paper notified by a legal person or by the exchange. | Confident about the rule; the filer is open | Project has no legal entity today |
| Did the old website's payment pitch outside hemp create risk? | Yes. Adult use sales above the hemp limit are still federally illegal outside state medical programs, so offering payments to those sellers invites money laundering questions. | Confident | Removing the pitch, or limiting it to lawful hemp and medical licensees with a lawyer's review |
| Biggest open legal risk | The 55.8M THC from the old Bittrex exchange wallet that the snapshot spreads to everyone. The owner has decided to keep the spread (J.10); notice sent to Bittrex's estates, no objection as of December 17, 2026. | Moderate, lowered by the written notice | A claim from a Bittrex estate or its former customers |

The rest of this appendix explains each answer and shows the work.

## J.2 Facts relied on

1. **Launch.** HempCoin was created in November 2013 and launched publicly on BitcoinTalk in March 2014 by mining. The
   project's records show no premine, no presale, no ICO and no outside funding. (Whitepaper, section 01; Appendix C.7.)
2. **History.** THC later moved to a PIVX based proof of stake chain with the same supply, then in May 2019 to a Komodo
   asset chain where owners imported their old keys. Komodo's notaries last recorded that chain on January 7, 2026, at block 3,031,350. The snapshot is block 3,031,022, a block Komodo itself notarized (Appendix M).
3. **The new chain.** A fork of Qtum 30.3 (Bitcoin Core 30 based), adding post quantum vault addresses. Public testnet
   since December 2026; mainnet not yet launched.
4. **Carry over.** All 273,345,514.07657541 THC in the snapshot go to 690,127 addresses in blocks 1 to 229. Owners
   keep their own keys and claim by moving coins into a vault they control. No one is asked to pay, register or prove
   identity. (Snapshot file sha256 b7504fd3…b91a.)
5. **The pool.** 71,553,543.69 THC (26.18% of the new supply) from four sources is spread across all other addresses
   in proportion to balance: the old exchange wallet (55,816,211.39), a rewards pool (9,448,315.91), a reserve wallet
   (3,747,740.50) and old contract balances (2,541,275.90). The founders reward wallet from the Komodo era is part of
   the pool. Seven locked deposits in old rewards contracts (3,700,010 THC) went back to their depositors instead.
6. **No allocation to anyone.** No team, founder, investor, foundation or treasury allocation exists on the new chain.
   After the snapshot, new coins come only from block rewards to whoever stakes. (Appendix A.)
7. **Fixed rules.** Supply cap 300M. No vote, key or person can ever raise the 300M cap. No admin key, no blacklist,
   no way for anyone to freeze or move a person's coins, except the published rule based freeze of unmoved old style
   coins (Appendix A.4), which applies to everyone equally.
8. **Rewards.** 0.9 THC per staked block, halving every 7,884,000 blocks, plus jackpot blocks at fixed odds and caps.
   Staking needs no permission and no minimum beyond normal coin maturity. Fees go to stakers.
9. **Code.** Open source (GPLv3 as distributed) at github.com/hempcoin-THC-project/hempcoin. Anyone can run a node,
   stake, or fork the code.
10. **The project.** Led by its founder, Tim Renzetti. No legal entity is listed on the website today. The project
    does not sell THC, take money from buyers, run an exchange or hold user coins.
11. **Testnet block making.** On the testnet the project's three servers make about 99.6% of blocks (Appendix E).
12. **Planned items.** The whitepaper roadmap lists a phone wallet, wrapped THC on Base and Solana, "Exchange
    listings", and HempTRAC (hemp compliance records). The whitepaper states it is not an offer and makes no promise
    about the value of THC.

If any of these facts is wrong, the conclusions that rest on it may be wrong too.

## J.3 United States: securities law

### J.3.1 The rules that apply today

The test for an investment contract is still *SEC v. W.J. Howey Co.*, 328 U.S. 293 (1946): an investment of money,
in a common enterprise, with an expectation of profits from the efforts of others.

On March 17, 2026 the SEC published a Commission level interpretation of how the securities laws apply to crypto
assets (Release No. 33-11412, file S7-2026-09), and the CFTC joined it. It sorts crypto assets into five groups:
digital commodities, digital collectibles, digital tools, stablecoins and digital securities. Only the last group is a
security by nature. It replaced the SEC staff's 2019 "Framework for Investment Contract Analysis of Digital Assets".

Two limits matter:

* It is an interpretation, not a rule or a statute. A later Commission can change it, and courts are not bound by it.
* An asset in a non security group can still be sold as part of an investment contract. Classification looks at
  economic reality and can change as facts change.

Congress has not settled the question. The House passed the CLARITY Act in July 2025, but on September 15, 2026 the
Senate failed to take it up, 49 to 50, short of the 60 votes needed. A new Congress starts in January 2027.

### J.3.2 Does THC fit the description of a digital commodity?

The release describes a digital commodity as an asset that is tied to and gets its value from the programmatic
operation of a functional crypto system, with no built in economic rights such as passive yield or a claim on a
business's income, profits or assets.

| Feature in the release | THC | Fits? |
|---|---|---|
| Tied to a crypto system's programmatic operation | THC is the native coin: it pays fees, is the stake that makes blocks and is the reward the rules create | Yes |
| The system is functional | The chain runs; the testnet makes blocks, moves coins and enforces every rule (Appendix E). Mainnet is not yet live | Yes for the design; mainnet must launch working |
| No right to a business's income, profits or assets | Holding THC gives no claim on anyone. There is no business revenue to share | Yes |
| No passive yield | Staking rewards come only from taking part in block making, which the SEC treats as protocol staking (J.3.5). Simply holding THC earns nothing | Yes |
| Value from the system and from supply and demand | No project revenue, buyback, burn by the project or treasury affects value. Supply follows fixed rules | Yes |

Our view: THC fits the description of a digital commodity. The closest examples the SEC names in that group include
Bitcoin and Dogecoin, both proof of work coins with fair launches. THC's launch history is of the same kind.

### J.3.3 Howey, one transaction at a time

The question is asked about transactions, not about a coin in the abstract. These are the transactions that matter.

**(a) The 2014 launch.** Coins were created by mining, by anyone who ran the software. The project's records show no
sale of coins by the project and no money raised. With no investment of money paid to the project, the first Howey
element fails. *Risk:* weak records from 2013 and 2014. Keep any archive of the BitcoinTalk launch thread and early
announcements.

**(b) Later trading on exchanges, 2014 to 2023.** Buyers paid other sellers on exchanges, not the project. Under the
release, statements count only if the issuer made or authorized them and buyers saw them before or when they bought.
*Risk:* any old project statements that promised price growth, listings or profits. The project should collect and
review its old announcements, social posts and website copies, and be ready to show them.

**(c) The Komodo era rewards contracts, 2019 to 2026.** Users locked THC in on chain contracts to earn rewards.
Arrangements where people hand over coins to earn a return are the kind regulators look at most closely. What helps:
the contracts were on chain programs, they are closed, all 7 locked deposits were returned in full, and the new chain
has no such program. *Open:* who set the reward rates and who funded the rewards. A lawyer should look at this.

**(d) The carry over to the new chain.** Address owners pay nothing and do nothing for the project to receive their coins.
Claiming means moving coins into a vault the owner controls, and the small network fee goes to stakers, not to the
project. The release says an airdrop is outside the securities laws when recipients give the issuer no money, goods,
services or other consideration, and it covers airdrops to holders of another specified asset. The carry over is
closer still to a plain continuation: the same asset, the same balances in proportion, on a new ledger. No investment
of money, so no investment contract.

**(e) The pool spread.** Every address receives the same proportional increase, about 1.355 times. No one pays for
it, so it is not a sale. The securities question is easy here. The property question is not (J.10).

**(f) Staking rewards.** See J.3.5.

**(g) Buying THC on an exchange after mainnet.** The buyer pays a seller, not the project. The project does not sell
THC, holds no treasury that profits from price, and promises no work that would make THC rise in value. The question
left is whether buyers reasonably expect profits from the project's efforts. Section J.3.4 deals with that.

### J.3.4 "Efforts of others": the real test

The release says expectations of profit come from explicit promises of essential managerial work by the issuer, and
that detailed roadmaps with milestones and funding are more likely to create them, while vague plans likely will not.
It also says an investment contract ends once the promised essential work is done or is plainly abandoned, though
the issuer stays responsible for anything it did wrong before.

What points away from "efforts of others":

* **No one profits from the project's work except the people who own THC.** The founder has no allocation. The Komodo era founders
  reward wallet is spread to every carried over address with the rest of the pool. No treasury exists.
* **No one can steer the coin.** No admin key, no vote that can raise the cap, no ability to freeze or seize, no fee
  that flows to the project. The rules run without the project.
* **The essential work is done before mainnet.** The chain, the wallet and the claim are built and tested. After
  launch the network runs by its rules; further work (a phone wallet, a Ledger app) improves convenience and is the
  sort of ongoing, non essential work the release says does not keep an investment contract alive.
* **Open source.** Anyone can run, stake, audit or fork it.
* **Written disclaimers.** The whitepaper says it is not an offer and makes no promise about value.

What points toward it, and must be fixed:

1. **Block making after mainnet.** On the testnet the project's own servers make about 99.6% of blocks. If mainnet
   looks like that, a regulator could say the network depends on one team. Mainnet should launch with independent
   stakers, and the project should publish its own share of blocks and a plan to shrink it. (Finding N-1.)
2. **"Exchange listings" on the roadmap.** In past SEC cases, promises to get a token listed were treated as a sign
   that buyers were told to expect profit. Remove it from the roadmap or reword it as a plain technical item
   ("exchange integration guide published").
3. **HempTRAC.** A project run business service whose success is presented as a reason THC will be used or worth
   more looks like "efforts of others". Keep HempTRAC described as a separate service that uses the chain, never as a
   source of demand or value for THC.
4. **Commodity claims.** The whitepaper says the launch is what regulators "read as a commodity style coin". A third
   party profile says THC is in an "exclusive commodity class". No regulator has classified THC. Remove both.
   Suggested wording: "The project believes THC fits the description of a digital commodity in the SEC's March 2026
   interpretation. This is the project's own view; no regulator has ruled on THC."
5. **Word choice.** Avoid "bonus" and "returned to holders" for the pool (say "spread to every carried over address
   in proportion to its balance"). Never talk about price, gains or returns in public copy, which is already a
   project rule.

### J.3.5 Staking and cold staking vaults

In May 2025 SEC staff said protocol staking is not a securities transaction, and the 2026 release adopted that view at
the Commission level. It covers self staking with one's own coins, staking through a third party where the owner keeps
the keys, and custodial staking where the custodian does not decide whether, when or how much to stake.

THC staking fits:

* **Self staking.** Owners stake their own coins in their own wallet. The rules, not the project, set the reward.
* **thc19 cold staking vaults.** The owner keeps the spending key and gives a staking key to a staking node. The
  staking node cannot move the coins. This is staking through a third party with the owner keeping control.
* **Jackpot blocks.** They are part of the reward schedule in the rules, with fixed odds and caps, paid only for making
  blocks. They do not change the analysis.

*Limit:* if the project, or anyone, runs a staking service that takes custody and decides when and how much to stake
for customers, that service falls outside the release and needs its own review. The project runs none today.

## J.4 United States: commodity law

Because THC fits the SEC's digital commodity description, it is most likely a commodity under the Commodity Exchange
Act, and the CFTC joined the 2026 release. Practical effects: the CFTC's fraud and manipulation powers apply to THC
markets. Anyone running a futures or leveraged THC market needs CFTC compliance. The project must never make false or
misleading statements about THC, which would be fraud under either law.

## J.5 United States: money transmission (FinCEN)

FinCEN's 2019 guidance (FIN-2019-G001) says the person who accepts value from one person and moves it to another is a
money transmitter, and that this is judged by activity, not labels. Under it:

* **Writing and publishing the software** does not make the project a money transmitter.
* **Wallets where users hold their own keys** (unhosted wallets) are not money transmission. The THC wallet is one.
* **Staking with one's own coins** is use for one's own account, not transmission.
* **The faucet** hands out testnet coins with no value.

*Open item, the Base bridge.* Wrapped THC on Base is run by a relayer and a cosigner (bridge/base threat model). Each
redemption costs the user 0.05 THC. In the code (bridge/base/relayer/bridge.js) that amount pays the HempCoin network
fee for the release, which goes to stakers; any unused part stays in the bridge vault as savings for larger fees
later. The operator is never paid from it. The bridge page does not name the operator. A bridge operator that accepts
THC from users and sends wrapped tokens back may be a money transmitter, and state money transmission laws may apply
too, even with no fee. The owner's decision (December 17, 2026): the operator keeps nothing, and savings above a small
working amount are burned, so no one earns from the bridge; the bridge stays closed to the public until its operator
and registration question is reviewed. The wrapped token itself is a redeemable receipt for THC, which the SEC's 2026
release treats as outside the securities laws when the underlying asset is not a security. Before the bridge carries mainnet coins, a lawyer should review who operates it and
whether registration is needed. Until then the project should not operate it for the public.

## J.6 Lottery and gambling

A lottery needs three things: a prize, chance and consideration (payment to enter). Jackpot blocks have a prize and
chance, but no one pays to enter: a staker's coins are not spent or put at risk, and stakers who do not win lose
nothing. With no consideration, it is not a lottery under the usual U.S. test.

*Care points:* never sell entries, tickets or anything tied to jackpot odds. The roadmap item "jackpot cards" must not
involve payment for a chance at a prize. Some app stores and countries treat the words "jackpot", "lucky" and "mega"
as gambling marketing; public copy can say "bonus blocks" where that matters. The consensus rule names do not need to
change.

## J.7 Sanctions

The chain cannot block addresses, the same as Bitcoin. Sanctions duties fall on people and businesses, not on code:
exchanges screen their customers, and the project must not knowingly deal with sanctioned persons in anything it runs
(the website, faucet, any future bridge). The public ledger lets analytics firms trace THC once they support it
(Appendix C.5).

## J.8 Hemp law and the "THC" name

**Hemp law changed this year.** The 2018 Farm Bill made hemp (the plant with no more than 0.3% delta 9 THC) legal to
grow federally. Congress narrowed that definition in November 2025. The ban on synthetic and artificial THC type compounds in hemp goods took effect November 12, 2026, and a later law moved the new total THC limit and the 0.4 mg per
container cap to December 11, 2026. Hemp grown for fiber, grain and lawful products is still legal; most intoxicating
"hemp derived" THC products are not. HempTRAC, which keeps records for licensed growers, should be described only for
lawful hemp.

**Products above the hemp limit are still federally controlled.** Since April 2026 only FDA approved drugs and products under a qualifying state medical license are in Schedule III; adult use products above the hemp limit remain in Schedule I. A broader
rescheduling hearing has been held but no final decision has followed.

**What this means for the website.** The old home page invited payment processors to offer a low cost payment option to sellers outside lawful hemp, showed a payment gateway for that trade, and named six large companies in it as prospective partners. It did not claim any of them used THC. The December 17 redesign removed all of it. Payments to state licensed adult use sellers are proceeds of activity that is
still federally illegal. Exchanges and banks treat that as a money laundering risk, and an exchange's compliance team
may refuse to list a coin marketed for it. Recommended, and done on December 17: remove the payment pitch and the company names, or
limit it to lawful hemp businesses and say so plainly. Never name a company as a user or partner without its written
agreement.

**The name.** THC (the coin) is not a drug and the project sells no plant products. The ticker shares letters with
tetrahydrocannabinol, so some exchanges, banks and app stores may ask. The answer: THC is a general purpose coin with
a 2014 history; the project sells nothing that grows or that anyone consumes.

## J.9 European Union: MiCA

Under MiCA, THC is a crypto asset other than an asset referenced token or e money token (Title II).

* Seeking admission to trading in the EU requires a MiCA white paper, notified to a national regulator, by a legal
  person. A trading platform can also seek admission on its own initiative, and then the platform takes on those
  duties.
* New form and content rules for these white papers apply from December 23, 2025, and EU exchanges expect them.
* ESMA has said that where a crypto asset has no identifiable issuer, no white paper is required. THC began as a
  community launch, but the upgrade is led by an identifiable person, so the safe course is to assume one is needed.

What the project can do now, at no cost: draft a MiCA format white paper from the whitepaper and this audit, so an
EU exchange or a future project entity can notify it. The project has no legal entity, so it cannot notify one itself
today.

## J.10 Open legal risks, most serious first

**1. The old Bittrex exchange wallet (55,816,211.39 THC, 20.4% of the new supply). Serious.**
An exchange wallet normally holds its customers' coins. Bittrex's U.S. company went through bankruptcy in 2023
(District of Delaware, case 23-10598); its customer claim deadline passed on August 31, 2023, and unclaimed customer
funds were to pay other claims and regulatory fines. Bittrex Global wound down from December 2023. Its Liechtenstein
company is still processing withdrawals and charging monthly fees on unclaimed accounts in 2026, and it converted
smaller coins into ETH claims for its customers from January 2024. Its Bermuda company is in a separate court run
liquidation. So the Bittrex companies have wound down, but their estates still exist and still act for former
customers. Any of them, or former customers, could say the coins in that wallet were theirs.

**Owner's decision (December 17, 2026): keep the spread.** The owner's reasons: Bittrex has wound down and the wallet
has not moved since then; and leaving one address with about 20% of all THC, held by a party no one can identify or
reach, would cast a shadow over the project, because buyers and exchanges would always ask who controls it and whether
it could be sold all at once. That second point is a real listing concern too: exchanges look at how concentrated a
coin is, and a dormant 20% address with no known owner is hard to explain.

The remaining risk is a civil claim to the coins, not a securities issue. Steps that lower it, all at little or no
cost:

* **Written notice before mainnet** to the Bittrex Inc. plan administrator (through the Delaware case), Bittrex Global
  GmbH in liquidation (Liechtenstein) and the joint liquidators of Bittrex Global (Bermuda). The notice gives the
  address, the balance, what the snapshot will do, the mainnet date, and a date by which to reply. Keep every reply,
  or proof that no reply came. **Status: sent December 17, 2026, with replies requested by January 8, 2027. As of
  December 17, 2026 no estate has objected, and the project is proceeding with the spread. The notice commits the
  project not to start mainnet before January 9, 2027.**
* **Full public disclosure:** the address, the balance and the reason, on the Numbers page and in this audit.
* **Accurate words:** say "untouched since Bittrex wound down" and "spread to every carried over address in
  proportion to its balance". Do not say the coins were abandoned or that Bittrex is "gone": its estates still exist.
* **Plan of record: the spread goes ahead.** If a Bittrex estate objects before mainnet, the project will reconsider;
  leaving the coins at their own address is free only before genesis.

**2. The payment pitch outside hemp on the old website (removed December 17). High for listings.** See J.8. Easy to fix: it is website text.

**3. The rewards pool, reserve wallet and contract balances (16.3M THC). Moderate.**
Spreading project controlled wallets to everyone, including the founders reward wallet, helps the securities analysis
because it leaves no treasury. The risk is that someone was promised part of them. The project should confirm from its
records that no person or group has a claim to these coins, and write that down.

**4. Block making concentration after mainnet. Moderate (securities and reputation).** See J.3.4 item 1.

**5. Old public statements. Moderate until checked.** Collect and review old announcements for promises about price,
listings or profits (J.3.3 b and c).

**6. The freeze of unmoved old style coins. Low to moderate.** About three years' notice, a fixed date no earlier than
January 1, 2030, a published reason (quantum risk) and a rescue path for late owners (commit and reveal, into vaults only) make this defensible. It still takes away the use of coins.
Notice should be repeated widely and well before each stage (Appendix B).

**7. No legal entity. Practical.** Exchanges need someone to sign listing agreements, and MiCA needs a legal person.
Forming an entity limits personal liability but makes the project more identifiable as an issuer. This is a choice
for the owner with a lawyer.

**8. No terms of use or privacy policy. Practical.** The website, explorer, faucet and wallet have none. Exchanges and
EU users expect both. The faucet logs IP addresses to limit abuse, which an EU privacy policy must disclose.

**9. Tax. Unknown.** Every carried over address receives about 1.355 times its old balance. Whether any of that is income for its owner
depends on each country's rules. The project should not give tax advice and should say so.

## J.11 Answers to the questions listing teams ask

| Question | Answer |
|---|---|
| Was there an ICO, presale or private sale? | No, according to the project's records. Launched by public mining in 2014. |
| Team, founder or investor allocation? | None. The Komodo era founders reward wallet is spread to every carried over address. |
| Treasury or foundation that holds THC? | None after the snapshot. |
| Who receives new coins? | Only stakers who make blocks, by fixed rules. |
| Can anyone raise the supply? | No. No vote, key or person can ever raise the 300M cap. |
| Admin key, freeze, blacklist, upgrade key? | None. The only freeze is the published rule for unmoved old style coins. |
| Does holding THC pay anything? | No. Rewards are earned only by staking. |
| Does the project earn fees or revenue from THC? | No. Network fees go to stakers. The planned Base bridge charges 0.05 THC per redemption to pay the network fee; the operator keeps nothing and excess savings are burned (J.5). |
| Does the project promise price, returns or listings? | No. Public copy has no price or returns talk; the roadmap wording is being cleaned up. |
| Who runs the network? | Anyone with THC can stake. Testnet is concentrated on the project's servers; mainnet launches with outside stakers. |
| Is the code open and audited? | Open source, GPLv3. In house audit published (this report); self audited, continuing with each build. |
| Is the ledger traceable? | Yes. Fully public, no privacy features (Appendix C). |
| Known legal risks? | Listed in J.10, including the old exchange wallet. |
| EU white paper? | Draft available on request; filer to be agreed. |

## J.12 Actions before mainnet, in order

1. Send the written notices about the old exchange wallet to the three Bittrex estates and keep the replies (J.10 item 1).
2. Confirm in writing that no one holds a claim to the rewards pool, reserve wallet or contract balances.
3. Remove the commodity claims and change the roadmap and pool wording (J.3.4 items 2 to 5). On the website: the
   "Pool Coins Go Back to Holders" heading, "returned" in the FAQ, "exchange listings" in the roadmap and the "Where
   should THC trade first?" poll. On the Buy page, describe swapping on Base with any wallet rather than "the Coinbase
   app", so it does not read as a Coinbase listing.
4. Remove the payment pitch outside hemp and the company names from the home page (J.8, done December 17), and the "Industry
   Validation" list of food companies that "have already invested billions": it borrows other companies' names and
   reads as a reason to expect THC to grow.
5. Line up independent stakers for launch and publish the project's own block share.
6. Collect the project's old public statements from 2014 to 2026 and keep them on file.
7. Keep the Base bridge closed to the public until its operator and registration question is reviewed.
8. Draft a MiCA format white paper.
9. Publish terms of use and a privacy policy for the site, explorer, faucet and wallet.
10. When money allows, ask a U.S. lawyer to review this appendix. Reviewing a finished analysis costs far less than
   writing one.

## J.13 What this analysis does not cover

* **Countries other than the U.S. and the EU.** The UK, Singapore, Japan, South Korea, Hong Kong, Dubai and others
  each have their own rules, and an exchange based there will apply them. Proof of work and proof of stake coins with
  no issuer sales are usually treated like Bitcoin in those places, but that has not been checked here.
* **State securities and money transmission laws** in each U.S. state, including New York, where an exchange needs
  state approval to list a coin.
* **Tax** for the project or for anyone who owns THC.
* **The game (Bud Empire).** Its credits are play credits, not THC, and it is limited to ages 21 and up. If credits
  could ever be bought or cashed out, it would need its own gambling and consumer law review.

## J.14 Sources

* SEC, "SEC Clarifies the Application of Federal Securities Laws to Crypto Assets", press release 2026-30, March 17,
  2026: sec.gov/newsroom/press-releases/2026-30-sec-clarifies-application-federal-securities-laws-crypto-assets
* SEC, Commission interpretation, Release No. 33-11412, file S7-2026-09: sec.gov/files/rules/interp/2026/33-11412.pdf
* SEC Division of Corporation Finance, Statement on Protocol Staking Activities, May 29, 2025, and Commissioner
  Peirce's statement: sec.gov/newsroom/speeches-statements/peirce-statement-protocol-staking-052925
* SEC v. W.J. Howey Co., 328 U.S. 293 (1946)
* DLA Piper, "Senate fails to advance the CLARITY Act", September 22, 2026
* Orrick, "The CLARITY Act Stalls in the Senate", October 2, 2026, and "SEC Issues Interpretive Guidance on Crypto
  Asset Classification", April 3, 2026
* Davis Polk via Columbia Law School Blue Sky Blog, April 6, 2026
* FinCEN, FIN-2019-G001, "Application of FinCEN's Regulations to Certain Business Models Involving Convertible Virtual
  Currencies", May 9, 2019
* Regulation (EU) 2023/1114 (MiCA), Articles 5, 6 and 8, and ESMA questions and answers on white papers
  (esma.europa.eu)
* Coinbase, "Asset legal review" (help.coinbase.com)
* Federal Register 91 FR 22714 (April 28, 2026), DEA final rule on the Schedule III move; American Bar Association, rescheduling status update
* Vicente LLP, note on the federal hemp definition change (effective dates
  November 12 and December 11, 2026); Congressional Research Service Insight IN12620
* Axios, "Crypto customers leave money on the table in Bittrex bankruptcy", September 15, 2023; The Block, "Bittrex
  Global to wind down operations", November 20, 2023
* Project records: whitepaper, snapshot data, Appendices A to I of this audit
