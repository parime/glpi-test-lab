"""Tests du faux serveur Wazo : python3 -m unittest discover -s stack/wazo-api"""

import base64
import json
import os
import threading
import unittest
import urllib.error
import urllib.request

import server

HERE = os.path.dirname(os.path.abspath(__file__))
USERNAME = "glpi-lecture"
PASSWORD = "mot-de-passe-de-test"
SUB_TENANT = "7e4b2d90-1c3f-4a85-b2d6-9a0e5f1c3b22"


class FakeWazoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.make_server("127.0.0.1", 0, USERNAME, PASSWORD, os.path.join(HERE, "data.json"))
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def call(self, method, path, body=None, headers=None):
        req = urllib.request.Request(self.base + path, data=body, headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read()), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read()), dict(e.headers)

    def login(self, user=USERNAME, password=PASSWORD, body=b'{"expiration": 600}'):
        basic = base64.b64encode(("%s:%s" % (user, password)).encode()).decode()
        return self.call("POST", server.TOKEN_PATH, body, {"Authorization": "Basic " + basic,
                                                            "Content-Type": "application/json"})

    def token(self):
        code, body, _ = self.login()
        self.assertEqual(200, code)
        return body["data"]["token"]

    def get(self, path, token, tenant=None):
        headers = {"X-Auth-Token": token}
        if tenant:
            headers["Wazo-Tenant"] = tenant
        return self.call("GET", server.CONFD_PREFIX + path, headers=headers)[:2]

    def test_token(self):
        code, body, headers = self.login()
        self.assertEqual(200, code)
        self.assertEqual("0", headers.get("Wazo-Sessions-Revoked"))
        for field in ("token", "expires_at", "utc_expires_at", "issued_at", "utc_issued_at", "auth_id",
                      "xivo_uuid", "acl", "session_uuid", "metadata"):
            self.assertIn(field, body["data"])
        self.assertEqual(server.READ_ACL, body["data"]["acl"])

        code, body, _ = self.login(password="faux")
        self.assertEqual(401, code)
        self.assertEqual(["Authentication Failed"], body["reason"])
        self.assertEqual(401, body["status_code"])
        self.assertEqual(401, self.call("POST", server.TOKEN_PATH, b"{}")[0])
        self.assertEqual(400, self.login(body=b'{"expiration": 0}')[0])

    def test_lists_and_pagination(self):
        token = self.token()
        code, devices = self.get("/devices", token)
        self.assertEqual(200, code)
        self.assertEqual(9, devices["total"])
        first = devices["items"][0]
        for field in ("id", "ip", "mac", "model", "sn", "status", "vendor", "version", "tenant_uuid", "is_new"):
            self.assertIn(field, first)
        _, page = self.get("/devices?limit=4&offset=8", token)
        self.assertEqual(9, page["total"])
        self.assertEqual(1, len(page["items"]))
        _, lines = self.get("/lines", token)
        self.assertEqual(10, lines["total"])
        line = next(x for x in lines["items"] if x["id"] == 1)
        self.assertEqual("1001", line["extensions"][0]["exten"])
        self.assertEqual("Alice", line["users"][0]["firstname"])
        self.assertEqual(first["id"], line["device_id"])
        webrtc = next(x for x in lines["items"] if x["id"] == 10)
        self.assertIsNone(webrtc["device_id"])
        _, users = self.get("/users?view=directory", token)
        self.assertEqual(7, users["total"])
        alice = next(x for x in users["items"] if x["firstname"] == "Alice")
        self.assertEqual({"id", "uuid", "line_id", "agent_id", "firstname", "lastname", "email", "exten",
                          "mobile_phone_number", "voicemail_number", "userfield", "description", "context"},
                         set(alice))
        _, full = self.get("/users", token)
        self.assertIsNone(full["items"][0]["password"])
        _, found = self.get("/devices?search=gxp2170", token)
        self.assertEqual(1, found["total"])

    def test_tenants(self):
        token = self.token()
        self.assertEqual(10, self.get("/devices?recurse=true", token)[1]["total"])
        _, sub = self.get("/devices", token, SUB_TENANT)
        self.assertEqual(1, sub["total"])
        code, body = self.get("/devices", token, "00000000-0000-4000-8000-000000000000")
        self.assertEqual(401, code)
        self.assertEqual("missing_permission_or_invalid_tenant", body["details"]["reason"])

    def test_errors_and_read_only(self):
        code, body = self.get("/devices", "jeton-inconnu")
        self.assertEqual(401, code)
        self.assertEqual("unauthorized", body["error_id"])
        self.assertEqual("not_found_or_expired", body["details"]["reason"])
        token = self.token()
        device = self.get("/devices", token)[1]["items"][0]["id"]
        self.assertEqual(200, self.get("/devices/" + device, token)[0])
        self.assertEqual(404, self.get("/devices/inconnu", token)[0])
        before = self.httpd.RequestHandlerClass.state.writes
        code, body = self.get("/devices/%s/synchronize" % device, token)
        self.assertEqual(401, code)
        self.assertEqual("confd.devices.%s.synchronize.read" % device, body["details"]["required_access"])
        code, _, _ = self.call("DELETE", server.CONFD_PREFIX + "/devices/" + device, headers={"X-Auth-Token": token})
        self.assertEqual(401, code)
        self.assertEqual(before + 2, self.httpd.RequestHandlerClass.state.writes)
        self.assertEqual(404, self.get("/queues", token)[0])


class PermissionTest(unittest.TestCase):
    def test_missing_acl(self):
        httpd = server.make_server("127.0.0.1", 0, USERNAME, PASSWORD, os.path.join(HERE, "data.json"),
                                   acl=["confd.users.read"])
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            base = "http://127.0.0.1:%d" % httpd.server_address[1]
            basic = base64.b64encode(("%s:%s" % (USERNAME, PASSWORD)).encode()).decode()
            req = urllib.request.Request(base + server.TOKEN_PATH, data=b"{}", method="POST",
                                         headers={"Authorization": "Basic " + basic})
            with urllib.request.urlopen(req) as r:
                token = json.loads(r.read())["data"]["token"]
            req = urllib.request.Request(base + server.CONFD_PREFIX + "/devices", headers={"X-Auth-Token": token})
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(req)
            self.assertEqual(401, caught.exception.code)
            body = json.loads(caught.exception.read())
            self.assertEqual("confd.devices.read", body["details"]["required_access"])
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
