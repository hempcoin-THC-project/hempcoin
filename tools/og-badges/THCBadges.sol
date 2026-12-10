// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title HempCoin OG badges
/// @notice Free, non transferable badges for wallets that carried THC into the new chain.
///         Tier 1 "Genesis Holder": the address was paid in the THC genesis snapshot.
///         Tier 2 "Old Guard": the address held coins untouched since 2019 or earlier.
///         Any badge claimed before dayOneEndBlock also shows "Day One".
///         Eligibility is a Merkle tree of (hash160, tier) built from the public genesis list,
///         so nobody, including the deployer, can add or remove anyone after deployment.
///         Badges are soulbound (ERC-5192): they can never be sold or moved.
contract THCBadges {
    string public constant name = "HempCoin OG Badges";
    string public constant symbol = "THCOG";

    bytes32 public immutable merkleRoot;
    uint256 public immutable dayOneEndBlock;

    struct Badge { address holder; uint8 tier; uint64 mintBlock; }
    mapping(uint256 => Badge) private _badges;
    mapping(address => uint256) private _balance;
    mapping(address => mapping(uint8 => bool)) public claimed;
    uint256 public totalSupply;
    mapping(uint8 => uint256) public claimedPerTier;

    event Transfer(address indexed from, address indexed to, uint256 indexed tokenId);
    event Locked(uint256 tokenId);

    error NotEligible();
    error AlreadyClaimed();
    error Soulbound();
    error NoToken();

    constructor(bytes32 root, uint256 dayOneEnd) {
        merkleRoot = root;
        dayOneEndBlock = dayOneEnd;
    }

    /// @notice Claim your badge. Call from the address that held the coins.
    function claim(uint8 tier, bytes32[] calldata proof) external returns (uint256 tokenId) {
        if (claimed[msg.sender][tier]) revert AlreadyClaimed();
        bytes32 leaf = keccak256(bytes.concat(keccak256(abi.encode(msg.sender, tier))));
        if (!_verify(proof, leaf)) revert NotEligible();
        claimed[msg.sender][tier] = true;
        tokenId = ++totalSupply;
        _badges[tokenId] = Badge(msg.sender, tier, uint64(block.number));
        _balance[msg.sender] += 1;
        claimedPerTier[tier] += 1;
        emit Transfer(address(0), msg.sender, tokenId);
        emit Locked(tokenId);
    }

    function isEligible(address who, uint8 tier, bytes32[] calldata proof) external view returns (bool) {
        return !claimed[who][tier] && _verify(proof, keccak256(bytes.concat(keccak256(abi.encode(who, tier)))));
    }

    function _verify(bytes32[] calldata proof, bytes32 leaf) private view returns (bool) {
        bytes32 h = leaf;
        for (uint256 i = 0; i < proof.length; i++) {
            bytes32 p = proof[i];
            h = h < p ? keccak256(abi.encodePacked(h, p)) : keccak256(abi.encodePacked(p, h));
        }
        return h == merkleRoot;
    }

    // ERC-721 read functions

    function balanceOf(address owner) external view returns (uint256) { return _balance[owner]; }

    function ownerOf(uint256 tokenId) public view returns (address) {
        address o = _badges[tokenId].holder;
        if (o == address(0)) revert NoToken();
        return o;
    }

    function badge(uint256 tokenId) external view returns (address holder, uint8 tier, uint64 mintBlock, bool dayOne) {
        Badge memory b = _badges[tokenId];
        if (b.holder == address(0)) revert NoToken();
        return (b.holder, b.tier, b.mintBlock, b.mintBlock <= dayOneEndBlock);
    }

    /// @notice ERC-5192: every badge is locked forever.
    function locked(uint256 tokenId) external view returns (bool) { ownerOf(tokenId); return true; }

    function supportsInterface(bytes4 id) external pure returns (bool) {
        return id == 0x01ffc9a7 // ERC-165
            || id == 0x80ac58cd // ERC-721
            || id == 0x5b5e139f // ERC-721 metadata
            || id == 0xb45a3c0e; // ERC-5192
    }

    function tokenURI(uint256 tokenId) external view returns (string memory) {
        Badge memory b = _badges[tokenId];
        if (b.holder == address(0)) revert NoToken();
        bool dayOne = b.mintBlock <= dayOneEndBlock;
        string memory title = b.tier == 2 ? "Old Guard" : "Genesis Holder";
        string memory line = b.tier == 2 ? "Held THC untouched since 2019 or earlier" : "Carried THC into the new chain";
        string memory color = b.tier == 2 ? "#c9a227" : "#5f9334";
        string memory svg = string.concat(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><rect width="400" height="400" fill="#0f1410"/>',
            '<circle cx="200" cy="165" r="105" fill="none" stroke="', color, '" stroke-width="10"/>',
            '<text x="200" y="182" font-family="Arial" font-size="56" font-weight="bold" fill="', color, '" text-anchor="middle">THC</text>',
            '<text x="200" y="310" font-family="Arial" font-size="30" fill="#e8efe6" text-anchor="middle">', title, '</text>',
            dayOne ? '<text x="200" y="350" font-family="Arial" font-size="20" fill="#9fb59a" text-anchor="middle">DAY ONE</text>' : '',
            '<text x="200" y="385" font-family="Arial" font-size="14" fill="#6f826b" text-anchor="middle">#', _str(tokenId), '</text></svg>'
        );
        string memory json = string.concat(
            '{"name":"HempCoin ', title, ' #', _str(tokenId), '","description":"', line,
            '. Soulbound, it can never be sold or moved.","image":"data:image/svg+xml;base64,', _b64(bytes(svg)),
            '","attributes":[{"trait_type":"Badge","value":"', title, '"},{"trait_type":"Day One","value":"', dayOne ? 'Yes' : 'No',
            '"},{"trait_type":"Claimed at block","display_type":"number","value":', _str(b.mintBlock), '}]}'
        );
        return string.concat("data:application/json;base64,", _b64(bytes(json)));
    }

    // Transfers are blocked: badges are soulbound.
    function transferFrom(address, address, uint256) external pure { revert Soulbound(); }
    function safeTransferFrom(address, address, uint256) external pure { revert Soulbound(); }
    function safeTransferFrom(address, address, uint256, bytes calldata) external pure { revert Soulbound(); }
    function approve(address, uint256) external pure { revert Soulbound(); }
    function setApprovalForAll(address, bool) external pure { revert Soulbound(); }
    function getApproved(uint256) external pure returns (address) { return address(0); }
    function isApprovedForAll(address, address) external pure returns (bool) { return false; }

    function _str(uint256 v) private pure returns (string memory) {
        if (v == 0) return "0";
        uint256 j = v; uint256 len;
        while (j != 0) { len++; j /= 10; }
        bytes memory s = new bytes(len);
        while (v != 0) { s[--len] = bytes1(uint8(48 + v % 10)); v /= 10; }
        return string(s);
    }

    function _b64(bytes memory data) private pure returns (string memory) {
        bytes memory T = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        uint256 len = data.length;
        if (len == 0) return "";
        bytes memory out = new bytes(4 * ((len + 2) / 3));
        uint256 o;
        for (uint256 i = 0; i < len; i += 3) {
            uint256 a = uint8(data[i]);
            uint256 b = i + 1 < len ? uint8(data[i + 1]) : 0;
            uint256 c = i + 2 < len ? uint8(data[i + 2]) : 0;
            uint256 n = (a << 16) | (b << 8) | c;
            out[o++] = T[(n >> 18) & 63];
            out[o++] = T[(n >> 12) & 63];
            out[o++] = i + 1 < len ? T[(n >> 6) & 63] : bytes1("=");
            out[o++] = i + 2 < len ? T[n & 63] : bytes1("=");
        }
        return string(out);
    }
}
