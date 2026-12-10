// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

// Medusa fuzzing harness for HempCoinBase. Test only; never deployed.
// The fuzzer calls the functions below in random order with random values, from random senders, moving time
// forward randomly. After every call it checks every property_ function; any false is a broken rule.

import {HempCoinBase} from "../HempCoinBase.sol";

contract Actor {
    address immutable owner = msg.sender;
    function exec(address target, bytes calldata data) external returns (bool ok) {
        require(msg.sender == owner);
        (ok, ) = target.call(data);
    }
}

contract HempCoinFuzz {
    HempCoinBase public token;
    Actor public guardian;
    Actor[3] public keys; // candidates for bridge and attester
    Actor[3] public users;
    Actor public outsider;

    // Ghost bookkeeping kept by the harness, independent of the contract.
    mapping(bytes32 => bool) public everMinted;
    uint256 public ghostMinted;
    uint256 public ghostBurned;
    bool public doubleMint;
    bool public mintByNonAttester;
    bool public outsiderSucceeded;
    bool public pauseBroke;
    bool public keysChangedEarly;
    uint256 public lastProposeAt;

    constructor() {
        guardian = new Actor();
        for (uint256 i = 0; i < 3; i++) { keys[i] = new Actor(); users[i] = new Actor(); }
        outsider = new Actor();
        token = new HempCoinBase(address(guardian), address(keys[0]), address(keys[1]), 1_000_000e8, "thc1");
    }

    function _bridge() internal view returns (Actor) { for (uint256 i = 0; i < 3; i++) if (address(keys[i]) == token.bridge()) return keys[i]; return keys[0]; }
    function _attester() internal view returns (Actor) { for (uint256 i = 0; i < 3; i++) if (address(keys[i]) == token.attester()) return keys[i]; return keys[1]; }

    // ---------------------------------------------------------------- honest and dishonest actions

    function requestMint(uint8 who, bytes32 txid, uint32 vout, uint8 to, uint64 amount) external {
        Actor a = who % 2 == 0 ? _bridge() : keys[who % 3];
        a.exec(address(token), abi.encodeCall(token.requestMint, (txid, vout, address(users[to % 3]), uint256(amount))));
    }

    function approveMint(uint8 who, bytes32 txid, uint32 vout, uint8 to, uint64 amount) external {
        Actor a = who % 2 == 0 ? _attester() : keys[who % 3];
        bool isAttester = address(a) == token.attester();
        bytes32 id = token.depositId(txid, vout);
        uint256 before = token.totalSupply();
        bool ok = a.exec(address(token), abi.encodeCall(token.approveMint, (txid, vout, address(users[to % 3]), uint256(amount))));
        if (ok) {
            if (everMinted[id]) doubleMint = true;
            if (!isAttester) mintByNonAttester = true;
            everMinted[id] = true;
            ghostMinted += token.totalSupply() - before;
        }
    }

    function requestThenApprove(bytes32 txid, uint32 vout, uint8 to, uint64 amount) external {
        _bridge().exec(address(token), abi.encodeCall(token.requestMint, (txid, vout, address(users[to % 3]), uint256(amount))));
        this.approveMint(0, txid, vout, to, amount);
    }

    function redeem(uint8 u, uint64 amount) external {
        Actor a = users[u % 3];
        uint256 before = token.totalSupply();
        bool ok = a.exec(address(token), abi.encodeCall(token.redeem, (uint256(amount), "thc1zq9p8m6d3k5g2x7c4v0n8w2l6r3t5y7u9i0o2p4")));
        if (ok) ghostBurned += before - token.totalSupply();
        if (ok && token.paused()) pauseBroke = true;
    }

    function transfer(uint8 from, uint8 to, uint64 amount) external {
        users[from % 3].exec(address(token), abi.encodeCall(token.transfer, (address(users[to % 3]), uint256(amount))));
    }

    function pause(bool on) external {
        guardian.exec(address(token), on ? abi.encodeCall(token.pause, ()) : abi.encodeCall(token.unpause, ()));
    }

    function setLimit(uint64 limit) external {
        guardian.exec(address(token), abi.encodeCall(token.setDailyMintLimit, (uint256(limit))));
    }

    function executeLimit() external {
        guardian.exec(address(token), abi.encodeCall(token.executeLimit, ()));
    }

    function proposeKeys(uint8 b, uint8 a) external {
        if (guardian.exec(address(token), abi.encodeCall(token.proposeKeys, (address(keys[b % 3]), address(keys[a % 3]))))) lastProposeAt = block.timestamp;
    }

    function executeKeys() external {
        address oldB = token.bridge();
        address oldA = token.attester();
        bool ok = guardian.exec(address(token), abi.encodeCall(token.executeKeys, ()));
        if (ok && (token.bridge() != oldB || token.attester() != oldA) && block.timestamp < lastProposeAt + 2 days) keysChangedEarly = true;
    }

    function cancel() external {
        guardian.exec(address(token), abi.encodeCall(token.cancelProposals, ()));
    }

    // An outsider tries every privileged call; none may ever succeed.
    function outsiderTries(uint8 k, bytes32 txid, uint64 amount) external {
        bytes memory data;
        if (k % 8 == 0) data = abi.encodeCall(token.requestMint, (txid, 0, address(outsider), uint256(amount)));
        else if (k % 8 == 1) data = abi.encodeCall(token.approveMint, (txid, 0, address(outsider), uint256(amount)));
        else if (k % 8 == 2) data = abi.encodeCall(token.pause, ());
        else if (k % 8 == 3) data = abi.encodeCall(token.unpause, ());
        else if (k % 8 == 4) data = abi.encodeCall(token.setDailyMintLimit, (uint256(amount)));
        else if (k % 8 == 5) data = abi.encodeCall(token.proposeKeys, (address(outsider), address(keys[2])));
        else if (k % 8 == 6) data = abi.encodeCall(token.executeKeys, ());
        else data = abi.encodeCall(token.transferFrom, (address(users[0]), address(outsider), uint256(amount) + 1)); // zero transfers move nothing and are allowed by ERC20
        if (outsider.exec(address(token), data)) outsiderSucceeded = true;
    }

    // ---------------------------------------------------------------- the rules

    function property_never_above_cap() external view returns (bool) { return token.totalSupply() <= token.MAX_SUPPLY(); }
    function property_supply_matches_ledger() external view returns (bool) { return token.totalSupply() == ghostMinted - ghostBurned; }
    function property_no_double_mint() external view returns (bool) { return !doubleMint; }
    function property_only_attester_mints() external view returns (bool) { return !mintByNonAttester; }
    function property_outsider_powerless() external view returns (bool) { return !outsiderSucceeded; }
    function property_pause_stops_redeem() external view returns (bool) { return !pauseBroke; }
    function property_keys_wait_two_days() external view returns (bool) { return !keysChangedEarly; }
    function property_limit_respected() external view returns (bool) { return token.availableToMint() <= token.dailyMintLimit(); }
    function property_keys_distinct() external view returns (bool) {
        return token.bridge() != token.attester() && token.bridge() != token.guardian() && token.attester() != token.guardian();
    }
    function property_balances_sum_to_supply() external view returns (bool) {
        uint256 s = token.balanceOf(address(outsider));
        for (uint256 i = 0; i < 3; i++) s += token.balanceOf(address(users[i])) + token.balanceOf(address(keys[i]));
        return s == token.totalSupply();
    }
}
