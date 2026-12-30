// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/// @title THCCollection: the wallet's "Create an NFT collection" template (the same interface as ERC-721).
/// The creator can mint up to maxSupply items (0 = no limit), each with a short link (IPFS or https) to its picture
/// and description. Only the link is stored on chain, never the picture, and links are capped at 256 bytes. There is
/// no upgrade and no way to take an item back from its owner. Transfers are plain: no contract callbacks.
contract THCCollection {
    string public name;
    string public symbol;
    address public immutable creator;
    uint256 public immutable maxSupply;
    uint256 public totalSupply;

    mapping(uint256 => address) private _owner;
    mapping(uint256 => string) private _uri;
    mapping(address => uint256) public balanceOf;
    mapping(uint256 => address) public getApproved;
    mapping(address => mapping(address => bool)) public isApprovedForAll;

    event Transfer(address indexed from, address indexed to, uint256 indexed tokenId);
    event Approval(address indexed owner, address indexed approved, uint256 indexed tokenId);
    event ApprovalForAll(address indexed owner, address indexed operator, bool approved);

    constructor(string memory name_, string memory symbol_, uint256 maxSupply_) {
        require(bytes(name_).length > 0 && bytes(name_).length <= 64, "name 1 to 64 bytes");
        require(bytes(symbol_).length > 0 && bytes(symbol_).length <= 12, "symbol 1 to 12 bytes");
        name = name_;
        symbol = symbol_;
        maxSupply = maxSupply_;
        creator = msg.sender;
    }

    function supportsInterface(bytes4 id) external pure returns (bool) {
        return id == 0x01ffc9a7 || id == 0x80ac58cd || id == 0x5b5e139f; // ERC-165, ERC-721, ERC-721 metadata
    }

    /// Mint the next item (ids start at 1) to `to` with its link. Creator only.
    function mint(address to, string calldata uri) external returns (uint256 id) {
        require(msg.sender == creator, "only the creator mints");
        require(to != address(0), "no mint to the zero address");
        require(bytes(uri).length <= 256, "link at most 256 bytes");
        require(maxSupply == 0 || totalSupply < maxSupply, "collection is full");
        id = ++totalSupply;
        _owner[id] = to;
        _uri[id] = uri;
        balanceOf[to] += 1;
        emit Transfer(address(0), to, id);
    }

    function ownerOf(uint256 id) public view returns (address o) {
        o = _owner[id];
        require(o != address(0), "no such item");
    }

    function tokenURI(uint256 id) external view returns (string memory) {
        ownerOf(id);
        return _uri[id];
    }

    function approve(address to, uint256 id) external {
        address o = ownerOf(id);
        require(msg.sender == o || isApprovedForAll[o][msg.sender], "not allowed");
        getApproved[id] = to;
        emit Approval(o, to, id);
    }

    function setApprovalForAll(address operator, bool ok) external {
        isApprovedForAll[msg.sender][operator] = ok;
        emit ApprovalForAll(msg.sender, operator, ok);
    }

    function transferFrom(address from, address to, uint256 id) public {
        address o = ownerOf(id);
        require(o == from, "from is not the owner");
        require(to != address(0), "no transfer to the zero address");
        require(msg.sender == o || getApproved[id] == msg.sender || isApprovedForAll[o][msg.sender], "not allowed");
        delete getApproved[id];
        _owner[id] = to;
        unchecked { balanceOf[from] -= 1; }
        balanceOf[to] += 1;
        emit Transfer(from, to, id);
    }

    /// Same as transferFrom. Receivers are vault addresses and plain contracts; no callback is made.
    function safeTransferFrom(address from, address to, uint256 id) external { transferFrom(from, to, id); }
    function safeTransferFrom(address from, address to, uint256 id, bytes calldata) external { transferFrom(from, to, id); }
}
