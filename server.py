#!/usr/bin/env python3
"""ZeroLabel GEO MCP server — zero dependencies, zero API keys.

    python3 server.py              # MCP over stdio (Claude Desktop, Claude Code, Cursor, ...)
    python3 server.py --http       # MCP over HTTP on 127.0.0.1:8765 for URL-based clients
    python3 server.py --check      # self-test: load the tools and run one of each

Nothing leaves the machine except the public website URL you ask it to audit.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from zerolabel_geo_mcp import catalog, protocol, tools  # noqa: E402


def run_stdio() -> int:
    protocol.log("stdio ready, %d tools, v%s" % (len(tools.TOOLS), catalog.VERSION))
    stream_in = sys.stdin
    try:
        stream_in.reconfigure(encoding="utf-8")  # Python 3.7+
    except AttributeError:  # pragma: no cover
        pass
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:  # pragma: no cover
        pass
    while True:
        try:
            line = stream_in.readline()
        except KeyboardInterrupt:
            return 0
        if not line:
            return 0
        response = protocol.handle_line(line)
        if response is None:
            continue
        try:
            sys.stdout.write(response + "\n")
            sys.stdout.flush()
        except BrokenPipeError:
            return 0


def run_check() -> int:
    """A one-shot self-test that touches each tool once and prints what it got."""
    checks = []
    score_out = tools.geo_audit_score({
        "business_name": "Sample Shop", "industry": "restaurant",
        "checks": {"consistency": "yes", "pin": "yes", "page": "yes", "specifics": "partial",
                   "menu": "no", "reviews": "yes", "replies": "partial", "faq": "no",
                   "crawl": "yes", "structured": "no"},
        "live_check": False, "language": "en",
    })
    checks.append(("geo_audit_score", not score_out["isError"],
                   score_out["content"][0]["text"].splitlines()[2] if not score_out["isError"] else ""))
    files_out = tools.generate_geo_files({
        "business_name": "Sample Shop", "industry": "restaurant",
        "address_line": "1 Sample-ro", "city": "Seoul", "country": "KR", "phone": "+82-2-000-0000",
        "opening_hours": [{"day": "mon", "open": "11:00", "close": "21:00"}],
        "menu": [{"name": "Signature set", "price": "38,000 KRW"}],
        "faq": [{"question": "Do you take bookings?", "answer": "Yes, by phone, one day ahead."}],
        "live_check": False,
    })
    checks.append(("generate_geo_files", not files_out["isError"],
                   "JSON-LD" if "application/ld+json" in files_out["content"][0]["text"] else ""))
    blind_out = tools.zerolabel_blind_rubric({
        "question": "Should a small restaurant publish a website?",
        "responses": [{"author": "model-a", "text": "Yes, one page is enough."},
                      {"author": "model-b", "text": "No, a map listing suffices."}],
        "seed": 7,
    })
    checks.append(("zerolabel_blind_rubric", not blind_out["isError"],
                   "answer key" if "Answer key" in blind_out["content"][0]["text"] else ""))

    ok = True
    for name, passed, note in checks:
        ok = ok and passed
        print("%-26s %s %s" % (name, "PASS" if passed else "FAIL", note))
    # A full JSON-RPC round trip, so a broken protocol shows up here too.
    handshake = protocol.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                 "params": {"protocolVersion": "2025-06-18",
                                            "capabilities": {}, "clientInfo": {"name": "check"}}})
    listing = protocol.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    protocol_ok = bool(handshake.get("result", {}).get("protocolVersion")
                       and len(listing.get("result", {}).get("tools", [])) == len(tools.TOOLS))
    ok = ok and protocol_ok
    print("%-26s %s %s" % ("jsonrpc initialize/list", "PASS" if protocol_ok else "FAIL",
                           handshake.get("result", {}).get("protocolVersion", "")))
    print("")
    print("server v%s · %s" % (catalog.VERSION, catalog.REPO_URL))
    return 0 if ok else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="zerolabel-geo-mcp",
        description="Free MCP server for AI-search (GEO) audits, Schema.org JSON-LD, llms.txt "
                    "and ZeroLabel blind model comparison.")
    parser.add_argument("--http", action="store_true", help="serve MCP over HTTP instead of stdio")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind address (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port (default 8765)")
    parser.add_argument("--check", action="store_true", help="run the built-in self-test and exit")
    parser.add_argument("--tools", action="store_true", help="print the tool schemas as JSON and exit")
    parser.add_argument("--version", action="version", version="zerolabel-geo-mcp " + catalog.VERSION)
    args = parser.parse_args(argv)

    if args.check:
        return run_check()
    if args.tools:
        print(json.dumps(protocol.list_tools(), ensure_ascii=False, indent=2))
        return 0
    if args.http:
        from zerolabel_geo_mcp import http_transport
        http_transport.serve(args.host, args.port)
        return 0
    return run_stdio()


if __name__ == "__main__":
    sys.exit(main())
