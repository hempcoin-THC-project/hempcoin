# Build one transaction with N outputs to the vault and one THCB tag, the shape the same block bypass used.
import json, subprocess, sys
cli, vault, n, amount, tag = sys.argv[1].split(), sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
run = lambda *a: subprocess.check_output(cli + list(a), text=True).strip()
raw = run("createrawtransaction", "[]", json.dumps([{vault: float(amount)}, {"data": tag}]))
# layout with no inputs: version(8 hex) 00 02 <vault out> <data out> locktime(8 hex)
body = raw[12:-8]
spk_len = int(body[16:18], 16)
out1 = body[:16 + 2 + spk_len * 2]
out2 = body[len(out1):]
raw = raw[:10] + format(n + 1, "02x") + out1 * n + out2 + raw[-8:]
funded = json.loads(run("-rpcwallet=user", "fundrawtransaction", raw))["hex"]
signed = json.loads(run("-rpcwallet=user", "signrawtransactionwithwallet", funded))["hex"]
print(run("sendrawtransaction", signed))
