#!/usr/bin/env python3
# Copyright (c) 2026 The HempCoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""THC guarded vaults and the scam shield.

Owner plus one approver moves coins; guardians recover after the coins rest; ordinary sends never touch
guarded coins; approval requests and signatures travel as encrypted messages between two nodes.
"""

from decimal import Decimal

from test_framework.test_framework import BitcoinTestFramework
from test_framework.util import assert_equal, assert_greater_than, assert_raises_rpc_error, wait_until_helper_internal

BLOCKS_PER_DAY = 2700


class ThcGuardedTest(BitcoinTestFramework):
    def set_test_params(self):
        self.num_nodes = 2
        self.setup_clean_chain = True
        self.rpc_timeout = 240

    def skip_test_if_missing_module(self):
        self.skip_if_no_wallet()

    def mine(self, n, node=0):
        self.sync_mempools()
        addr = self.miner.getnewaddress()
        while n > 0:
            k = min(n, 1000)
            self.generatetoaddress(self.nodes[node], k, addr, sync_fun=self.no_op)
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

        self.log.info("Fund the owner")
        self.mine(2100)
        self.miner.sendtoaddress(owner.getnewvaultaddress(), 5000)
        self.mine(1)

        self.log.info("Create a guarded vault: laptop approves, 2 of sis, friend, laptop recover after 1 day")
        v = owner.createguardedvault([addr["laptop"]], [addr["sis"], addr["friend"], addr["laptop"]], 2, 1, "Savings")
        vault = v["address"]
        assert vault.startswith("qcrt1y") or vault.startswith("thc1y"), vault
        assert_equal(len(v["invited"]), 3)
        wait_until_helper_internal(lambda: len(sis.listguardedvaults()["guarding"]) == 1, timeout=60)
        assert_equal(laptop.listguardedvaults()["guarding"][0]["roles"], ["approver", "guardian"])
        assert_raises_rpc_error(-8, "not this wallet", owner.createguardedvault, [addr["owner"]], [addr["sis"]], 1)

        self.log.info("Deposit; the coins count in the balance but ordinary sends skip them")
        owner.sendtoaddress(vault, 1000)
        self.mine(1)
        assert_equal(owner.listguardedvaults()["owned"][0]["balance"], Decimal("1000"))
        assert all(u["address"] != vault for u in owner.listunspent())
        bal = owner.getbalance()
        assert_greater_than(bal, Decimal("1000"))
        assert_raises_rpc_error(-6, None, owner.sendtoaddress, self.miner.getnewaddress(), bal - Decimal("500"))

        self.log.info("Owner asks to move 300; nothing moves until the approver says yes")
        dest = self.miner.getnewaddress()
        r = owner.guardedsend(vault, dest, 300, "rent")
        assert_equal(r["asked"], [addr["laptop"]])
        wait_until_helper_internal(lambda: any(a["status"] == "pending" for a in laptop.listapprovals()), timeout=60)
        req = [a for a in laptop.listapprovals() if a["status"] == "pending"][0]
        assert_equal(req["note"], "rent")
        assert any(o["address"] == dest and o["amount"] == Decimal("300") for o in req["outputs"])
        assert_equal(owner.listapprovals()[0]["status"], "waiting")
        laptop.answerapproval(req["id"], True)
        wait_until_helper_internal(lambda: owner.listapprovals()[0]["status"] == "sent", timeout=60)
        self.mine(1)
        assert_equal(self.miner.getreceivedbyaddress(dest), Decimal("300"))
        left = owner.listguardedvaults()["owned"][0]["balance"]
        assert Decimal("699") < left < Decimal("700"), left

        self.log.info("A declined request stays unsent and gives its coins back")
        r = owner.guardedsend(vault, dest, 600)
        wait_until_helper_internal(lambda: any(a["status"] == "pending" for a in laptop.listapprovals()), timeout=60)
        laptop.answerapproval([a for a in laptop.listapprovals() if a["status"] == "pending"][0]["id"], False)
        wait_until_helper_internal(lambda: owner.listapprovals()[0].get("declined") == [addr["laptop"]], timeout=60)
        assert_equal(owner.listapprovals()[0]["status"], "declined")
        r = owner.guardedsend(vault, dest, 600)  # the same coins are free for a new request
        wait_until_helper_internal(lambda: any(a["status"] == "pending" for a in laptop.listapprovals()), timeout=60)
        laptop.answerapproval([a for a in laptop.listapprovals() if a["status"] == "pending"][0]["id"], False)
        wait_until_helper_internal(lambda: all(a["status"] != "waiting" for a in owner.listapprovals()), timeout=60)

        self.log.info("Recovery before the coins rested fails")
        utxos = [{"txid": u["txid"], "vout": u["vout"], "amount": u["amount"]} for u in n1.scantxoutset("start", ["addr(%s)" % vault])["unspents"]]
        assert_equal(len(utxos), 1)
        new_home = self.miner.getnewaddress()
        r = sis.startrecovery(vault, new_home, utxos)
        assert_equal(r["status"], "waiting")
        wait_until_helper_internal(lambda: any(a["status"] == "pending" and a["kind"] == "recovery" for a in friend.listapprovals()), timeout=60)
        friend.answerapproval([a for a in friend.listapprovals() if a["status"] == "pending"][0]["id"], True)
        wait_until_helper_internal(lambda: sis.listapprovals()[0]["status"] in ("failed", "sent"), timeout=60)
        assert_equal(sis.listapprovals()[0]["status"], "failed")
        assert "rested" in sis.listapprovals()[0]["error"]
        wait_until_helper_internal(lambda: any("Guardian notice" in m["text"] for m in owner.listmessages("all")), timeout=60)

        self.log.info("After a day of rest two guardians recover the vault")
        self.mine(BLOCKS_PER_DAY)
        r = sis.startrecovery(vault, new_home, utxos)
        wait_until_helper_internal(lambda: any(a["status"] == "pending" and a["kind"] == "recovery" for a in friend.listapprovals()), timeout=60)
        friend.answerapproval([a for a in friend.listapprovals() if a["status"] == "pending"][0]["id"], True)
        wait_until_helper_internal(lambda: [a for a in sis.listapprovals() if a["id"] == r["id"]][0]["status"] == "sent", timeout=60)
        self.mine(1)
        got = self.miner.getreceivedbyaddress(new_home)
        assert Decimal("699") < got < Decimal("700"), got
        assert_equal(owner.listguardedvaults()["owned"][0]["balance"], Decimal("0"))

        self.log.info("Scam shield")
        c = owner.checksend(self.miner.getnewaddress(), 1)
        assert_equal([w["code"] for w in c["warnings"]], ["first_time"])
        assert_equal(owner.checksend(dest, 1)["risk"], "none")
        assert "large" in [w["code"] for w in owner.checksend(dest, owner.getbalance())["warnings"]]
        owner.setsendlimit(100)
        c = owner.checksend(dest, 150)
        assert_equal(c["risk"], "high")
        assert_equal(c["warnings"][0]["code"], "daily_limit")
        owner.setsendlimit(0)
        assert_equal(owner.getsendlimit()["daily_limit"], Decimal("0"))

        self.log.info("Guarded vaults survive a restart; new deposits are seen")
        self.restart_node(0)
        self.connect_nodes(0, 1)
        for name in ("owner", "miner", "friend"):
            n0.loadwallet(name)
        owner = n0.get_wallet_rpc("owner")
        self.miner = n0.get_wallet_rpc("miner")
        assert_equal(owner.getaddressinfo(vault)["ismine"], True)
        self.miner.sendtoaddress(vault, 42)
        self.mine(1)
        assert_equal(owner.listguardedvaults()["owned"][0]["balance"], Decimal("42"))
        assert all(u["address"] != vault for u in owner.listunspent())


if __name__ == '__main__':
    ThcGuardedTest(__file__).main()
