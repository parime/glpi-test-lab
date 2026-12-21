#!/usr/bin/env python3
"""Faux serveur de l'API FreePBX (module API, GraphQL), pour tester glpi-telephony-inventory.

Bâti uniquement sur la documentation officielle de Sangoma :
- jeton OAuth2 « client_credentials » : POST /admin/api/api/token, authentification basique
  (identifiant et secret du client), corps grant_type=client_credentials&scope=<portées>, réponse
  {"token_type": "Bearer", "expires_in": 3600, "access_token": "..."} :
  https://sangomakb.atlassian.net/wiki/spaces/FCD/pages/10354832/FreePBX+GraphQL+Provisioning+Tutorial
- requêtes GraphQL : POST /admin/api/api/gql, en-tête « Authorization: Bearer <jeton> », corps
  {"query": "..."} ; requêtes fetchAllExtensions, fetchExtension, fetchAllCoreDevices et
  fetchCoreDevice avec leurs champs et messages :
  https://sangomakb.atlassian.net/wiki/spaces/PG/pages/25722965/Core+Module+GraphQL+APIs
- erreurs du point de jeton au format OAuth2 (RFC 6749, section 5.2) :
  https://www.rfc-editor.org/rfc/rfc6749#section-5.2

Hors documentation (choix du faux serveur, signalés comme tels) : une extension inconnue donne une
erreur GraphQL ; un champ inconnu donne l'erreur standard « Cannot query field » de GraphQL.

Seulement la lecture : aucune mutation. Bibliothèque standard de Python, aucune dépendance.
Les mots de passe des extensions (password, extPassword) sont toujours rendus vides.
"""

from __future__ import annotations

import base64
import hmac
import json
import os
import re
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

TOKEN_PATH = "/admin/api/api/token"
GQL_PATH = "/admin/api/api/gql"
TOKEN_TTL = int(os.environ.get("FREEPBX_TOKEN_TTL", "3600"))
# Portées qui ouvrent les requêtes du module Core (« gql » : toutes les portées GraphQL).
CORE_SCOPES = {"gql", "gql:core"}
MAX_BODY = 64 * 1024


class GraphQLError(Exception):
    """Erreur rendue dans la liste « errors » de la réponse GraphQL."""


# --------------------------------------------------------------------------- données
def b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


def load_extensions(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)["extensions"]
    out = []
    for e in raw:
        ext = str(e["extensionId"])
        tech = e.get("tech", "pjsip")
        device = {
            "deviceId": ext,
            "tech": tech,
            "dial": ("SIP/" if tech == "sip" else tech.upper() + "/") + ext,
            "devicetype": e.get("devicetype", "fixed"),
            "description": e.get("description", ext),
            "emergencyCid": e.get("emergencyCid", ""),
            "callerId": e.get("name", ext) + " <" + ext + ">",
            "sipdriver": "chan_sip" if tech == "sip" else "chan_pjsip",
            "user": {"id": b64("coreuser:" + ext)},
        }
        user = {
            "name": e.get("name", ext),
            "outboundCid": e.get("outboundCid", ""),
            "voicemail": "default",
            "ringtimer": 0,
            "noanswer": "",
            "noanswerDestination": "",
            "noanswerCid": "",
            "busyCid": "",
            "sipname": "",
            "password": "",
            "extPassword": "",
        }
        out.append({"id": b64("extension:" + ext), "extensionId": ext, "user": user, "coreDevice": device})
    return out


# --------------------------------------------------------------------------- GraphQL (sous-ensemble)
TOKEN_RE = re.compile(r'\s*(?:(\.\.\.)|([{}():,])|("(?:[^"\\]|\\.)*")|(-?\d+)|([_A-Za-z][_0-9A-Za-z]*)|(#[^\n]*))')


def tokenize(query: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    query = query.strip()
    while pos < len(query):
        m = TOKEN_RE.match(query, pos)
        if not m or m.end() == pos:
            raise GraphQLError("Syntax Error: Unexpected character at position %d." % pos)
        pos = m.end()
        spread, punct, string, number, name, comment = m.groups()
        if comment:
            continue
        if spread:
            raise GraphQLError("Fragments are not supported by this test server.")
        if punct:
            tokens.append(("p", punct))
        elif string is not None:
            tokens.append(("s", json.loads(string)))
        elif number is not None:
            tokens.append(("s", number))
        elif name:
            tokens.append(("n", name))
    return tokens


class Parser:
    def __init__(self, tokens: list[tuple[str, str]]):
        self.t = tokens
        self.i = 0

    def peek(self) -> tuple[str, str] | None:
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self, kind: str, value: str | None = None) -> str:
        tok = self.peek()
        if tok is None or tok[0] != kind or (value is not None and tok[1] != value):
            raise GraphQLError("Syntax Error: Expected %s, found %s." % (value or kind, tok[1] if tok else "<EOF>"))
        self.i += 1
        return tok[1]

    def document(self) -> list[dict]:
        tok = self.peek()
        if tok and tok[0] == "n":
            if tok[1] != "query":
                raise GraphQLError("Only read-only queries are supported by this test server.")
            self.i += 1
            if self.peek() and self.peek()[0] == "n":
                self.i += 1  # nom de l'opération
        sel = self.selection_set()
        if self.peek() is not None:
            raise GraphQLError("Syntax Error: Unexpected %s." % self.peek()[1])
        return sel

    def selection_set(self) -> list[dict]:
        self.take("p", "{")
        fields = []
        while self.peek() != ("p", "}"):
            if self.peek() == ("p", ","):
                self.i += 1
                continue
            fields.append(self.field())
        self.take("p", "}")
        if not fields:
            raise GraphQLError("Syntax Error: Expected Name, found }.")
        return fields

    def field(self) -> dict:
        name = self.take("n")
        alias = name
        if self.peek() == ("p", ":"):
            self.i += 1
            name = self.take("n")
        args: dict[str, str] = {}
        if self.peek() == ("p", "("):
            self.i += 1
            while self.peek() != ("p", ")"):
                if self.peek() == ("p", ","):
                    self.i += 1
                    continue
                key = self.take("n")
                self.take("p", ":")
                tok = self.peek()
                if tok is None or tok[0] not in ("s", "n"):
                    raise GraphQLError("Syntax Error: Expected a value for argument %s." % key)
                self.i += 1
                args[key] = tok[1]
            self.take("p", ")")
        sub = self.selection_set() if self.peek() == ("p", "{") else None
        return {"name": name, "alias": alias, "args": args, "sub": sub}


def project(value, sub: list[dict] | None, type_name: str):
    if sub is None:
        if isinstance(value, (dict, list)):
            raise GraphQLError('Field of type "%s" must have a selection of subfields.' % type_name)
        return value
    if isinstance(value, list):
        return [project(v, sub, type_name) for v in value]
    if value is None:
        return None
    if not isinstance(value, dict):
        raise GraphQLError('Field of type "%s" must not have a selection.' % type_name)
    out = {}
    for f in sub:
        if f["name"] not in value:
            raise GraphQLError('Cannot query field "%s" on type "%s".' % (f["name"], type_name))
        out[f["alias"]] = project(value[f["name"]], f["sub"], f["name"])
    return out


def resolve(fields: list[dict], extensions: list[dict]) -> dict:
    devices = [e["coreDevice"] for e in extensions]
    data = {}
    for f in fields:
        name, args = f["name"], f["args"]
        if name == "fetchAllExtensions":
            value = {"status": True, "message": "Extension's found successfully",
                     "totalCount": len(extensions), "extension": extensions}
        elif name == "fetchAllCoreDevices":
            value = {"status": True, "message": "Core Device's found successfully",
                     "totalCount": len(devices), "coreDevice": devices}
        elif name == "fetchExtension":
            found = [e for e in extensions if e["extensionId"] == args.get("extensionId")]
            if not found:
                raise GraphQLError("Extension not found (test server).")
            value = dict(found[0], status=True, message="Extension found successfully")
        elif name == "fetchCoreDevice":
            found = [d for d in devices if d["deviceId"] == args.get("device_id")]
            if not found:
                raise GraphQLError("Core Device not found (test server).")
            value = found[0]
        else:
            raise GraphQLError('Cannot query field "%s" on type "Query".' % name)
        data[f["alias"]] = project(value, f["sub"], name)
    return data


# --------------------------------------------------------------------------- HTTP
class State:
    def __init__(self, client_id: str, client_secret: str, extensions: list[dict]):
        self.client_id = client_id
        self.client_secret = client_secret
        self.extensions = extensions
        self.tokens: dict[str, tuple[float, set[str]]] = {}
        self.lock = threading.Lock()

    def issue(self, scopes: set[str]) -> str:
        token = secrets.token_urlsafe(48)
        with self.lock:
            now = time.monotonic()
            self.tokens = {k: v for k, v in self.tokens.items() if v[0] > now}
            self.tokens[token] = (now + TOKEN_TTL, scopes)
        return token

    def scopes_of(self, token: str) -> set[str] | None:
        with self.lock:
            entry = self.tokens.get(token)
        if entry is None or entry[0] <= time.monotonic():
            return None
        return entry[1]


class Handler(BaseHTTPRequestHandler):
    server_version = "FreePBX-test-lab"
    sys_version = ""
    state: State

    def log_message(self, fmt, *args):  # journal court, sans en-têtes (ni jetons)
        sys.stderr.write("%s %s\n" % (self.command, self.path.split("?")[0]))

    def send_json(self, code: int, payload: dict, extra: dict | None = None):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_body(self) -> bytes | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if length < 0 or length > MAX_BODY:
            return None
        return self.rfile.read(length)

    def oauth_error(self, code: int, error: str, description: str):
        extra = {"WWW-Authenticate": 'Basic realm="OAuth"'} if code == 401 else None
        self.send_json(code, {"error": error, "error_description": description, "message": description}, extra)

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok"})
            return
        self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        body = self.read_body()
        if body is None:
            self.send_json(413, {"error": "request_too_large"})
        elif path == TOKEN_PATH:
            self.token(body)
        elif path == GQL_PATH:
            self.gql(body)
        else:
            self.send_json(404, {"error": "not_found"})

    def client_credentials(self, form: dict) -> tuple[str, str]:
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Basic "):
            try:
                user, _, secret = base64.b64decode(auth[6:]).decode().partition(":")
                return user, secret
            except (ValueError, UnicodeDecodeError):
                return "", ""
        # RFC 6749, section 2.3.1 : identifiants permis aussi dans le corps.
        return form.get("client_id", [""])[0], form.get("client_secret", [""])[0]

    def token(self, body: bytes):
        form = parse_qs(body.decode("utf-8", "replace"))
        if form.get("grant_type", [""])[0] != "client_credentials":
            self.oauth_error(400, "unsupported_grant_type", "The authorization grant type is not supported by the authorization server.")
            return
        user, secret = self.client_credentials(form)
        st = self.state
        if not (hmac.compare_digest(user, st.client_id) and hmac.compare_digest(secret, st.client_secret)):
            self.oauth_error(401, "invalid_client", "Client authentication failed")
            return
        scopes = set(form.get("scope", [""])[0].replace("+", " ").split())
        if not scopes or not scopes <= CORE_SCOPES | {"gql:framework"}:
            self.oauth_error(400, "invalid_scope", "The requested scope is invalid, unknown, or malformed")
            return
        token = self.state.issue(scopes)
        self.send_json(200, {"token_type": "Bearer", "expires_in": TOKEN_TTL, "access_token": token})

    def gql(self, body: bytes):
        auth = self.headers.get("Authorization", "")
        scopes = self.state.scopes_of(auth[7:]) if auth.startswith("Bearer ") else None
        if scopes is None:
            self.oauth_error(401, "access_denied", "The resource owner or authorization server denied the request.")
            return
        if not scopes & CORE_SCOPES:
            self.oauth_error(403, "access_denied", "The access token does not grant the gql:core scope.")
            return
        try:
            req = json.loads(body or b"{}")
            query = req.get("query") if isinstance(req, dict) else None
            if not isinstance(query, str) or query.strip() == "":
                raise GraphQLError("Syntax Error: Unexpected <EOF>.")
            data = resolve(Parser(tokenize(query)).document(), self.state.extensions)
        except json.JSONDecodeError:
            self.send_json(400, {"errors": [{"message": "Syntax Error: invalid JSON body."}]})
            return
        except GraphQLError as e:
            self.send_json(200, {"errors": [{"message": str(e)}]})
            return
        self.send_json(200, {"data": data})


def make_server(host: str, port: int, client_id: str, client_secret: str, data_path: str) -> ThreadingHTTPServer:
    Handler.state = State(client_id, client_secret, load_extensions(data_path))
    return ThreadingHTTPServer((host, port), Handler)


def main() -> int:
    client_id = os.environ.get("FREEPBX_CLIENT_ID", "")
    secret_file = os.environ.get("FREEPBX_CLIENT_SECRET_FILE", "")
    client_secret = os.environ.get("FREEPBX_CLIENT_SECRET", "")
    if secret_file:
        with open(secret_file, encoding="utf-8") as f:
            client_secret = f.read().strip()
    if not client_id or not client_secret:
        sys.stderr.write("FREEPBX_CLIENT_ID et FREEPBX_CLIENT_SECRET (ou _FILE) sont requis\n")
        return 2
    data = os.environ.get("FREEPBX_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json"))
    port = int(os.environ.get("FREEPBX_PORT", "8080"))
    httpd = make_server(os.environ.get("FREEPBX_HOST", "0.0.0.0"), port, client_id, client_secret, data)  # NOSONAR conteneur du labo
    sys.stderr.write("faux FreePBX à l'écoute sur le port %d\n" % port)
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
