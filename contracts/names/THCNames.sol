// SPDX-License-Identifier: GPL-3.0-or-later
pragma solidity 0.8.24;

/// @title THC names: readable names like tim.thc that point to a HempCoin address.
/// @notice No owner, no admin, no upgrade. Reserved names are fixed when the contract is created: each is held for the
///         creator only, who still pays the normal price to register it.
///         Prices change only by a vote of THC locked in this contract (see propose / vote / execute / withdraw):
///         at most 2x up or down per vote, at most once every 180 days, 30 day votes, a quorum of locked THC.
///         Fees stay locked here forever. The only coins that ever leave are a voter's own locked votes, back to the voter.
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
    uint256 public constant GRACE = 90 days;   // after expiry, only a renewal works for 90 days (Tim, Dec 29: people do not open THC often)
    uint256 public constant MAX_YEARS = 10;

    uint256 public constant VOTE_PERIOD = 30 days;
    uint256 public constant MIN_GAP = 180 days;   // between two price changes
    uint256 public constant MAX_FACTOR = 2;       // a vote moves each price at most 2x up or down

    uint256 public price3;   // yearly price in satoshis for 3 character names
    uint256 public price4;   // 4 characters
    uint256 public price5;   // 5 or more characters
    uint256 public immutable quorum;        // locked THC (yes plus no, satoshis) a vote needs to count
    uint256 public immutable minProposal;   // THC the proposer locks as a yes vote
    uint256 public lastChange;              // when prices last changed (creation counts)
    uint256 public totalLocked;             // all votes currently locked; fees = balance minus this

    struct Proposal {
        uint256 p3;
        uint256 p4;
        uint256 p5;
        uint64 end;
        bool settled;
        bool passed;
        uint256 yes;
        uint256 no;
    }
    Proposal[] public proposals;
    mapping(uint256 => mapping(address => uint256)) public lockedOf;   // proposal => voter => locked satoshis
    mapping(uint256 => mapping(address => bool)) public votedYes;      // the side a voter took

    mapping(bytes32 => Record) private records;
    mapping(bytes32 => address) private reservedFor;   // held for the creator until the creator registers it (paid)

    event Registered(string name, address indexed owner, bytes target, uint64 expires);
    event Renewed(string name, uint64 expires);
    event TargetChanged(string name, bytes target);
    event Transferred(string name, address indexed newOwner);
    event Proposed(uint256 indexed id, uint256 p3, uint256 p4, uint256 p5, uint64 end);
    event Voted(uint256 indexed id, address indexed voter, bool yes, uint256 amount);
    event Settled(uint256 indexed id, bool passed);
    event Withdrawn(uint256 indexed id, address indexed voter, uint256 amount);

    constructor(uint256 p3, uint256 p4, uint256 p5, uint256 _quorum, uint256 _minProposal, string[] memory reserved) {
        require(p3 > 0 && p4 > 0 && p5 > 0, "prices");
        price3 = p3;
        price4 = p4;
        price5 = p5;
        quorum = _quorum;
        minProposal = _minProposal;
        lastChange = block.timestamp;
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

    // ---- price votes ----

    function proposalCount() external view returns (uint256) { return proposals.length; }

    function _within(uint256 oldP, uint256 newP) internal pure returns (bool) {
        return newP > 0 && newP <= oldP * MAX_FACTOR && newP * MAX_FACTOR >= oldP;
    }

    /// Start a 30 day vote on new yearly prices. Only one vote at a time; the proposer locks minProposal or more as yes.
    function propose(uint256 p3, uint256 p4, uint256 p5) external payable returns (uint256 id) {
        uint256 n = proposals.length;
        require(n == 0 || proposals[n - 1].settled, "a vote is open");
        require(_within(price3, p3) && _within(price4, p4) && _within(price5, p5), "at most 2x up or down");
        require(msg.value >= minProposal, "lock the minimum");
        id = n;
        proposals.push(Proposal(p3, p4, p5, uint64(block.timestamp + VOTE_PERIOD), false, false, 0, 0));
        emit Proposed(id, p3, p4, p5, uint64(block.timestamp + VOTE_PERIOD));
        _lock(id, true);
    }

    /// Lock THC for or against the open vote. More can be added later, on the same side.
    function vote(uint256 id, bool yes) external payable {
        require(id < proposals.length && block.timestamp < proposals[id].end, "vote not open");
        require(msg.value > 0, "lock some THC");
        _lock(id, yes);
    }

    function _lock(uint256 id, bool yes) internal {
        if (lockedOf[id][msg.sender] > 0) require(votedYes[id][msg.sender] == yes, "same side");
        votedYes[id][msg.sender] = yes;
        lockedOf[id][msg.sender] += msg.value;
        totalLocked += msg.value;
        Proposal storage p = proposals[id];
        if (yes) p.yes += msg.value; else p.no += msg.value;
        emit Voted(id, msg.sender, yes, msg.value);
    }

    /// After the 30 days anyone may settle a vote. It passes with more yes than no, the quorum, and 180 days since the
    /// last change; then new registrations and renewals use the new prices (years already paid are not touched).
    function execute(uint256 id) external {
        Proposal storage p = proposals[id];
        require(block.timestamp >= p.end, "vote still open");
        require(!p.settled, "settled");
        p.settled = true;
        if (p.yes > p.no && p.yes + p.no >= quorum && block.timestamp >= lastChange + MIN_GAP) {
            p.passed = true;
            price3 = p.p3;
            price4 = p.p4;
            price5 = p.p5;
            lastChange = block.timestamp;
        }
        emit Settled(id, p.passed);
    }

    /// After a vote ends, a voter takes back their own locked THC. Fees can never leave through here.
    function withdraw(uint256 id) external {
        require(id < proposals.length && block.timestamp >= proposals[id].end, "vote still open");
        uint256 amount = lockedOf[id][msg.sender];
        require(amount > 0, "nothing locked");
        lockedOf[id][msg.sender] = 0;
        totalLocked -= amount;
        (bool ok, ) = payable(msg.sender).call{value: amount}("");
        require(ok, "send failed");
        emit Withdrawn(id, msg.sender, amount);
    }

    /// target is empty when the name is free or its paid period has ended.
    function resolve(string memory name) external view returns (bytes memory target, address owner, uint64 expires, uint64 registered) {
        Record storage r = records[_key(name)];
        if (r.owner == address(0) || block.timestamp >= r.expires) return ("", r.owner, r.expires, r.registered);
        return (r.target, r.owner, r.expires, r.registered);
    }
}
