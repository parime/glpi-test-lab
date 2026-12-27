#!/usr/bin/env python3
"""Faux serveur de l'API de configuration de 3CX (XAPI, version 20), pour tester
glpi-telephony-inventory.

3CX est un produit payant : ce faux serveur est bâti uniquement sur la documentation officielle
de 3CX, citée ici, et ne rejoue que ce qu'elle décrit.
- client d'API (service principal), jeton : POST /connect/token, corps
  application/x-www-form-urlencoded client_id, client_secret, grant_type=client_credentials ;
  réponse 200 {"token_type": "Bearer", "expires_in": 3600, "access_token": ..., "refresh_token":
  null} ; échec 401 {"error": "unauthorized", "error_description": "The request requires valid
  user authentication."} ; jeton valable 60 minutes, envoyé en « Authorization: Bearer » :
  https://www.3cx.com/docs/configuration-rest-api/ ;
  https://www.3cx.com/docs/configuration-rest-api-endpoints/ (Endpoint: Get Token)
- test rapide : GET /xapi/v1/Defs?$select=Id, réponse {"@odata.context": ..., "Id": 0} et en-tête
  X-3CX-Version : même page (Endpoint: Get 3CX Version)
- utilisateurs : GET /xapi/v1/Users, paramètres $top, $skip, $orderby, $select, $expand, $filter,
  réponse {"@odata.context": "https://PBX_FQDN/xapi/v1/$metadata#Users(...)", "value": [...]},
  champs Id, FirstName, LastName, Number, EmailAddress ; 401 sans authentification valide :
  même page (Endpoint: Get List of Users)
- postes : GET /xapi/v1/SipDevices (opération ListSipDevice), entité Pbx.SipDevice (Id,
  AssignedFirmware, CustomFirmware, HotDesking, Online, PhoneWebPassword, ProvLink, Registrar de type
  Pbx.PhoneRegistrar, navigation DN de type Pbx.Peer : Id, Name, Number, Type, Hidden), paramètres
  $top, $skip, $search, $filter, $count, $orderby, $select, $expand ; réponse de collection
  {"value": [...]} et "@odata.count" avec $count=true :
  https://github.com/3cx/xapi-tutorial/blob/main/swagger.yaml (x-pbx-version 20.0.10.1479) ;
  https://github.com/3cx/xapi-tutorial/blob/main/src/phones.spec.ts
- 403 quand le client n'a pas le droit voulu : même page de points d'accès (Hotel Rooms, 403
  Forbidden: The API client does not have the User Operations right).

Hors documentation (choix du faux serveur, à confirmer sur un vrai 3CX) :
- toute écriture (POST, PATCH, PUT, DELETE sous /xapi/v1, actions Pbx.*) reçoit 403 et est comptée
  dans « state.writes », pour vérifier qu'un client en lecture seule ne l'appelle jamais ; de même,
  chaque lecture de PhoneWebPassword ou ProvLink (poste rendu sans $select) est comptée dans
  « state.secrets_served » ;
- TCX_MAX_PAGE (facultatif) borne la taille des pages, pour vérifier qu'un client suit
  @odata.count au lieu de supposer des pages pleines ;
- $filter et $search ne sont pas interprétés (seule la forme des réponses est documentée) ;
  un chemin inconnu donne 404 sans corps ; le jeton est une chaîne opaque aléatoire.

Bibliothèque standard de Python, aucune dépendance.
"""

from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

TOKEN_PATH = "/connect/token"
XAPI_PREFIX = "/xapi/v1"
TOKEN_LIFETIME = 3600
PBX_VERSION = "20.0.10.1479"
MAX_BODY = 64 * 1024
UNAUTHORIZED = {"error": "unauthorized", "error_description": "The request requires valid user authentication."}
SECRET_FIELDS = ("PhoneWebPassword", "ProvLink")


# --------------------------------------------------------------------------- données
def load_data(path: str) -> dict:
    """Développe data.json (forme compacte) en entités telles que l'API les décrit."""
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    users = []
    by_number = {}
    for u in raw["users"]:
        user = {
            "Id": u["id"], "FirstName": u["first"], "LastName": u.get("last", ""),
            "EmailAddress": u.get("email", ""), "Number": u["number"],
            "Groups": [{"GroupId": 28, "Number": u["number"], "Name": "DEFAULT", "Type": "Extension",
                        "MemberName": ("%s, %s" % (u.get("last", ""), u["first"])).strip(", "),
                        "CanDelete": True, "Id": 100 + u["id"], "Rights": {"RoleName": u.get("role", "users")}}],
        }
        users.append(user)
        by_number[u["number"]] = user
    devices = []
    for d in raw["devices"]:
        dn = None
        if d.get("number"):
            owner = by_number.get(d["number"])
            dn = {"Hidden": False, "Id": owner["Id"] if owner else 900 + d["id"],
                  "Name": ("%s %s" % (owner["FirstName"], owner["LastName"])).strip() if owner else d.get("dn_name", ""),
                  "Number": d["number"], "Tags": [], "Type": d.get("dn_type", "Extension")}
        registrar = None
        if d.get("mac"):
            registrar = {
                "Capabilities": 0, "FirmwareAvailable": False, "FirmwareLatestId": None, "FirmwareOutdated": False,
                "FirmwareVersion": d.get("firmware"), "Id": d["id"], "InterfaceLink": None,
                "IpAddress": d.get("ip"), "IsDectDevice": False, "IsRouter": False, "MAC": d["mac"],
                "Model": d.get("model"), "ModelMismatch": False, "ProvLink": "https://pbx.example/provisioning/fictif%d" % d["id"],
                "ProvType": "LocalLan", "RpsCapable": False, "RpsExpirationUTC": None, "SbcDisplayName": None,
                "SbcName": None, "TemplateModel": d.get("model"), "UserAgent": d.get("user_agent"),
                "Vendor": d.get("vendor"),
            }
        devices.append({
            "AssignedFirmware": None, "Category": None, "CustomFirmware": False, "DN": dn, "HotDesking": False,
            "Id": d["id"], "Online": d.get("online", True), "PhoneWebPassword": "web-fictif-%d" % d["id"],
            "ProvLink": "https://pbx.example/provisioning/fictif%d" % d["id"], "Registrar": registrar,
        })
    return {"users": users, "devices": devices}


# --------------------------------------------------------------------------- état
class State:
    def __init__(self, client_id: str, secret: str, data: dict, max_page: int | None):
        self.client_id = client_id
        self.secret = secret
        self.data = data
        self.max_page = max_page
        self.tokens: dict[str, float] = {}
        self.writes = 0
        self.secrets_served = 0
        self.lock = threading.Lock()

    def issue(self) -> str:
        token = secrets.token_urlsafe(48)
        with self.lock:
            self.tokens[token] = time.time() + TOKEN_LIFETIME
        return token

    def valid(self, token: str) -> bool:
        with self.lock:
            expires = self.tokens.get(token)
        return expires is not None and expires > time.time()


def split_list(value: str) -> list[str]:
    """Liste OData séparée par des virgules, hors parenthèses ($expand=DN($select=Id),Groups)."""
    out, depth, cur = [], 0, ""
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


# --------------------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    state: State
    server_version = "nginx"
    sys_version = ""

    def log_message(self, fmt, *args):  # journal sans en-têtes ni jeton
        sys.stderr.write("%s %s\n" % (self.command, urlsplit(self.path).path))

    def send_json(self, code: int, payload=None, headers: dict | None = None):
        body = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(code)
        if payload is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_body(self) -> bytes | None:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            self.send_json(413)
            return None
        return self.rfile.read(length) if length else b""

    def context(self, entity: str) -> str:
        return "https://%s%s/$metadata#%s" % (self.headers.get("Host") or "3cx-api", XAPI_PREFIX, entity)

    # ----------------------------------------------------------------- jeton
    def create_token(self, body: bytes):
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        form = parse_qs(body.decode("utf-8", "replace")) if ctype == "application/x-www-form-urlencoded" else {}
        client_id = form.get("client_id", [""])[0]
        secret = form.get("client_secret", [""])[0]
        grant = form.get("grant_type", [""])[0]
        st = self.state
        if grant != "client_credentials" or not (hmac.compare_digest(client_id.encode(), st.client_id.encode())
                                                  and hmac.compare_digest(secret.encode(), st.secret.encode())):
            self.send_json(401, UNAUTHORIZED)
            return
        self.send_json(200, {"token_type": "Bearer", "expires_in": TOKEN_LIFETIME, "access_token": st.issue(),
                             "refresh_token": None})

    # ----------------------------------------------------------------- XAPI
    def authorized(self) -> bool:
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or not self.state.valid(auth[7:]):
            self.send_json(401, UNAUTHORIZED)
            return False
        return True

    def xapi(self, method: str, path: str, query: dict):
        if not self.authorized():
            return
        resource = path[len(XAPI_PREFIX):].strip("/")
        if method != "GET" or "Pbx." in resource:
            with self.state.lock:
                self.state.writes += 1
            self.send_json(403)
            return
        if resource == "Defs":
            self.send_json(200, {"@odata.context": self.context("Defs(Id)"), "Id": 0}, {"X-3CX-Version": PBX_VERSION})
            return
        if resource not in ("Users", "SipDevices"):
            self.send_json(404)
            return
        self.collection(resource, query)

    def collection(self, resource: str, query: dict):
        st = self.state
        items = [dict(x) for x in st.data["users" if resource == "Users" else "devices"]]
        total = len(items)
        order = query.get("$orderby", [""])[0].split(" ")
        if order[0]:
            items.sort(key=lambda x: (x.get(order[0]) is None, str(x.get(order[0]) or "").zfill(12)),
                       reverse=len(order) > 1 and order[1].lower() == "desc")
        try:
            skip = max(0, int(query.get("$skip", ["0"])[0]))
            top = query.get("$top", [""])[0]
            top = int(top) if top != "" else None
        except ValueError:
            self.send_json(400, {"error": {"code": "", "message": "Invalid $top or $skip"}})
            return
        if st.max_page is not None:
            top = st.max_page if top is None else min(top, st.max_page)
        items = items[skip:] if top is None else items[skip:skip + max(0, top)]
        select = split_list(query.get("$select", [""])[0])
        expand = [e.split("(")[0] for e in split_list(query.get("$expand", [""])[0])]
        navigation = {"Users": ["Groups"], "SipDevices": ["DN"]}[resource]
        out = []
        for item in items:
            keep = set(select) if select else set(item) - set(navigation)
            keep |= {n for n in navigation if n in expand}
            row = {k: v for k, v in item.items() if k in keep}
            if resource == "SipDevices" and any(f in row for f in SECRET_FIELDS):
                with st.lock:
                    st.secrets_served += 1
            out.append(row)
        payload = {"@odata.context": self.context(resource)}
        if query.get("$count", ["false"])[0].lower() == "true":
            payload["@odata.count"] = total
        payload["value"] = out
        self.send_json(200, payload)

    # ----------------------------------------------------------------- routage
    def route(self, method: str):
        split = urlsplit(self.path)
        path = re.sub(r"/{2,}", "/", split.path)
        if path == TOKEN_PATH:
            if method != "POST":
                self.send_json(405)
                return
            body = self.read_body()
            if body is not None:
                self.create_token(body)
            return
        if path == XAPI_PREFIX or path.startswith(XAPI_PREFIX + "/"):
            if method in ("POST", "PATCH", "PUT") and self.read_body() is None:
                return
            self.xapi(method, path, parse_qs(split.query, keep_blank_values=True))
            return
        self.send_json(404)

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PATCH(self):
        self.route("PATCH")

    def do_PUT(self):
        self.route("PUT")

    def do_DELETE(self):
        self.route("DELETE")


def make_server(host: str, port: int, client_id: str, secret: str, data_path: str,
                max_page: int | None = None) -> ThreadingHTTPServer:
    # Une sous-classe par serveur : deux serveurs (tests) ne partagent jamais leur état.
    handler = type("ThreeCxHandler", (Handler,), {"state": State(client_id, secret, load_data(data_path), max_page)})
    return ThreadingHTTPServer((host, port), handler)


def main() -> int:
    client_id = os.environ.get("TCX_CLIENT_ID", "")
    secret = os.environ.get("TCX_CLIENT_SECRET", "")
    if not client_id or not secret:
        sys.stderr.write("TCX_CLIENT_ID et TCX_CLIENT_SECRET sont requis\n")
        return 2
    data = os.environ.get("TCX_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json"))
    port = int(os.environ.get("TCX_PORT", "8080"))
    max_page = int(os.environ["TCX_MAX_PAGE"]) if os.environ.get("TCX_MAX_PAGE") else None
    httpd = make_server(os.environ.get("TCX_HOST", "0.0.0.0"), port, client_id, secret, data, max_page)  # NOSONAR conteneur du labo
    sys.stderr.write("faux 3CX à l'écoute sur le port %d\n" % port)
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
