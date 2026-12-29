// SPDX-License-Identifier: GPL-3.0-or-later
pragma solidity 0.8.24;

/// @title THC names: readable names like tim.thc that point to a HempCoin address.
/// @notice No owner, no admin, no upgrade. Prices and reserved names are fixed when the contract is created.
///         A reserved name is held for the creator only, who still pays the normal price to register it.
///         Fees stay locked in this contract forever: there is no function that sends coins out, so they are burned.
///         A name belongs to the account that registered it (for a thc1z vault: the first 20 bytes of its program)
///         and only that account can point it elsewhere or hand it on.
contract THCNames {
    struct Record {
        address owner;      // controller (a vault's 20 byte identity)
        uint64 expires;     // unix time the paid period ends
        uint64 registered;  // unix time this owner first registered it (for lookalike warnings)
        bytes target;       // scriptPubKey the name pays to (for example OP_2 <32 byte vault program>)
    }

    uint256 public constant YEAR = 365 days;
    uint256 public constant GRACE = 30 days;   // after expiry, only a renewal works for 30 days
    uint256 public constant MAX_YEARS = 10;

    uint256 public immutable price3;   // yearly price in satoshis for 3 character names
    uint256 public immutable price4;   // 4 characters
    uint256 public immutable price5;   // 5 or more characters

    mapping(bytes32 => Record) private records;
    mapping(bytes32 => address) private reservedFor;   // held for the creator until the creator registers it (paid)

    event Registered(string name, address indexed owner, bytes target, uint64 expires);
    event Renewed(string name, uint64 expires);
    event TargetChanged(string name, bytes target);
    event Transferred(string name, address indexed newOwner);

    constructor(uint256 p3, uint256 p4, uint256 p5, string[] memory reserved) {
        price3 = p3;
        price4 = p4;
        price5 = p5;
        // Reserved names are not given away: only the creator may register them, at the normal price.
        for (uint256 i = 0; i < reserved.length; i++) reservedFor[_key(reserved[i])] = msg.sender;
    }

    /// The account a name is held for (zero if it is not reserved).
    function reservedBy(string memory name) public view returns (address) {
        return reservedFor[_key(name)];
    }

    /// Lower case letters, digits and single hyphens inside; 3 to 32 characters. Reverts otherwise.
    function _key(string memory name) internal pure returns (bytes32) {
        bytes memory b = bytes(name);
        require(b.length >= 3 && b.length <= 32, "name length 3 to 32");
        for (uint256 i = 0; i < b.length; i++) {
            bytes1 c = b[i];
            bool ok = (c >= 0x61 && c <= 0x7a) || (c >= 0x30 && c <= 0x39) || c == 0x2d;
            require(ok, "only a-z 0-9 and -");
            if (c == 0x2d) require(i != 0 && i != b.length - 1 && b[i - 1] != 0x2d, "hyphen placement");
        }
        return keccak256(b);
    }

    function yearlyPrice(string memory name) public view returns (uint256) {
        uint256 n = bytes(name).length;
        if (n == 3) return price3;
        if (n == 4) return price4;
        return price5;
    }

    function price(string memory name, uint256 numYears) public view returns (uint256) {
        _key(name);
        return yearlyPrice(name) * numYears;
    }

    function available(string memory name) public view returns (bool) {
        bytes32 key = _key(name);
        if (reservedFor[key] != address(0)) return false;
        Record storage r = records[key];
        return r.owner == address(0) || block.timestamp >= uint256(r.expires) + GRACE;
    }

    function register(string memory name, bytes memory target, uint256 numYears) external payable {
        require(numYears >= 1 && numYears <= MAX_YEARS, "1 to 10 years");
        require(target.length > 0 && target.length <= 64, "target");
        bytes32 key = _key(name);
        Record storage r = records[key];
        require(r.owner == address(0) || block.timestamp >= uint256(r.expires) + GRACE, "name taken");
        require(msg.value == yearlyPrice(name) * numYears, "pay the exact price");
        if (reservedFor[key] != address(0)) {
            require(reservedFor[key] == msg.sender, "reserved");
            delete reservedFor[key];   // from now on it is a normal name
        }
        r.owner = msg.sender;
        r.expires = uint64(block.timestamp + numYears * YEAR);
        r.registered = uint64(block.timestamp);
        r.target = target;
        emit Registered(name, msg.sender, target, r.expires);
    }

    /// Anyone may pay to extend a name (a friend can renew it); it stays with its owner.
    function renew(string memory name, uint256 numYears) external payable {
        require(numYears >= 1 && numYears <= MAX_YEARS, "1 to 10 years");
        Record storage r = records[_key(name)];
        require(r.owner != address(0) && block.timestamp < uint256(r.expires) + GRACE, "not registered");
        require(msg.value == yearlyPrice(name) * numYears, "pay the exact price");
        uint256 from = r.expires > block.timestamp ? r.expires : block.timestamp;
        require(from + numYears * YEAR <= block.timestamp + MAX_YEARS * YEAR + YEAR, "too far ahead");
        r.expires = uint64(from + numYears * YEAR);
        emit Renewed(name, r.expires);
    }

    function setTarget(string memory name, bytes memory target) external {
        require(target.length > 0 && target.length <= 64, "target");
        Record storage r = records[_key(name)];
        require(r.owner == msg.sender && block.timestamp < r.expires, "not the owner");
        r.target = target;
        emit TargetChanged(name, target);
    }

    function transfer(string memory name, address newOwner) external {
        require(newOwner != address(0), "new owner");
        Record storage r = records[_key(name)];
        require(r.owner == msg.sender && block.timestamp < r.expires, "not the owner");
        r.owner = newOwner;
        r.registered = uint64(block.timestamp);
        emit Transferred(name, newOwner);
    }

    /// target is empty when the name is free or its paid period has ended.
    function resolve(string memory name) external view returns (bytes memory target, address owner, uint64 expires, uint64 registered) {
        Record storage r = records[_key(name)];
        if (r.owner == address(0) || block.timestamp >= r.expires) return ("", r.owner, r.expires, r.registered);
        return (r.target, r.owner, r.expires, r.registered);
    }
}
