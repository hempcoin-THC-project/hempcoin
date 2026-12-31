# HempCoin THC: Notes for Contract Developers

HempCoin runs Ethereum style smart contracts (from Qtum). Most contracts work as they do elsewhere. One rule
matters until the first planned upgrade after launch.

## The one rule: pay vaults only by letting them withdraw

**Send THC from a contract only to the caller (`msg.sender`). Never push THC to a stored vault identity.**

Why: a vault (thc1z, thc1r, thc1y, thc19) appears inside a contract as a 20 byte identity, the first 20 bytes of its
witness program. When a contract sends THC to that identity:

| Who receives | What happens today |
|---|---|
| The vault that called the contract (`msg.sender`) | Works. The coins land back in that vault (fixed in build 22, finding B22-2) |
| A different vault, by its stored identity | **The coins go to a key hash address nobody can spend and are lost** (finding B22-3) |
| An ordinary key hash address | Works as usual |

So write contracts the "pull" way:

* Record what each account is owed in contract storage.
* Let each account call a `withdraw()` function that sends its own balance to `msg.sender`.
* Do not loop over a list of addresses and send to each one (airdrops, payouts, refunds to others).

```solidity
mapping(address => uint256) public owed;

function withdraw() external {
    uint256 amount = owed[msg.sender];
    owed[msg.sender] = 0;
    payable(msg.sender).transfer(amount);
}
```

Tokens (QRC20) are not affected: a token transfer changes contract storage, it does not move THC. Only THC sent out
of a contract (`transfer`, `send`, `call{value:}`) is affected.

## When this changes

The fix is a chain record that maps a vault identity to its vault, so THC sent to any vault lands there. It is a
consensus change, so it will come as the first planned upgrade after launch: tried on the Seedling testnet first,
then switched on at a block height announced weeks ahead. Until that height, follow the rule above.

## More

* Full findings and tests: the chain audit, doc/hempcoin/audit/THC_Chain_Audit.md (B22-1 to B22-3).
* Questions: info@hempcoin.org. Security reports: hempcoin.org/.well-known/security.txt.
