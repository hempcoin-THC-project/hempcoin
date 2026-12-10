// Compile THCBadges.sol for the THC (Qtum) EVM. Writes THCBadges.json with abi and bytecode.
const fs = require('fs');
const solc = require('solc');
const src = fs.readFileSync(__dirname + '/THCBadges.sol', 'utf8');
const input = {
  language: 'Solidity',
  sources: { 'THCBadges.sol': { content: src } },
  settings: { optimizer: { enabled: true, runs: 200 }, evmVersion: process.env.EVM || 'istanbul',
    outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object'] } } },
};
const out = JSON.parse(solc.compile(JSON.stringify(input)));
for (const e of out.errors || []) { console.error(e.formattedMessage); if (e.severity === 'error') process.exit(1); }
const c = out.contracts['THCBadges.sol'].THCBadges;
fs.writeFileSync(__dirname + '/THCBadges.json', JSON.stringify({ abi: c.abi, bytecode: c.evm.bytecode.object, compiler: solc.version(), evmVersion: input.settings.evmVersion }, null, 1));
console.log('ok', c.evm.bytecode.object.length / 2, 'bytes', solc.version());
