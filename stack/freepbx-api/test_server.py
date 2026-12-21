"""Tests du faux serveur FreePBX : python3 -m unittest discover -s stack/freepbx-api"""

import base64
import json
import os
import threading
import unittest
import urllib.error
import urllib.request

import server

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT_ID = "glpi-lecture"
CLIENT_SECRET = "secret-de-test"


class FakeFreePbxTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.make_server("127.0.0.1", 0, CLIENT_ID, CLIENT_SECRET, os.path.join(HERE, "data.json"))
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def post(self, path, body, headers):
        req = urllib.request.Request(self.base + path, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def token(self, client_id=CLIENT_ID, secret=CLIENT_SECRET, scope="gql:core"):
        basic = base64.b64encode(("%s:%s" % (client_id, secret)).encode()).decode()
        return self.post(server.TOKEN_PATH, ("grant_type=client_credentials&scope=" + scope).encode(),
                         {"Authorization": "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded"})

    def gql(self, query, token):
        return self.post(server.GQL_PATH, json.dumps({"query": query}).encode(),
                         {"Authorization": "Bearer " + token, "Content-Type": "application/json"})

    def valid_token(self):
        code, body = self.token()
        self.assertEqual(200, code)
        return body["access_token"]

    def test_token_documented_shape(self):
        code, body = self.token()
        self.assertEqual(200, code)
        self.assertEqual("Bearer", body["token_type"])
        self.assertEqual(3600, body["expires_in"])
        self.assertTrue(body["access_token"])

    def test_token_rejects_bad_secret_and_grant(self):
        self.assertEqual((401, "invalid_client"), (lambda r: (r[0], r[1]["error"]))(self.token(secret="faux")))
        code, body = self.post(server.TOKEN_PATH, b"grant_type=password", {})
        self.assertEqual((400, "unsupported_grant_type"), (code, body["error"]))
        self.assertEqual(400, self.token(scope="admin")[0])

    def test_gql_requires_valid_token(self):
        self.assertEqual(401, self.gql("{ fetchAllExtensions { status } }", "inconnu")[0])
        code, _ = self.token(scope="gql:framework")
        self.assertEqual(200, code)
        _, body = self.token(scope="gql:framework")
        self.assertEqual(403, self.gql("{ fetchAllExtensions { status } }", body["access_token"])[0])

    def test_fetch_all_extensions_projects_selection(self):
        q = ("query { fetchAllExtensions { status message totalCount extension { id extensionId "
             "user { name outboundCid password } coreDevice { deviceId dial devicetype description tech } } } }")
        code, body = self.gql(q, self.valid_token())
        self.assertEqual(200, code)
        res = body["data"]["fetchAllExtensions"]
        self.assertTrue(res["status"])
        self.assertEqual("Extension's found successfully", res["message"])
        self.assertEqual(10, res["totalCount"])
        first = res["extension"][0]
        self.assertEqual("1001", first["extensionId"])
        self.assertEqual(base64.b64encode(b"extension:1001").decode(), first["id"])
        self.assertEqual("", first["user"]["password"])
        self.assertEqual({"deviceId", "dial", "devicetype", "description", "tech"}, set(first["coreDevice"]))
        self.assertEqual("PJSIP/1001", first["coreDevice"]["dial"])
        sip = [e for e in res["extension"] if e["extensionId"] == "1007"][0]
        self.assertEqual("SIP/1007", sip["coreDevice"]["dial"])

    def test_fetch_all_core_devices_and_single(self):
        token = self.valid_token()
        _, body = self.gql("{ fetchAllCoreDevices { totalCount status message coreDevice { deviceId user { id } } } }", token)
        res = body["data"]["fetchAllCoreDevices"]
        self.assertEqual("Core Device's found successfully", res["message"])
        self.assertEqual(base64.b64encode(b"coreuser:1001").decode(), res["coreDevice"][0]["user"]["id"])
        _, body = self.gql('{ fetchExtension(extensionId: "1003") { status message extensionId coreDevice { emergencyCid } } }', token)
        self.assertEqual("Extension found successfully", body["data"]["fetchExtension"]["message"])
        self.assertEqual("0102030400", body["data"]["fetchExtension"]["coreDevice"]["emergencyCid"])
        _, body = self.gql('{ fetchCoreDevice(device_id: "2001") { deviceId tech } }', token)
        self.assertEqual({"deviceId": "2001", "tech": "pjsip"}, body["data"]["fetchCoreDevice"])

    def test_graphql_errors(self):
        token = self.valid_token()
        _, body = self.gql("{ fetchAllExtensions { status nope } }", token)
        self.assertIn('Cannot query field "nope"', body["errors"][0]["message"])
        _, body = self.gql("{ unknownQuery { status } }", token)
        self.assertIn("errors", body)
        _, body = self.gql("mutation { doreload(input: {}) { status } }", token)
        self.assertIn("errors", body)
        _, body = self.gql('{ fetchExtension(extensionId: "9999") { status } }', token)
        self.assertIn("errors", body)
        _, body = self.gql("{ fetchAllExtensions { extension } }", token)
        self.assertIn("must have a selection", body["errors"][0]["message"])


if __name__ == "__main__":
    unittest.main()
