// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/// @title THCToken: the wallet's "Create a Token" template.
/// A plain fixed supply token (QRC20, the same interface as ERC-20). The whole supply goes to the creator once, at
/// creation. There is no owner, no mint, no burn by anyone else, no pause and no upgrade: after creation nobody,
/// the creator included, can change the rules or the supply.
contract THCToken {
    string public name;
    string public symbol;
    uint8 public immutable decimals;
    uint256 public immutable totalSupply;

    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    event Transfer(address indexed from, address indexed to, uint256 value);
    event Approval(address indexed owner, address indexed spender, uint256 value);

    constructor(string memory name_, string memory symbol_, uint8 decimals_, uint256 supply_) {
        require(bytes(name_).length > 0 && bytes(name_).length <= 64, "name 1 to 64 bytes");
        require(bytes(symbol_).length > 0 && bytes(symbol_).length <= 12, "symbol 1 to 12 bytes");
        require(decimals_ <= 18, "decimals 0 to 18");
        require(supply_ > 0, "supply must be above 0");
        name = name_;
        symbol = symbol_;
        decimals = decimals_;
        totalSupply = supply_;
        balanceOf[msg.sender] = supply_;
        emit Transfer(address(0), msg.sender, supply_);
    }

    function transfer(address to, uint256 value) external returns (bool) {
        _move(msg.sender, to, value);
        return true;
    }

    function approve(address spender, uint256 value) external returns (bool) {
        allowance[msg.sender][spender] = value;
        emit Approval(msg.sender, spender, value);
        return true;
    }

    function transferFrom(address from, address to, uint256 value) external returns (bool) {
        uint256 a = allowance[from][msg.sender];
        if (a != type(uint256).max) {
            require(a >= value, "allowance too low");
            allowance[from][msg.sender] = a - value;
        }
        _move(from, to, value);
        return true;
    }

    function _move(address from, address to, uint256 value) private {
        require(to != address(0), "no transfer to the zero address");
        uint256 b = balanceOf[from];
        require(b >= value, "balance too low");
        unchecked { balanceOf[from] = b - value; }
        balanceOf[to] += value;
        emit Transfer(from, to, value);
    }
}
