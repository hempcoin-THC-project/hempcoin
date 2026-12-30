// node compile.js  (needs the solc 0.8.24 package; writes THCToken.json and THCCollection.json)
const solc = require('/home/claude/names/node_modules/solc'); const fs = require('fs');
for (const n of ['THCToken', 'THCCollection']) {
  const input = {language: 'Solidity', sources: {[n + '.sol']: {content: fs.readFileSync(__dirname + '/' + n + '.sol', 'utf8')}},
    settings: {evmVersion: 'shanghai', optimizer: {enabled: true, runs: 200}, outputSelection: {'*': {'*': ['abi', 'evm.bytecode.object', 'evm.methodIdentifiers']}}}};
  const out = JSON.parse(solc.compile(JSON.stringify(input)));
  (out.errors || []).forEach(e => console.error(e.severity, e.formattedMessage));
  const c = out.contracts[n + '.sol'][n];
  fs.writeFileSync(__dirname + '/' + n + '.json', JSON.stringify({compiler: solc.version(), evmVersion: 'shanghai', optimizer_runs: 200, abi: c.abi, bytecode: c.evm.bytecode.object, methods: c.evm.methodIdentifiers}, null, 1));
  console.log(n, 'bytecode bytes', c.evm.bytecode.object.length / 2);
}
