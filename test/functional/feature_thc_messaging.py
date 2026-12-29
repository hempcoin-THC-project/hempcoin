#!/usr/bin/env python3
# Copyright (c) 2026 The HempCoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""THC wallet messaging, vault sign in and the thc: link scheme.

Two nodes, one wallet each. Checks key relay, encrypted delivery across the P2P layer, the
Requests folder, accept, block, the size and address rules, and vault signmessage/verifymessage.
"""

from test_framework.test_framework import BitcoinTestFramework
from test_framework.util import assert_equal, assert_raises_rpc_error, wait_until_helper_internal


class ThcMessagingTest(BitcoinTestFramework):
    def set_test_params(self):
        self.num_nodes = 2
        self.setup_clean_chain = True

    def skip_test_if_missing_module(self):
        self.skip_if_no_wallet()

    def run_test(self):
        a, b = self.nodes
        a.createwallet("alice")
        b.createwallet("bob")
        b.createwallet("carol")
        alice, bob, carol = a.get_wallet_rpc("alice"), b.get_wallet_rpc("bob"), b.get_wallet_rpc("carol")
        for w in (alice, bob, carol):
            w.getnewvaultaddress()

        self.log.info("Turn on messaging; keys relay to the other node")
        al = alice.enablemessaging()["address"]
        bo = bob.enablemessaging()["address"]
        ca = carol.enablemessaging()["address"]
        wait_until_helper_internal(lambda: alice.getmessaginginfo()["pool_keys"] == 3, timeout=30)

        self.log.info("A message from a stranger lands in Requests")
        r = carol.sendmessage(al, "hello from carol")
        assert len(r["envelope"]) == 64
        wait_until_helper_internal(lambda: len(alice.listmessages("requests")) == 1, timeout=30)
        assert_equal(alice.listmessages("inbox"), [])
        msg = alice.listmessages("requests")[0]
        assert_equal(msg["from"], ca)
        assert_equal(msg["text"], "hello from carol")

        self.log.info("Writing to someone makes them a contact, so replies go to the inbox")
        alice.sendmessage(bo, "hi bob", 1)
        wait_until_helper_internal(lambda: len(bob.listmessages("requests")) == 1, timeout=30)
        bob.messagecontact(al, "accept")
        assert_equal(bob.listmessages("inbox")[0]["text"], "hi bob")
        bob.sendmessage(al, "hi alice")
        wait_until_helper_internal(lambda: len(alice.listmessages("inbox")) == 1, timeout=30)
        assert_equal(alice.listmessages("sent")[0]["to"], bo)

        self.log.info("Accept moves a sender out of Requests; block drops them for good")
        alice.messagecontact(ca, "accept")
        assert_equal(len(alice.listmessages("inbox")), 2)
        alice.messagecontact(ca, "block")
        assert_equal(len(alice.listmessages("inbox")), 1)
        carol.sendmessage(al, "after block")
        self.sync_all()
        assert all(m["text"] != "after block" for m in alice.listmessages("all"))
        assert_equal(alice.messagecontact("", "list")["blocked"], [ca])

        self.log.info("Rules")
        assert_raises_rpc_error(-8, "too long", alice.sendmessage, bo, "x" * 4001)
        assert_raises_rpc_error(-5, "vault addresses", alice.sendmessage, alice.getnewaddress(), "hi")
        assert_raises_rpc_error(-8, "days must be 1 to 7", alice.sendmessage, bo, "hi", 8)
        fresh = bob.getnewvaultaddress()
        assert_raises_rpc_error(-5, "has not turned on messaging", alice.sendmessage, fresh, "hi")

        self.log.info("Flood: a node holds at most 200 waiting messages for any one recipient")
        before = bob.getmessaginginfo()["pool_messages"]
        sent = 0
        while True:
            try:
                bob.sendmessage(al, "flood %d" % sent, 1)
                sent += 1
            except Exception as e:
                assert "recipient inbox full" in str(e), str(e)
                break
            assert sent < 300
        # Once 200 wait, a new message gets in only by pushing out a lower scoring one (score comes from random proof
        # of work), so how many are sent before one is refused varies. What must hold: the pool never holds more
        # than 200 for her.
        grew = bob.getmessaginginfo()["pool_messages"] - before
        assert 0 < grew <= 200, grew
        self.log.info("Flood refused after %d sends; the pool grew by %d (at most 200)" % (sent, grew))

        self.log.info("Sign in with a vault key")
        challenge = "THC login v1\nexample.org\nabc123\n2026-12-08T00:00:00Z"
        sig = bob.signmessage(bo, challenge)
        assert a.verifymessage(bo, sig, challenge)
        assert not a.verifymessage(bo, sig, challenge.replace("example.org", "evil.org"))
        assert not a.verifymessage(al, sig, challenge)


if __name__ == '__main__':
    ThcMessagingTest(__file__).main()
