"""Tests du faux serveur 3CX : python3 -m unittest discover -s stack/3cx-api"""

import json
import os
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

import server

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT_ID = "glpi_inventaire"
SECRET = "cle-de-test-du-labo"


class FakeThreeCxTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.make_server("127.0.0.1", 0, CLIENT_ID, SECRET, os.path.join(HERE, "data.json"))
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
                raw = r.read()
                return r.status, json.loads(raw) if raw else None, dict(r.headers)
        except urllib.error.HTTPError as e:
            raw = e.read()
            return e.code, json.loads(raw) if raw else None, dict(e.headers)

    def login(self, client_id=CLIENT_ID, secret=SECRET, grant="client_credentials"):
        body = urllib.parse.urlencode({"client_id": client_id, "client_secret": secret, "grant_type": grant}).encode()
        return self.call("POST", server.TOKEN_PATH, body, {"Content-Type": "application/x-www-form-urlencoded"})

    def token(self):
        code, body, _ = self.login()
        self.assertEqual(200, code)
        return body["access_token"]

    def get(self, path, token):
        return self.call("GET", server.XAPI_PREFIX + path, headers={"Authorization": "Bearer " + token})

    def test_token_has_the_documented_fields(self):
        code, body, _ = self.login()
        self.assertEqual(200, code)
        self.assertEqual("Bearer", body["token_type"])
        self.assertEqual(3600, body["expires_in"])
        self.assertIsNone(body["refresh_token"])
        self.assertTrue(body["access_token"])

    def test_bad_credentials_give_the_documented_401(self):
        for args in ((CLIENT_ID, "mauvaise"), ("autre", SECRET), (CLIENT_ID, SECRET, "password")):
            code, body, _ = self.login(*args)
            self.assertEqual(401, code)
            self.assertEqual("unauthorized", body["error"])

    def test_quick_test_endpoint_gives_the_version(self):
        code, body, headers = self.get("/Defs?$select=Id", self.token())
        self.assertEqual(200, code)
        self.assertEqual(0, body["Id"])
        self.assertEqual(server.PBX_VERSION, headers["X-3CX-Version"])

    def test_without_a_valid_token_xapi_answers_401(self):
        self.assertEqual(401, self.call("GET", server.XAPI_PREFIX + "/Users")[0])
        self.assertEqual(401, self.get("/Users", "jeton-inconnu")[0])

    def test_users_select_and_paging(self):
        token = self.token()
        code, body, _ = self.get("/Users?$select=Id,FirstName,LastName,Number,EmailAddress&$orderby=Number&$count=true&$top=3&$skip=2", token)
        self.assertEqual(200, code)
        self.assertEqual(8, body["@odata.count"])
        self.assertEqual(["102", "103", "104"], [u["Number"] for u in body["value"]])
        self.assertEqual({"Id", "FirstName", "LastName", "Number", "EmailAddress"}, set(body["value"][0]))
        self.assertTrue(body["@odata.context"].endswith("/xapi/v1/$metadata#Users"))

    def test_sip_devices_with_registrar_and_dn_only(self):
        token = self.token()
        before = self.httpd.RequestHandlerClass.state.secrets_served
        code, body, _ = self.get("/SipDevices?$select=Id,Registrar&$expand=DN&$orderby=Id&$count=true&$top=100&$skip=0", token)
        self.assertEqual(200, code)
        self.assertEqual(11, body["@odata.count"])
        first = body["value"][0]
        self.assertEqual({"Id", "Registrar", "DN"}, set(first))
        self.assertEqual("805EC0363601", first["Registrar"]["MAC"])
        self.assertEqual({"Number": "100", "Type": "Extension"}, {k: first["DN"][k] for k in ("Number", "Type")})
        self.assertIsNone(body["value"][9]["DN"])
        self.assertIsNone(body["value"][10]["Registrar"])
        self.assertEqual(before, self.httpd.RequestHandlerClass.state.secrets_served)

    def test_full_entities_are_counted_as_secrets_served(self):
        token = self.token()
        before = self.httpd.RequestHandlerClass.state.secrets_served
        code, body, _ = self.get("/SipDevices?$top=1", token)
        self.assertEqual(200, code)
        self.assertIn("PhoneWebPassword", body["value"][0])
        self.assertNotIn("DN", body["value"][0])
        self.assertEqual(before + 1, self.httpd.RequestHandlerClass.state.secrets_served)

    def test_writes_and_actions_are_refused_and_counted(self):
        token = self.token()
        state = self.httpd.RequestHandlerClass.state
        before = state.writes
        auth = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
        self.assertEqual(403, self.call("POST", server.XAPI_PREFIX + "/Users", b"{}", auth)[0])
        self.assertEqual(403, self.call("PATCH", server.XAPI_PREFIX + "/Users(29)", b"{}", auth)[0])
        self.assertEqual(403, self.call("POST", server.XAPI_PREFIX + "/SipDevices(1)/Pbx.PushFirmware", b"{}", auth)[0])
        self.assertEqual(before + 3, state.writes)

    def test_max_page_bounds_the_page_size(self):
        httpd = server.make_server("127.0.0.1", 0, CLIENT_ID, SECRET, os.path.join(HERE, "data.json"), max_page=4)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            base, self.base = self.base, "http://127.0.0.1:%d" % httpd.server_address[1]
            code, body, _ = self.get("/SipDevices?$count=true&$top=100&$skip=0", self.token())
            self.assertEqual(200, code)
            self.assertEqual(4, len(body["value"]))
            self.assertEqual(11, body["@odata.count"])
        finally:
            self.base = base
            httpd.shutdown()
            httpd.server_close()

    def test_unknown_path_is_404(self):
        self.assertEqual(404, self.get("/Inconnu", self.token())[0])
        self.assertEqual(404, self.call("GET", "/autre")[0])


if __name__ == "__main__":
    unittest.main()
