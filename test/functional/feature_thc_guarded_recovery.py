#!/usr/bin/env python3
# Copyright (c) 2026 The HempCoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""THC guarded vault recovery records (build 22): the 24 words alone bring a guarded vault back.

A guarded vault's script holds other people's keys, so it cannot be derived from the words. When it is made, the
wallet writes a small encrypted record on chain that only its vault seed can read. A restore from the words finds
the record during the rescan, brings the vault back with its name and message channel, and the approvers' answers
still reach it. R1 to R8.
"""

from decimal import Decimal

from test_framework.test_framework import BitcoinTestFramework
from test_framework.util import assert_equal, wait_until_helper_internal


class ThcGuardedRecoveryTest(BitcoinTestFramework):
    def set_test_params(self):
        self.num_nodes = 2
        self.setup_clean_chain = True
        self.rpc_timeout = 240

    def skip_test_if_missing_module(self):
        self.skip_if_no_wallet()

    def mine(self, n):
        self.sync_mempools()
        addr = self.miner.getnewaddress()
        while n > 0:
            k = min(n, 1000)
            self.generatetoaddress(self.nodes[0], k, addr, sync_fun=self.no_op)
            n -= k
        self.sync_blocks()

    def run_test(self):
        n0, n1 = self.nodes
        for node, names in ((n0, ["owner", "miner", "friend"]), (n1, ["laptop", "sis"])):
            for name in names:
                node.createwallet(name)
        owner, self.miner, friend = (n0.get_wallet_rpc(x) for x in ("owner", "miner", "friend"))
        laptop, sis = (n1.get_wallet_rpc(x) for x in ("laptop", "sis"))
        addr = {}
        for name, w in (("owner", owner), ("friend", friend), ("laptop", laptop), ("sis", sis)):
            w.getnewvaultaddress()
            addr[name] = w.enablemessaging()["address"]
        wait_until_helper_internal(lambda: owner.getmessaginginfo()["pool_keys"] == 4, timeout=60)
        self.mine(2100)

        self.log.info("R1 a vault made before the wallet has coins: no record yet, and it says so")
        early = owner.createguardedvault([addr["laptop"]], [addr["sis"]], 1, 1, "Early")
        assert early["recovery_record"].startswith("missing"), early["recovery_record"]
        assert_equal(owner.listguardedvaults()["owned"][0]["recovery_record"], "missing")

        self.miner.sendtoaddress(owner.getnewvaultaddress(), 5000)
        self.mine(1)

        self.log.info("R2 publishvaultrecovery writes the missing record; asking again writes nothing new")
        r = owner.publishvaultrecovery()
        assert_equal([x["new"] for x in r], [True])
        self.mine(1)
        assert_equal([x["new"] for x in owner.publishvaultrecovery()], [False])

        self.log.info("R3 a vault made with coins writes its record at once")
        v = owner.createguardedvault([addr["laptop"]], [addr["sis"], addr["friend"], addr["laptop"]], 2, 1, "Savings")
        vault = v["address"]
        assert len(v["recovery_record"]) == 64, v["recovery_record"]
        self.mine(1)
        owned = {x["name"]: x for x in owner.listguardedvaults()["owned"]}
        assert owned["Savings"]["recovery_confirmations"] >= 1
        assert owned["Early"]["recovery_confirmations"] >= 1
        channel = owned["Savings"]["channel"]
        owner.sendtoaddress(vault, 1000)
        owner.sendtoaddress(early["address"], 50)
        self.mine(1)

        self.log.info("R4 other wallets cannot read the record (nothing appears in theirs)")
        assert_equal(friend.listguardedvaults()["owned"], [])
        assert_equal(self.miner.listguardedvaults()["owned"], [])

        self.log.info("R5 the owner loses the wallet; a restore from the 24 words brings both guarded vaults back")
        words = owner.getvaultphrase()
        n0.unloadwallet("owner")
        n0.createwallet(wallet_name="restored", blank=True)
        restored = n0.get_wallet_rpc("restored")
        restored.restorevaultphrase(words)
        restored.rescanblockchain()
        got = {x["name"]: x for x in restored.listguardedvaults()["owned"]}
        assert_equal(sorted(got), ["Early", "Savings"])
        restored.rescanblockchain()   # what the wallet app does when a guarded vault came back
        got = {x["name"]: x for x in restored.listguardedvaults()["owned"]}
        assert_equal(got["Savings"]["address"], vault)
        assert_equal(got["Savings"]["balance"], Decimal("1000"))
        assert_equal(got["Early"]["balance"], Decimal("50"))
        assert_equal(got["Savings"]["channel"], channel)
        assert_equal(got["Savings"]["approvers"], [addr["laptop"]])
        assert_equal(got["Savings"]["guardians"], [addr["sis"], addr["friend"], addr["laptop"]])
        assert_equal(got["Savings"]["required"], 2)
        assert got["Savings"]["restored"]
        assert len(got["Savings"]["recovery_record"]) == 64

        self.log.info("R6 the restored wallet can still move coins with the approver (same message channel)")
        dest = self.miner.getnewaddress()
        restored.guardedsend(vault, dest, 300, "after restore")
        wait_until_helper_internal(lambda: any(a["status"] == "pending" for a in laptop.listapprovals()), timeout=60)
        laptop.answerapproval([a for a in laptop.listapprovals() if a["status"] == "pending"][0]["id"], True)
        wait_until_helper_internal(lambda: restored.listapprovals()[0]["status"] == "sent", timeout=60)
        self.mine(1)
        assert_equal(self.miner.getreceivedbyaddress(dest), Decimal("300"))

        self.log.info("R7 the restore survives a restart")
        self.restart_node(0)
        self.connect_nodes(0, 1)
        for name in ("miner", "friend", "restored"):
            n0.loadwallet(name)
        restored = n0.get_wallet_rpc("restored")
        self.miner = n0.get_wallet_rpc("miner")
        assert_equal(sorted(x["name"] for x in restored.listguardedvaults()["owned"]), ["Early", "Savings"])

        self.log.info("R8 a record that arrives while the wallet is locked is read after unlock")
        restored.encryptwallet("test pass")
        n0.loadwallet("owner")   # the old copy of the same 24 words makes one more vault
        owner = n0.get_wallet_rpc("owner")
        third = owner.createguardedvault([addr["laptop"]], [addr["friend"]], 1, 2, "Third")
        assert len(third["recovery_record"]) == 64, third["recovery_record"]
        self.mine(1)
        restored.walletpassphrase("test pass", 60)
        assert_equal(sorted(x["name"] for x in restored.listguardedvaults()["owned"]), ["Early", "Savings", "Third"])


if __name__ == '__main__':
    ThcGuardedRecoveryTest(__file__).main()
