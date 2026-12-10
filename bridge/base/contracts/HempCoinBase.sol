// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC20Permit} from "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import {Pausable} from "@openzeppelin/contracts/utils/Pausable.sol";

/// @title HempCoin (THC) on Base
/// @notice Every THC on Base is backed by one THC locked in the bridge vault on the HempCoin chain.
///         Proof of reserves: https://hempcoin.org/reserves.html
///
/// Hard rules, fixed in this contract:
///  * Minting takes two separate keys. The bridge asks for a mint for one HempCoin deposit; the attester,
///    run by a different person on a different machine, checks that deposit on the HempCoin chain itself
///    and only then lets the mint happen. Each deposit can mint once.
///  * Minting is limited to a daily amount that refills smoothly, so a stolen key can only do limited harm
///    before the guardian pauses.
///  * Total supply can never pass 300,000,000 THC, the HempCoin cap.
///  * Anyone can redeem: burn THC here and name a HempCoin address; the bridge releases the coins there.
///  * The guardian (a multisig) can pause at once and lower the daily limit at once. It can never mint,
///    burn or move anyone's coins. It can replace the bridge or attester keys, or raise the limit, only
///    after a public 2 day wait, and can cancel such a change at any time before it happens.
///  * No owner, no upgrade, no admin mint.
contract HempCoinBase is ERC20, ERC20Permit, Pausable {
    uint256 public constant MAX_SUPPLY = 300_000_000 * 1e8;
    uint256 public constant DELAY = 2 days;
    uint256 public constant MIN_AMOUNT = 1e8; // 1 THC, so dust can not spam the bridge in either direction

    address public immutable guardian;
    address public bridge;
    address public attester;

    uint256 public dailyMintLimit;
    /// The start every redeem address must have: "thc1" on mainnet. Only post quantum vault addresses are ever paid.
    bytes public addrPrefix;
    uint256 private mintCapacity; // what may be minted right now, as of lastRefill
    uint256 private lastRefill;

    /// HempCoin deposits already minted, keyed by keccak256(txid, vout).
    mapping(bytes32 => bool) public processed;
    /// Mints the bridge asked for and the attester has not yet approved: keccak256(to, amount).
    mapping(bytes32 => bytes32) public pendingMint;

    address public pendingBridge;
    address public pendingAttester;
    uint256 public pendingKeysAt;
    uint256 public pendingLimit;
    uint256 public pendingLimitAt;

    event MintRequested(bytes32 indexed id, bytes32 thcTxid, uint32 vout, address to, uint256 amount);
    event Minted(bytes32 indexed id, address indexed to, uint256 amount);
    event Redeem(address indexed from, string thcAddress, uint256 amount);
    event KeysProposed(address indexed bridge, address indexed attester, uint256 executeAfter);
    event KeysChanged(address indexed bridge, address indexed attester);
    event LimitProposed(uint256 limit, uint256 executeAfter);
    event LimitChanged(uint256 limit);
    event ProposalCancelled();

    error NotBridge();
    error NotAttester();
    error NotGuardian();
    error AlreadyProcessed();
    error NoSuchRequest();
    error OverDailyLimit();
    error OverCap();
    error BadAddress();
    error TooSmall();
    error NotReady();
    error NoTokensToContract();

    constructor(address guardian_, address bridge_, address attester_, uint256 dailyMintLimit_, string memory addrPrefix_)
        ERC20("HempCoin", "THC")
        ERC20Permit("HempCoin")
    {
        _checkKeys(guardian_, bridge_, attester_);
        guardian = guardian_;
        bridge = bridge_;
        attester = attester_;
        if (bytes(addrPrefix_).length < 2 || bytes(addrPrefix_).length > 8) revert BadAddress();
        addrPrefix = bytes(addrPrefix_);
        dailyMintLimit = dailyMintLimit_;
        mintCapacity = dailyMintLimit_;
        lastRefill = block.timestamp;
    }

    function decimals() public pure override returns (uint8) {
        return 8; // same as THC on its own chain, so amounts match exactly
    }

    modifier onlyGuardian() {
        if (msg.sender != guardian) revert NotGuardian();
        _;
    }

    function _checkKeys(address g, address b, address a) private pure {
        if (g == address(0) || b == address(0) || a == address(0) || b == a || b == g || a == g) revert BadAddress();
    }

    function depositId(bytes32 thcTxid, uint32 vout) public pure returns (bytes32) {
        return keccak256(abi.encode(thcTxid, vout));
    }

    /// How much can be minted right now. Refills at dailyMintLimit per 24 hours, never above dailyMintLimit.
    function availableToMint() public view returns (uint256) {
        uint256 refill = (dailyMintLimit * (block.timestamp - lastRefill)) / 1 days;
        uint256 avail = mintCapacity + refill;
        return avail > dailyMintLimit ? dailyMintLimit : avail;
    }

    function _settleCapacity() private {
        mintCapacity = availableToMint();
        lastRefill = block.timestamp;
    }

    // ------------------------------------------------------------------ bridge

    /// Step 1, bridge key: ask to mint for HempCoin deposit thcTxid:vout.
    function requestMint(bytes32 thcTxid, uint32 vout, address to, uint256 amount) external whenNotPaused {
        if (msg.sender != bridge) revert NotBridge();
        if (to == address(0) || to == address(this)) revert BadAddress();
        if (amount < MIN_AMOUNT) revert TooSmall();
        bytes32 id = depositId(thcTxid, vout);
        if (processed[id]) revert AlreadyProcessed();
        pendingMint[id] = keccak256(abi.encode(to, amount));
        emit MintRequested(id, thcTxid, vout, to, amount);
    }

    /// Step 2, attester key: after checking the deposit on the HempCoin chain, approve exactly what was asked.
    function approveMint(bytes32 thcTxid, uint32 vout, address to, uint256 amount) external whenNotPaused {
        if (msg.sender != attester) revert NotAttester();
        bytes32 id = depositId(thcTxid, vout);
        if (processed[id]) revert AlreadyProcessed();
        bytes32 want = pendingMint[id];
        if (want == bytes32(0) || want != keccak256(abi.encode(to, amount))) revert NoSuchRequest();
        uint256 avail = availableToMint();
        if (amount > avail) revert OverDailyLimit();
        if (totalSupply() + amount > MAX_SUPPLY) revert OverCap();
        processed[id] = true;
        delete pendingMint[id];
        mintCapacity = avail - amount;
        lastRefill = block.timestamp;
        _mint(to, amount);
        emit Minted(id, to, amount);
    }

    /// Burn THC here to receive the same amount, less the HempCoin network fee, at thcAddress (a thc1 vault address).
    function redeem(uint256 amount, string calldata thcAddress) external whenNotPaused {
        if (amount < MIN_AMOUNT) revert TooSmall();
        // No single redeem above one day of minting, so a refund of it can always be paid back in full.
        if (amount > dailyMintLimit) revert OverDailyLimit();
        bytes calldata a = bytes(thcAddress);
        if (a.length < 26 || a.length > 100) revert BadAddress();
        bytes memory p = addrPrefix;
        for (uint256 i = 0; i < p.length; i++) if (a[i] != p[i]) revert BadAddress();
        _burn(msg.sender, amount);
        emit Redeem(msg.sender, thcAddress, amount);
    }

    // ------------------------------------------------------------------ guardian

    function pause() external onlyGuardian {
        _pause();
    }

    function unpause() external onlyGuardian {
        _unpause();
    }

    /// Replace the bridge and attester keys after DELAY. Pass the current key to keep one of them.
    function proposeKeys(address newBridge, address newAttester) external onlyGuardian {
        _checkKeys(guardian, newBridge, newAttester);
        pendingBridge = newBridge;
        pendingAttester = newAttester;
        pendingKeysAt = block.timestamp + DELAY;
        emit KeysProposed(newBridge, newAttester, pendingKeysAt);
    }

    function executeKeys() external onlyGuardian {
        if (pendingKeysAt == 0 || block.timestamp < pendingKeysAt) revert NotReady();
        bridge = pendingBridge;
        attester = pendingAttester;
        pendingBridge = pendingAttester = address(0);
        pendingKeysAt = 0;
        emit KeysChanged(bridge, attester);
    }

    /// Lowering the daily limit is instant and cancels any pending raise. Raising it waits DELAY.
    function setDailyMintLimit(uint256 limit) external onlyGuardian {
        if (limit <= dailyMintLimit) {
            _settleCapacity();
            dailyMintLimit = limit;
            if (mintCapacity > limit) mintCapacity = limit;
            pendingLimitAt = 0;
            emit LimitChanged(limit);
            return;
        }
        pendingLimit = limit;
        pendingLimitAt = block.timestamp + DELAY;
        emit LimitProposed(limit, pendingLimitAt);
    }

    function executeLimit() external onlyGuardian {
        if (pendingLimitAt == 0 || block.timestamp < pendingLimitAt) revert NotReady();
        _settleCapacity();
        dailyMintLimit = pendingLimit;
        pendingLimitAt = 0;
        emit LimitChanged(dailyMintLimit);
    }

    /// Drop any pending key change and any pending limit raise.
    function cancelProposals() external onlyGuardian {
        pendingBridge = pendingAttester = address(0);
        pendingKeysAt = 0;
        pendingLimitAt = 0;
        emit ProposalCancelled();
    }

    // ------------------------------------------------------------------ safety

    /// Tokens sent to the contract itself would be lost forever, so refuse them.
    function _update(address from, address to, uint256 value) internal override {
        if (to == address(this)) revert NoTokensToContract();
        super._update(from, to, value);
    }
}
