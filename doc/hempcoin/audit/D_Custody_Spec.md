# Appendix D. Custody spec: signing and checking vault payments without the node wallet

Part of the HempCoin (THC) chain audit, December 2026. For exchanges and custody providers that build and sign
transactions with their own systems. Every rule here was checked against a real spend made by the node
(test/thc/custody/test_vault_spend_spec.py, 11 of 11), with the hash written from scratch and the signature checked
by a separate verifier.

## D.1 Vault address (thc1z)

* Encoding: bech32m (BIP350), human readable part thc on mainnet (tthc on the test network), witness version 2,
  32 byte program. The address starts with thc1z because z encodes version 2.
* Program: SHA256 of the 1,312 byte ML-DSA-44 public key.
* Output script: 0x52 0x20 followed by the 32 byte program (OP_2, push 32 bytes).

Other vault types use the same encoding with another version: thc1r (version 3, hash vault, SLH-DSA-SHA2-128s),
thc1y (version 4, script vault), thc19 (version 5, cold staking vault).

## D.2 Spending a vault coin

1. Build the transaction as for any SegWit input (version 2, normal sequence and lock time).
2. Signature hash: exactly BIP143 (SegWit version 0) with SIGHASH_ALL, using as script code the output script
   0x52 0x20 <program> (serialized with its length byte 0x22) and the coin's amount in satoshis.
3. Sign the 32 byte hash, in raw digest order, with ML-DSA-44 (NIST FIPS 204, pure, external) and the context string
   "THC quantum vault v1" (20 ASCII bytes). The signature is 2,420 bytes. No sighash byte is added.
4. Witness: two items, the signature then the 1,312 byte public key. The input script stays empty.

A vault input weighs about 976 virtual bytes. Every node checks: exactly two witness items of these sizes, SHA256
of the key equals the program, and the signature verifies over the hash.

## D.3 Worked example and test vectors

* test/thc/custody/vault_spend_example.json: a complete spend with every value in hex: address, program, output script,
  amount, unsigned transaction, BIP143 preimage, signature hash, public key, signature and signed transaction.
* test/thc/custody/vault_verify.c: a short verifier (25 lines) using the ML-DSA-44 code the node ships (PQClean). It checks the
  example's signature, and fails if the hash, the amount or any output changes, or if the hash bytes are reversed.
* test/thc/custody/address_vectors.json: 38 mainnet address vectors (vault, hash vault, cold staking vault, legacy,
  P2SH and native SegWit), valid and corrupted, each with the node's own verdict. All upper case bech32m is valid;
  mixed case, a changed character, a missing character, the testnet prefix and the Bitcoin prefix are all refused.
* The ML-DSA-44 code matches all official NIST test vectors (audit report, checklist item 11).

## D.4 Notes

* Signing is deterministic: the same key and hash always give the same signature.
* Keys: any FIPS 204 ML-DSA-44 implementation works. The node wallet derives vault keys from its HD key by a published
  rule (audit report section 10), so a wallet backup or the 24 vault words recover every vault.
* Coins carried over from the old chain (created in blocks 1 to 229) may only be paid to vault outputs.
