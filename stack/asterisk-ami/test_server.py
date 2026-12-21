"""Tests du faux serveur AMI : python3 -m unittest discover -s stack/asterisk-ami"""

import os
import socket
import threading
import unittest

import server

HERE = os.path.dirname(os.path.abspath(__file__))


class FakeAmiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = server.make_server("127.0.0.1", 0, "glpi-lecture", "secret-de-test",
                                     os.path.join(HERE, "data.json"), login_delay=0)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def connect(self):
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        f = sock.makefile("rb")
        banner = f.readline().decode()
        self.assertEqual("Asterisk Call Manager/14.0.0\r\n", banner)
        return sock, f

    @staticmethod
    def send(sock, **fields):
        sock.sendall(("".join("%s: %s\r\n" % kv for kv in fields.items()) + "\r\n").encode())

    @staticmethod
    def read(f):
        msg = {}
        while True:
            line = f.readline().decode()
            if line == "":
                return msg or None
            line = line.rstrip("\r\n")
            if line == "":
                if msg:
                    return msg
                continue
            k, _, v = line.partition(": ")
            msg.setdefault(k, v)

    def read_list(self, f, complete):
        events = []
        while True:
            msg = self.read(f)
            if msg.get("Event") == complete:
                return events, msg
            events.append(msg)

    def login(self, sock, f, secret="secret-de-test"):
        self.send(sock, Action="Login", ActionID="1", Username="glpi-lecture", Secret=secret, Events="off")
        return self.read(f)

    def test_login_contacts_endpoints_logoff(self):
        sock, f = self.connect()
        with sock:
            self.assertEqual({"Response": "Success", "ActionID": "1", "Message": "Authentication accepted"}, self.login(sock, f))

            self.send(sock, Action="PJSIPShowContacts", ActionID="2")
            ack = self.read(f)
            self.assertEqual(("Success", "start"), (ack["Response"], ack["EventList"]))
            events, done = self.read_list(f, "ContactListComplete")
            self.assertEqual(8, len(events))
            self.assertEqual({"EventList": "Complete", "ListItems": "8", "ActionID": "2"},
                             {k: done[k] for k in ("EventList", "ListItems", "ActionID")})
            first = events[0]
            self.assertEqual("ContactList", first["Event"])
            self.assertEqual("1001", first["Endpoint"])
            self.assertEqual("sip:1001@192.0.2.21:5060", first["Uri"])
            self.assertEqual("Yealink SIP-T54W 96.86.0.70", first["UserAgent"])
            self.assertEqual("Reachable", first["Status"])
            self.assertNotIn("ViaAddr", first)
            nat = [e for e in events if e["Endpoint"] == "1006"][0]
            self.assertEqual("192.0.2.26", nat["ViaAddr"])
            tls = [e for e in events if e["Endpoint"] == "1003"][0]
            self.assertEqual("sip:1003@192.0.2.23:5061;transport=tls", tls["Uri"])

            self.send(sock, Action="PJSIPShowEndpoints", ActionID="3")
            self.read(f)
            events, done = self.read_list(f, "EndpointListComplete")
            self.assertEqual(10, len(events))
            self.assertEqual("Unavailable", [e for e in events if e["ObjectName"] == "2001"][0]["DeviceState"])

            self.send(sock, Action="Logoff", ActionID="4")
            self.assertEqual({"Response": "Goodbye", "ActionID": "4", "Message": "Thanks for all the fish."}, self.read(f))
            self.assertIsNone(self.read(f))

    def test_refusals(self):
        sock, f = self.connect()
        with sock:
            self.send(sock, Action="PJSIPShowContacts")
            self.assertEqual({"Response": "Error", "Message": "Permission denied"}, self.read(f))
            self.assertEqual("Error", self.login(sock, f, secret="faux")["Response"])
            self.assertIsNone(self.read(f), "connection closed after a failed login")

        sock, f = self.connect()
        with sock:
            self.login(sock, f)
            for action in ("Originate", "Reload", "Command"):
                self.send(sock, Action=action, ActionID="9")
                reply = self.read(f)
                self.assertEqual("Error", reply["Response"])
                self.assertTrue(reply["Message"].startswith("Invalid/unknown command: " + action))

    def test_no_contacts(self):
        old = server.Handler.endpoints
        server.Handler.endpoints = [{"name": "3001"}]
        try:
            sock, f = self.connect()
            with sock:
                self.login(sock, f)
                self.send(sock, Action="PJSIPShowContacts", ActionID="5")
                reply = self.read(f)
                self.assertEqual(("Error", "No Contacts found"), (reply["Response"], reply["Message"]))
        finally:
            server.Handler.endpoints = old


if __name__ == "__main__":
    unittest.main()
