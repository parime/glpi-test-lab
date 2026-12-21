#!/usr/bin/env python3
"""Faux serveur de l'API REST de Wazo Platform (wazo-auth et wazo-confd), pour tester
glpi-telephony-inventory.

Bâti uniquement sur la documentation officielle de Wazo Platform :
- vue d'ensemble des API REST et passage par le serveur web (préfixes /api/auth et /api/confd,
  en-têtes X-Auth-Token et Wazo-Tenant) :
  https://wazo-platform.org/documentation (Authentication, Configuration) ;
  https://wazo-platform.org/uc-doc/api_sdk/rest_api/
- jeton : POST /api/auth/0.1/token, authentification basique, corps {"expiration": n} (7200 par
  défaut, 315360000 au plus), réponse {"data": {token, expires_at, utc_expires_at, issued_at,
  utc_issued_at, auth_id, xivo_uuid, acl, session_uuid, metadata}}, en-tête
  Wazo-Sessions-Revoked ; échec {"reason": ["Authentication Failed"], "timestamp": [...],
  "status_code": 401} :
  https://github.com/wazo-platform/wazo-auth/blob/master/wazo_auth/plugins/http/tokens/api.yml ;
  https://github.com/wazo-platform/wazo-auth/blob/master/wazo_auth/plugins/http/tokens/http.py ;
  https://github.com/wazo-platform/wazo-auth/blob/master/wazo_auth/http.py
- appareils : GET /api/confd/1.1/devices et /devices/{id} (id, description, ip, mac, model, plugin,
  options, sn, status, template_id, vendor, version, tenant_uuid, is_new), ACL confd.devices.read :
  https://github.com/wazo-platform/wazo-confd/blob/master/wazo_confd/plugins/device/api.yml
- lignes : GET /api/confd/1.1/lines (LineView : caller_id_*, device_id, position, endpoint_sip,
  extensions, users...), ACL confd.lines.read :
  https://github.com/wazo-platform/wazo-confd/blob/master/wazo_confd/plugins/line/api.yml
- utilisateurs : GET /api/confd/1.1/users, vues directory et summary, ACL confd.users.read :
  https://github.com/wazo-platform/wazo-confd/blob/master/wazo_confd/plugins/user/api.yml ;
  https://github.com/wazo-platform/wazo-confd/blob/master/wazo_confd/plugins/user/schema.py
- paramètres communs des listes (limit, offset, order, direction, search, recurse) et réponse
  {"items": [...], "total": n} :
  https://github.com/wazo-platform/wazo-confd/blob/master/wazo_confd/plugins/api/api.yml
- erreurs d'authentification de wazo-confd (401, error_id « unauthorized », details.reason
  « not_found_or_expired » ou « missing_permission_or_invalid_tenant ») :
  https://github.com/wazo-platform/xivo-lib-python/blob/master/xivo/http_exceptions.py ;
  https://github.com/wazo-platform/xivo-lib-python/blob/master/xivo/rest_api_helpers.py

Le compte du labo n'a que les ACL de lecture : toute écriture (POST, PUT, DELETE) reçoit le 401 de
wazo-confd pour une permission manquante. Les deux GET qui modifient un appareil
(/devices/{id}/autoprov et /devices/{id}/synchronize) sont refusés de la même façon et comptés
dans « state.writes », pour vérifier qu'un client ne les appelle jamais.

Hors documentation (choix du faux serveur) : la recherche « search » compare sans casse le texte
des champs de premier niveau ; un chemin inconnu donne 404 {"message": "Not Found"}.

Bibliothèque standard de Python, aucune dépendance.
"""

from __future__ import annotations

import base64
import hmac
import json
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

AUTH_PREFIX = "/api/auth/0.1"
CONFD_PREFIX = "/api/confd/1.1"
TOKEN_PATH = AUTH_PREFIX + "/token"
DEFAULT_EXPIRATION = 7200
MAX_EXPIRATION = 315360000
MAX_BODY = 64 * 1024
READ_ACL = ["confd.devices.read", "confd.lines.read", "confd.users.read"]
XIVO_UUID = "6f1c9a52-0d3e-4c55-9b0a-5d2f6c1e7a40"
RESOURCES = ("devices", "lines", "users")


# --------------------------------------------------------------------------- données
def link(base: str, kind: str, ident) -> list[dict]:
    return [{"rel": kind, "href": "%s%s/%s/%s" % (base, CONFD_PREFIX, kind, ident)}]


def load_data(path: str, base: str) -> dict:
    """Développe data.json (forme compacte) en objets tels que wazo-confd les renvoie."""
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    tenants = {t["uuid"]: t.get("parent") for t in raw["tenants"]}
    users = {}
    for u in raw["users"]:
        users[u["uuid"]] = u
    devices = []
    for d in raw["devices"]:
        devices.append({
            "id": d["id"],
            "description": d.get("description", ""),
            "ip": d.get("ip"),
            "mac": d.get("mac"),
            "model": d.get("model"),
            "plugin": d.get("plugin"),
            "options": {"switchboard": False},
            "sn": d.get("sn"),
            "status": d.get("status", "configured"),
            "template_id": d.get("template_id", "defaultconfigdevice"),
            "vendor": d.get("vendor"),
            "version": d.get("version"),
            "tenant_uuid": d["tenant"],
            "is_new": d["tenant"] == raw["tenants"][0]["uuid"] and d.get("status") == "autoprov",
            "links": link(base, "devices", d["id"]),
        })
    lines = []
    for ln in raw["lines"]:
        user = users.get(ln.get("user", ""))
        exten_id = 100 + ln["id"]
        device = ln.get("device")
        lines.append({
            "id": ln["id"],
            "name": ln["name"],
            "tenant_uuid": ln["tenant"],
            "context": ln.get("context", "default"),
            "caller_id_name": ("%s %s" % (user["firstname"], user["lastname"])).strip() if user else None,
            "caller_id_num": ln.get("exten"),
            "device_id": device,
            "device_slot": ln.get("position", 1) if device else None,
            "position": ln.get("position", 1),
            "protocol": "sip",
            "provisioning_extension": ln.get("provisioning_code"),
            "provisioning_code": ln.get("provisioning_code"),
            "registrar": "default",
            "is_webrtc": bool(ln.get("webrtc", False)),
            "application": None,
            "endpoint_sip": {
                "uuid": ln["endpoint_uuid"],
                "name": ln["name"],
                "label": ln.get("exten") or ln["name"],
                "auth_section_options": [["username", ln["name"]]],
                "links": [{"rel": "endpoint_sip", "href": "%s%s/endpoints/sip/%s" % (base, CONFD_PREFIX, ln["endpoint_uuid"])}],
            },
            "endpoint_sccp": None,
            "endpoint_custom": None,
            "extensions": [{
                "id": exten_id, "context": ln.get("context", "default"), "exten": ln["exten"],
                "links": link(base, "extensions", exten_id),
            }] if ln.get("exten") else [],
            "users": [{
                "uuid": user["uuid"], "firstname": user["firstname"], "lastname": user["lastname"],
                "links": link(base, "users", user["uuid"]),
            }] if user else [],
            "links": link(base, "lines", ln["id"]),
        })
    out_users = []
    for u in raw["users"]:
        own = [ln for ln in lines if any(x["uuid"] == u["uuid"] for x in ln["users"])]
        out_users.append({"raw": u, "lines": own})
    return {"tenants": tenants, "devices": devices, "lines": lines, "users": out_users}


def user_view(entry: dict, view: str, base: str) -> dict:
    u, lines = entry["raw"], entry["lines"]
    first = lines[0] if lines else None
    exten = first["extensions"][0]["exten"] if first and first["extensions"] else None
    context = first["context"] if first else None
    if view == "directory":
        return {
            "id": u["id"], "uuid": u["uuid"], "line_id": first["id"] if first else None, "agent_id": None,
            "firstname": u["firstname"], "lastname": u["lastname"], "email": u.get("email"),
            "exten": exten, "mobile_phone_number": u.get("mobile_phone_number"), "voicemail_number": None,
            "userfield": None, "description": None, "context": context,
        }
    if view == "summary":
        return {
            "id": u["id"], "uuid": u["uuid"], "firstname": u["firstname"], "lastname": u["lastname"],
            "email": u.get("email"), "extension": exten, "context": context,
            "provisioning_code": first["provisioning_code"] if first else None,
            "protocol": "sip" if first else None, "subscription_type": 0,
            "is_webrtc": bool(first and first["is_webrtc"]),
        }
    return {
        "id": u["id"], "uuid": u["uuid"], "firstname": u["firstname"], "lastname": u["lastname"],
        "email": u.get("email"), "timezone": None, "language": u.get("language"), "country": None,
        "description": None, "caller_id": '"%s %s"' % (u["firstname"], u["lastname"]),
        "outgoing_caller_id": "default", "mobile_phone_number": u.get("mobile_phone_number"),
        "username": None, "password": None, "music_on_hold": None, "preprocess_subroutine": None,
        "userfield": None, "call_transfer_enabled": True, "dtmf_hangup_enabled": False,
        "call_record_outgoing_external_enabled": False, "call_record_outgoing_internal_enabled": False,
        "call_record_incoming_external_enabled": False, "call_record_incoming_internal_enabled": False,
        "online_call_record_enabled": False, "supervision_enabled": True, "ring_seconds": 30,
        "simultaneous_calls": 5, "subscription_type": 0, "enabled": True, "tenant_uuid": u["tenant"],
        "lines": [{
            "id": ln["id"], "name": ln["name"], "endpoint_sip": ln["endpoint_sip"], "endpoint_sccp": None,
            "endpoint_custom": None, "extensions": ln["extensions"], "links": ln["links"],
        } for ln in lines],
        "links": link(base, "users", u["uuid"]),
    }


# --------------------------------------------------------------------------- état
class State:
    def __init__(self, username: str, password: str, data: dict, acl: list[str], tenant: str):
        self.username = username
        self.password = password
        self.data = data
        self.acl = acl
        self.tenant = tenant
        self.tokens: dict[str, float] = {}
        self.writes = 0
        self.lock = threading.Lock()

    def issue(self, expiration: int) -> dict:
        token = str(uuid.uuid4())
        now = time.time()
        with self.lock:
            self.tokens[token] = now + expiration

        def iso(ts: float, utc: bool) -> str:
            moment = datetime.fromtimestamp(ts, timezone.utc) if utc else datetime.fromtimestamp(ts)
            return moment.replace(tzinfo=None).isoformat()

        return {
            "metadata": {"uuid": str(uuid.uuid5(uuid.NAMESPACE_DNS, self.username)), "tenant_uuid": self.tenant,
                         "auth_id": str(uuid.uuid5(uuid.NAMESPACE_DNS, self.username)), "pbx_user_uuid": None,
                         "xivo_uuid": XIVO_UUID, "purpose": "external_api"},
            "token": token,
            "expires_at": iso(now + expiration, False), "utc_expires_at": iso(now + expiration, True),
            "issued_at": iso(now, False), "utc_issued_at": iso(now, True),
            "auth_id": str(uuid.uuid5(uuid.NAMESPACE_DNS, self.username)),
            "xivo_user_uuid": None, "xivo_uuid": XIVO_UUID, "acl": list(self.acl),
            "session_uuid": str(uuid.uuid4()),
        }

    def valid(self, token: str) -> bool:
        with self.lock:
            expires = self.tokens.get(token)
        return expires is not None and expires > time.time()

    def subtree(self, tenant: str) -> set[str]:
        found = {tenant}
        changed = True
        while changed:
            changed = False
            for child, parent in self.data["tenants"].items():
                if parent in found and child not in found:
                    found.add(child)
                    changed = True
        return found


# --------------------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    state: State
    server_version = "nginx"
    sys_version = ""

    def log_message(self, fmt, *args):  # journal sans en-têtes ni jeton
        sys.stderr.write("%s %s\n" % (self.command, urlsplit(self.path).path))

    def send_json(self, code: int, payload, headers: dict | None = None):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_body(self) -> bytes | None:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            self.send_json(413, {"message": "Request Entity Too Large"})
            return None
        return self.rfile.read(length) if length else b""

    def base(self) -> str:
        return "https://" + (self.headers.get("Host") or "wazo-api")

    # ----------------------------------------------------------------- wazo-auth
    def auth_error(self, code: int, reason: str):
        self.send_json(code, {"reason": [reason], "timestamp": [time.time()], "status_code": code})

    def credentials(self) -> tuple[str, str] | None:
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Basic "):
            return None
        try:
            decoded = base64.b64decode(auth[6:], validate=True)
        except ValueError:
            return None
        for charset in ("utf-8", "latin-1"):
            try:
                text = decoded.decode(charset)
                break
            except UnicodeDecodeError:
                continue
        if ":" not in text:
            return None
        login, _, password = text.partition(":")
        return login, password

    def create_token(self, body: bytes):
        try:
            args = json.loads(body or b"null")
        except json.JSONDecodeError:
            self.auth_error(400, "{'_schema': ['Invalid input type.']}")
            return
        if args is None:
            args = {}
        if not isinstance(args, dict):
            self.auth_error(400, "{'_schema': ['Invalid input type.']}")
            return
        expiration = args.get("expiration", DEFAULT_EXPIRATION)
        if isinstance(expiration, bool) or not isinstance(expiration, int) or not 1 <= expiration <= MAX_EXPIRATION:
            self.auth_error(400, "{'expiration': ['Must be greater than or equal to 1 and less than or equal to %d.']}" % MAX_EXPIRATION)
            return
        creds = self.credentials()
        st = self.state
        if creds is None or not (hmac.compare_digest(creds[0].encode(), st.username.encode())
                                 and hmac.compare_digest(creds[1].encode(), st.password.encode())):
            self.auth_error(401, "Authentication Failed")
            return
        self.send_json(200, {"data": st.issue(expiration)}, {"Wazo-Sessions-Revoked": "0"})

    # ----------------------------------------------------------------- wazo-confd
    def unauthorized(self, token: str, reason: str, required: str | None, tenant: str | None = None):
        details = {"invalid_token": token, "reason": reason}
        if reason == "missing_permission_or_invalid_tenant":
            details.update({"required_access": required, "tenant_uuid": tenant})
        elif required:
            details["required_access"] = required
        self.send_json(401, {"message": "Unauthorized", "error_id": "unauthorized", "details": details,
                             "timestamp": time.time()})

    def confd(self, method: str, path: str, query: dict):
        parts = path[len(CONFD_PREFIX):].strip("/").split("/")
        kind = parts[0]
        if kind not in RESOURCES or len(parts) > 3:
            self.send_json(404, {"message": "Not Found"})
            return
        verb = {"GET": "read", "POST": "create", "PUT": "update", "DELETE": "delete"}.get(method, "read")
        if len(parts) == 1:
            required = "confd.%s.%s" % (kind, verb)
        elif len(parts) == 2:
            required = "confd.%s.%s.%s" % (kind, parts[1], verb)
        else:
            required = "confd.%s.%s.%s.%s" % (kind, parts[1], parts[2], verb)
        token = self.headers.get("X-Auth-Token", "")
        if not self.state.valid(token):
            self.unauthorized(token, "not_found_or_expired", required)
            return
        st = self.state
        tenant = self.headers.get("Wazo-Tenant") or st.tenant
        allowed_acl = method == "GET" and len(parts) <= 2 and ("confd.%s.read" % kind) in st.acl
        if not allowed_acl or tenant not in st.subtree(st.tenant):
            if method != "GET" or len(parts) == 3:
                with st.lock:
                    st.writes += 1
            self.unauthorized(token, "missing_permission_or_invalid_tenant", required, tenant)
            return
        recurse = query.get("recurse", ["false"])[0].lower() == "true"
        tenants = st.subtree(tenant) if recurse else {tenant}
        if kind == "users":
            view = query.get("view", [""])[0]
            if view not in ("", "directory", "summary", "line_presence"):
                self.send_json(400, {"message": "Input Error - view: Must be one of: directory, summary, line_presence.",
                                     "error_id": "invalid-data", "details": {}, "timestamp": time.time()})
                return
            items = [user_view(u, view if view != "line_presence" else "", self.base())
                     for u in st.data["users"] if u["raw"]["tenant"] in tenants]
            key = "uuid"
        else:
            items = [x for x in st.data[kind] if x["tenant_uuid"] in tenants]
            key = "id"
        if len(parts) == 2:
            found = [x for x in items if str(x[key]) == parts[1]]
            if not found:
                singular = {"devices": "Device", "lines": "Line", "users": "User"}[kind]
                self.send_json(404, {"message": "Resource Not Found - %s was not found ('%s': '%s')" % (singular, key, parts[1]),
                                     "error_id": "not-found", "details": {"resource": kind[:-1]}, "timestamp": time.time()})
                return
            self.send_json(200, found[0])
            return
        self.list_items(items, query)

    def list_items(self, items: list[dict], query: dict):
        search = query.get("search", [""])[0].lower()
        if search:
            items = [x for x in items if any(search in str(v).lower() for v in x.values()
                                             if isinstance(v, (str, int)) and not isinstance(v, bool))]
        total = len(items)
        order = query.get("order", [""])[0]
        if order:
            items = sorted(items, key=lambda x: (x.get(order) is None, str(x.get(order) or "")),
                           reverse=query.get("direction", ["asc"])[0] == "desc")
        try:
            offset = max(0, int(query.get("offset", ["0"])[0]))
            limit = query.get("limit", [""])[0]
            limit = int(limit) if limit != "" else None
        except ValueError:
            self.send_json(400, {"message": "Input Error - limit, offset: Not a valid integer.", "error_id": "invalid-data",
                                 "details": {}, "timestamp": time.time()})
            return
        items = items[offset:] if limit is None else items[offset:offset + max(0, limit)]
        self.send_json(200, {"items": items, "total": total})

    # ----------------------------------------------------------------- routage
    def route(self, method: str):
        split = urlsplit(self.path)
        path = re.sub(r"/{2,}", "/", split.path)
        if method == "POST" and path == TOKEN_PATH:
            body = self.read_body()
            if body is not None:
                self.create_token(body)
            return
        if path.startswith(CONFD_PREFIX + "/"):
            if method in ("POST", "PUT"):
                if self.read_body() is None:
                    return
            self.confd(method, path, parse_qs(split.query))
            return
        if path == TOKEN_PATH:
            self.send_json(405, {"message": "The method is not allowed for the requested URL."})
            return
        self.send_json(404, {"message": "Not Found"})

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PUT(self):
        self.route("PUT")

    def do_DELETE(self):
        self.route("DELETE")


def make_server(host: str, port: int, username: str, password: str, data_path: str,
                acl: list[str] | None = None, base: str = "https://wazo-api") -> ThreadingHTTPServer:
    data = load_data(data_path, base)
    with open(data_path, encoding="utf-8") as f:
        master = json.load(f)["tenants"][0]["uuid"]
    # Une sous-classe par serveur : deux serveurs (tests) ne partagent jamais leur état.
    handler = type("WazoHandler", (Handler,), {"state": State(username, password, data, READ_ACL if acl is None else acl, master)})
    return ThreadingHTTPServer((host, port), handler)


def main() -> int:
    username = os.environ.get("WAZO_USERNAME", "")
    password = os.environ.get("WAZO_PASSWORD", "")
    if not username or not password:
        sys.stderr.write("WAZO_USERNAME et WAZO_PASSWORD sont requis\n")
        return 2
    data = os.environ.get("WAZO_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json"))
    port = int(os.environ.get("WAZO_PORT", "8080"))
    httpd = make_server(os.environ.get("WAZO_HOST", "0.0.0.0"), port, username, password, data)  # NOSONAR conteneur du labo
    sys.stderr.write("faux Wazo à l'écoute sur le port %d\n" % port)
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
