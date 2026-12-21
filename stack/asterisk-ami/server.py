#!/usr/bin/env python3
"""Faux serveur AMI (Asterisk Manager Interface), pour tester glpi-telephony-inventory.

Bâti sur la documentation officielle d'Asterisk et, pour les textes exacts des réponses, sur son
code source :
- protocole : messages de lignes « Clé: valeur » terminées par \\r\\n, message terminé par une ligne
  vide, listes d'événements « EventList: start » puis « EventList: Complete » :
  https://docs.asterisk.org/Configuration/Interfaces/Asterisk-Manager-Interface-AMI/AMI-v2-Specification/
- actions Login, Logoff, PJSIPShowEndpoints, PJSIPShowContacts et leurs événements EndpointList,
  EndpointListComplete, ContactList, ContactListComplete :
  https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Actions/Login/
  https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Actions/Logoff/
  https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Actions/PJSIPShowEndpoints/
  https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Actions/PJSIPShowContacts/
  https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Events/EndpointList/
  https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Events/ContactList/
- bannière, messages « Authentication accepted », « Authentication failed », « Permission denied »,
  « Invalid/unknown command », « Thanks for all the fish. » (main/manager.c) et accusés des listes
  (res/res_pjsip/pjsip_configuration.c, res/res_pjsip/pjsip_options.c) :
  https://github.com/asterisk/asterisk/blob/master/main/manager.c

SIPpeers (chan_sip) n'est pas simulé : chan_sip est retiré depuis Asterisk 21 et ses événements
PeerEntry ne sont plus documentés. Lecture seule : toute autre action reçoit l'erreur
« Invalid/unknown command » d'Asterisk. Bibliothèque standard de Python, aucune dépendance.
"""

from __future__ import annotations

import hmac
import json
import os
import socketserver
import sys
import time

AMI_VERSION = "14.0.0"
MAX_LINE = 4096
MAX_LINES = 64
IDLE_TIMEOUT = 60
# Expiration fixe des contacts (époque Unix du 2026-03-10 10:00:00 UTC) : jamais d'heure calculée.
EXPIRATION = 1773136800


def load_endpoints(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["endpoints"]


def contact_uri(name: str, c: dict) -> str:
    uri = "sip:%s@%s:%d" % (name, c["ip"], int(c.get("port", 5060)))
    if c.get("transport", "udp") != "udp":
        uri += ";transport=" + c["transport"]
    return uri


def endpoint_events(endpoints: list[dict]) -> list[list[tuple[str, str]]]:
    events = []
    for e in endpoints:
        c = e.get("contact")
        events.append([
            ("Event", "EndpointList"),
            ("ObjectType", "endpoint"),
            ("ObjectName", e["name"]),
            ("Transport", "transport-" + (c or {}).get("transport", "udp")),
            ("Aor", e["name"]),
            ("Auths", e["name"]),
            ("OutboundAuths", ""),
            ("Contacts", (e["name"] + "/" + contact_uri(e["name"], c) + ",") if c else ""),
            ("DeviceState", "Not in use" if c and c.get("status") != "Unreachable" else "Unavailable"),
            ("ActiveChannels", ""),
        ])
    return events


def contact_events(endpoints: list[dict]) -> list[list[tuple[str, str]]]:
    events = []
    for i, e in enumerate(endpoints):
        c = e.get("contact")
        if not c:
            continue
        fields = [
            ("Event", "ContactList"),
            ("ObjectType", "contact"),
            ("ObjectName", "%s;@%08x" % (e["name"], 0x5eed0000 + i)),
        ]
        if c.get("via"):
            fields += [("ViaAddr", c["via"]), ("ViaPort", str(c.get("port", 5060)))]
        fields += [
            ("QualifyTimeout", "3.000"),
            ("CallId", "%08x-fictif@%s" % (0xca11 + i, c["ip"])),
            ("RegServer", ""),
            ("PruneOnBoot", "false"),
            ("Path", ""),
            ("Endpoint", e["name"]),
            ("AuthenticateQualify", "false"),
            ("Uri", contact_uri(e["name"], c)),
            ("QualifyFrequency", "60"),
            ("UserAgent", c.get("user_agent", "")),
            ("ExpirationTime", str(EXPIRATION)),
            ("OutboundProxy", ""),
            ("Status", c.get("status", "Unknown")),
            ("RoundtripUsec", str(c.get("rtt", 0))),
            ("Qualify2xxOnly", "false"),
        ]
        events.append(fields)
    return events


def render(fields: list[tuple[str, str]]) -> bytes:
    return ("".join("%s: %s\r\n" % kv for kv in fields) + "\r\n").encode()


class Handler(socketserver.StreamRequestHandler):
    username = ""
    secret = ""
    endpoints: list[dict] = []
    login_delay = 1.0

    def setup(self):
        super().setup()
        self.request.settimeout(IDLE_TIMEOUT)
        self.authenticated = False

    def read_message(self) -> dict[str, str] | None:
        message: dict[str, str] = {}
        for _ in range(MAX_LINES):
            raw = self.rfile.readline(MAX_LINE)
            if not raw:
                return None
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line == "":
                if message:
                    return message
                continue
            key, _, value = line.partition(":")
            message.setdefault(key.strip().lower(), value.strip())
        return None  # message trop long : connexion fermée

    def reply(self, msg: dict[str, str], response: str, message: str | None = None, listflag: str | None = None):
        fields = [("Response", response)]
        if msg.get("actionid"):
            fields.append(("ActionID", msg["actionid"]))
        if listflag:
            fields.append(("EventList", listflag))
        if message is not None:
            fields.append(("Message", message))
        self.wfile.write(render(fields))

    def send_list(self, msg: dict[str, str], ack: str, events, complete: str, empty: str):
        if not events:
            # Asterisk : astman_send_error(s, m, "No Contacts found\n"), saut de ligne compris.
            self.reply(msg, "Error", empty + "\n")
            return
        self.reply(msg, "Success", ack, "start")
        action_id = [("ActionID", msg["actionid"])] if msg.get("actionid") else []
        for event in events:
            self.wfile.write(render(event[:1] + action_id + event[1:]))
        self.wfile.write(render([("Event", complete)] + action_id + [("EventList", "Complete"), ("ListItems", str(len(events)))]))

    def handle(self):
        sys.stderr.write("connexion de %s\n" % self.client_address[0])
        self.wfile.write(("Asterisk Call Manager/%s\r\n" % AMI_VERSION).encode())
        while True:
            try:
                msg = self.read_message()
            except OSError:
                return
            if msg is None:
                return
            action = msg.get("action", "")
            sys.stderr.write("Action: %s\n" % (action or "-"))
            low = action.lower()
            if not action:
                self.reply(msg, "Error", "Missing action in request")
            elif not self.authenticated and low not in ("login", "logoff", "challenge"):
                self.reply(msg, "Error", "Permission denied")
            elif low == "login":
                if self.authenticated:
                    self.reply(msg, "Success", "Already authenticated")
                    continue
                ok = hmac.compare_digest(msg.get("username", ""), self.username) and hmac.compare_digest(
                    msg.get("secret", ""), self.secret
                ) and msg.get("authtype", "plain").lower() == "plain"
                if not ok:
                    time.sleep(self.login_delay)
                    self.reply(msg, "Error", "Authentication failed")
                    return
                self.authenticated = True
                self.reply(msg, "Success", "Authentication accepted")
            elif low == "logoff":
                self.reply(msg, "Goodbye", "Thanks for all the fish.")
                return
            elif low == "pjsipshowendpoints":
                self.send_list(msg, "A listing of Endpoints follows, presented as EndpointList events",
                               endpoint_events(self.endpoints), "EndpointListComplete", "No endpoints found")
            elif low == "pjsipshowcontacts":
                self.send_list(msg, "A listing of Contacts follows, presented as ContactList events",
                               contact_events(self.endpoints), "ContactListComplete", "No Contacts found")
            else:
                self.reply(msg, "Error",
                           "Invalid/unknown command: %s. Use Action: ListCommands to show available commands." % action)


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_server(host: str, port: int, username: str, secret: str, data_path: str, login_delay: float = 1.0) -> Server:
    Handler.username = username
    Handler.secret = secret
    Handler.endpoints = load_endpoints(data_path)
    Handler.login_delay = login_delay
    return Server((host, port), Handler)


def main() -> int:
    username = os.environ.get("AMI_USERNAME", "")
    secret = os.environ.get("AMI_SECRET", "")
    if not username or not secret:
        sys.stderr.write("AMI_USERNAME et AMI_SECRET sont requis\n")
        return 2
    data = os.environ.get("AMI_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json"))
    port = int(os.environ.get("AMI_PORT", "5038"))
    server = make_server(os.environ.get("AMI_HOST", "0.0.0.0"), port, username, secret, data)  # NOSONAR conteneur du labo
    sys.stderr.write("faux AMI à l'écoute sur le port %d\n" % port)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
