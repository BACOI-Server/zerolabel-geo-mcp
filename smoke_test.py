#!/usr/bin/env python3
"""End-to-end MCP smoke test: talks to server.py over real stdio, like a client does.

    python3 smoke_test.py            # offline, no network
    python3 smoke_test.py --live     # also audits the project's own public page

Exit code 0 means the handshake, the tool listing and all three tools answered on
the wire. This is the check CI runs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "server.py")

failures = []


def check(label, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print("%-46s %s %s" % (label, status, detail))
    if not condition:
        failures.append(label)
    return condition


class Client:
    def __init__(self):
        self.proc = subprocess.Popen(
            [sys.executable, SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1,
            cwd=HERE)
        self.next_id = 0

    def send(self, method, params=None, notify=False):
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        if not notify:
            self.next_id += 1
            message["id"] = self.next_id
        self.proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        if notify:
            return None
        line = self.proc.stdout.readline()
        if not line:
            stderr = self.proc.stderr.read()
            raise RuntimeError("server closed stdout. stderr:\n" + stderr)
        return json.loads(line)

    def close(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        try:
            return self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            return None


def main() -> int:
    live = "--live" in sys.argv
    print("ZeroLabel GEO MCP smoke test")
    print("server: %s" % SERVER)
    print("")

    client = Client()
    try:
        started = time.time()
        init = client.send("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {"roots": {"listChanged": False}},
            "clientInfo": {"name": "smoke-test", "version": "1.0"},
        })
        result = init.get("result", {})
        check("initialize: protocolVersion echoed", result.get("protocolVersion") == "2025-06-18",
              result.get("protocolVersion"))
        check("initialize: tools capability", "tools" in result.get("capabilities", {}))
        check("initialize: serverInfo name", bool(result.get("serverInfo", {}).get("name")),
              result.get("serverInfo", {}).get("name", ""))
        print("   handshake %.0f ms" % ((time.time() - started) * 1000))

        client.send("notifications/initialized", notify=True)

        ping = client.send("ping")
        check("ping", ping.get("result") == {})

        listing = client.send("tools/list")
        tools = listing.get("result", {}).get("tools", [])
        names = [tool.get("name") for tool in tools]
        check("tools/list: three tools", len(tools) == 3, ", ".join(names))
        for tool in tools:
            schema = tool.get("inputSchema", {})
            check("schema %s" % tool.get("name"),
                  schema.get("type") == "object" and bool(schema.get("properties")))

        audit_args = {
            "business_name": "Harbor Crab House",
            "industry": "restaurant",
            "checks": {"consistency": "yes", "pin": "yes", "page": "yes", "specifics": "partial",
                       "menu": "partial", "reviews": "yes", "replies": "no", "faq": "no",
                       "crawl": "yes", "structured": "no"},
            "live_check": False,
        }
        response = client.send("tools/call", {"name": "geo_audit_score", "arguments": audit_args})
        audit = response.get("result", {})
        text = (audit.get("content") or [{}])[0].get("text", "")
        check("tools/call geo_audit_score", not audit.get("isError"), "%d chars" % len(text))
        check("  score present", "Score:" in text,
              [line for line in text.splitlines() if line.startswith("**Score")][:1])

        files_args = {
            "business_name": "Harbor Crab House", "industry": "restaurant",
            "website": "https://example.test", "address_line": "12 Harbor-gil",
            "city": "Yeongdeok", "country": "KR", "phone": "+82-54-000-0000",
            "opening_hours": [{"day": "mon", "open": "11:00", "close": "21:00"},
                              {"day": "sun", "closed": True}],
            "menu": [{"name": "Snow crab set", "price": "80,000 KRW"}],
            "faq": [{"question": "Do you take bookings?",
                     "answer": "By phone, one day ahead."}],
        }
        response = client.send("tools/call", {"name": "generate_geo_files",
                                              "arguments": files_args})
        files = response.get("result", {})
        text = (files.get("content") or [{}])[0].get("text", "")
        check("tools/call generate_geo_files", not files.get("isError"), "%d chars" % len(text))
        check("  JSON-LD block", 'application/ld+json' in text)
        check("  llms.txt block", "/llms.txt" in text)
        check("  FAQPage block", '"@type": "FAQPage"' in text)

        response = client.send("tools/call", {"name": "zerolabel_blind_rubric", "arguments": {
            "question": "Does a small restaurant need its own website?",
            "responses": [
                {"author": "model-one", "text": "Yes: one page with menu, hours and parking."},
                {"author": "model-two", "text": "No, a map listing is enough."},
                {"author": "model-three", "text": "Depends on whether you take bookings."},
            ],
            "seed": 11,
        }})
        blind = response.get("result", {})
        text = (blind.get("content") or [{}])[0].get("text", "")
        check("tools/call zerolabel_blind_rubric", not blind.get("isError"), "%d chars" % len(text))
        check("  answer key hidden from prompt", "Answer key" in text and "model-one" not in text.split("Answer key")[0])

        error = client.send("tools/call", {"name": "not_a_tool", "arguments": {}})
        check("unknown tool is rejected", "error" in error, str(error.get("error", {}).get("code")))

        if live:
            started = time.time()
            response = client.send("tools/call", {"name": "geo_audit_score", "arguments": {
                "business_name": "BACOI GEO scorer", "industry": "pro", "live_check": True,
                "website": "https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/"}})
            text = (response.get("result", {}).get("content") or [{}])[0].get("text", "")
            check("live site scan", "What the live scan saw" in text,
                  "%.1fs" % (time.time() - started))

        code = client.close()
        check("server exits cleanly on stdin close", code == 0, "exit=%s" % code)
    finally:
        if client.proc.poll() is None:
            client.proc.kill()

    print("")
    if failures:
        print("%d FAILED: %s" % (len(failures), ", ".join(failures)))
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
