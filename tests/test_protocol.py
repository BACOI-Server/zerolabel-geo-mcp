"""Tests for the JSON-RPC / MCP layer."""

import json
import unittest

from zerolabel_geo_mcp import catalog, protocol, tools


def call(method, params=None, request_id=1):
    return protocol.handle({"jsonrpc": "2.0", "id": request_id, "method": method,
                            "params": params or {}})


def scoring_checks_unknown():
    from zerolabel_geo_mcp import scoring
    return scoring.normalise_checks({})


class InitializeTest(unittest.TestCase):
    def test_known_protocol_version_is_echoed(self):
        for version in protocol.SUPPORTED_PROTOCOL_VERSIONS:
            response = call("initialize", {"protocolVersion": version})
            self.assertEqual(response["result"]["protocolVersion"], version)

    def test_unknown_version_falls_back(self):
        response = call("initialize", {"protocolVersion": "1999-01-01"})
        self.assertEqual(response["result"]["protocolVersion"],
                         protocol.DEFAULT_PROTOCOL_VERSION)

    def test_capabilities_and_server_info(self):
        result = call("initialize", {"protocolVersion": "2024-11-05"})["result"]
        self.assertIn("tools", result["capabilities"])
        self.assertEqual(result["serverInfo"]["name"], catalog.SERVER_NAME)
        self.assertEqual(result["serverInfo"]["version"], catalog.VERSION)
        self.assertTrue(result["instructions"])


class ToolsListTest(unittest.TestCase):
    def test_three_tools_with_schemas(self):
        result = call("tools/list")["result"]
        names = [tool["name"] for tool in result["tools"]]
        self.assertEqual(names, ["geo_audit_score", "generate_geo_files", "zerolabel_blind_rubric"])
        for tool in result["tools"]:
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertTrue(tool["description"])
            self.assertNotIn("handler", tool)
            json.dumps(tool)  # serialisable for the wire

    def test_required_fields_are_declared(self):
        for tool in call("tools/list")["result"]["tools"]:
            self.assertIn("required", tool["inputSchema"])
            for field in tool["inputSchema"]["required"]:
                self.assertIn(field, tool["inputSchema"]["properties"])


class ToolsCallTest(unittest.TestCase):
    def test_geo_audit_score(self):
        response = call("tools/call", {"name": "geo_audit_score", "arguments": {
            "business_name": "Test Shop",
            "checks": {"faq": "yes", "reviews": "no"},
            "live_check": False}})
        result = response["result"]
        self.assertFalse(result["isError"])
        text = result["content"][0]["text"]
        self.assertIn("Test Shop", text)
        self.assertIn("provisional", text)

    def test_generate_geo_files(self):
        response = call("tools/call", {"name": "generate_geo_files", "arguments": {
            "business_name": "Test Shop", "industry": "cafe"}})
        text = response["result"]["content"][0]["text"]
        self.assertIn("application/ld+json", text)
        self.assertIn("CafeOrCoffeeShop", text)

    def test_blind_rubric(self):
        response = call("tools/call", {"name": "zerolabel_blind_rubric", "arguments": {
            "question": "Q", "responses": [{"author": "m1", "text": "one"},
                                           {"author": "m2", "text": "two"}], "seed": 1}})
        text = response["result"]["content"][0]["text"]
        self.assertIn("Answer key", text)
        self.assertNotIn("m1", text.split("Answer key")[0])

    def test_missing_required_argument_is_a_tool_error(self):
        response = call("tools/call", {"name": "geo_audit_score", "arguments": {}})
        self.assertTrue(response["result"]["isError"])
        self.assertIn("business_name", response["result"]["content"][0]["text"])

    def test_unknown_tool_is_a_protocol_error(self):
        response = call("tools/call", {"name": "nope", "arguments": {}})
        self.assertEqual(response["error"]["code"], protocol.INVALID_PARAMS)
        self.assertIn("available", response["error"]["data"])

    def test_bad_arguments_type(self):
        response = call("tools/call", {"name": "geo_audit_score", "arguments": "string"})
        self.assertEqual(response["error"]["code"], protocol.INVALID_PARAMS)

    def test_korean_output_can_be_requested(self):
        response = call("tools/call", {"name": "generate_geo_files", "arguments": {
            "business_name": "테스트", "language": "ko"}})
        self.assertIn("GEO 파일", response["result"]["content"][0]["text"])

    def test_asset_flags_fill_the_rubric(self):
        response = call("tools/call", {"name": "geo_audit_score", "arguments": {
            "business_name": "Flags", "live_check": False,
            "has_map_listing": False, "has_json_ld": True, "has_faq": True,
            "has_llms_txt": False}})
        text = response["result"]["content"][0]["text"]
        self.assertIn("Assets as reported", text)
        self.assertIn("Map / place listing: no", text)
        self.assertIn("llms.txt: no", text)
        # map_listing false must fail checks 1 and 2
        checks = tools._apply_asset_flags({"has_map_listing": False},
                                          scoring_checks_unknown())
        self.assertEqual(checks[1]["consistency"], "no")
        self.assertEqual(checks[1]["pin"], "no")

    def test_explicit_checks_win_over_flags(self):
        _, checks = tools._apply_asset_flags({"has_faq": False}, scoring_checks_unknown())
        self.assertEqual(checks["faq"], "no")
        _, checks = tools._apply_asset_flags({"has_faq": False}, {"faq": "yes"})
        self.assertEqual(checks["faq"], "yes")

    def test_string_booleans_are_accepted(self):
        _, checks = tools._apply_asset_flags({"has_faq": "yes"}, {})
        self.assertEqual(checks["faq"], "yes")


class ProtocolEdgeTest(unittest.TestCase):
    def test_notification_has_no_response(self):
        self.assertIsNone(protocol.handle({"jsonrpc": "2.0",
                                           "method": "notifications/initialized"}))

    def test_ping(self):
        self.assertEqual(call("ping")["result"], {})

    def test_unknown_method(self):
        self.assertEqual(call("x/y")["error"]["code"], protocol.METHOD_NOT_FOUND)

    def test_resources_are_refused_cleanly(self):
        response = call("resources/list")
        self.assertEqual(response["error"]["code"], protocol.METHOD_NOT_FOUND)

    def test_wrong_jsonrpc_version(self):
        response = protocol.handle({"jsonrpc": "1.0", "id": 1, "method": "ping"})
        self.assertEqual(response["error"]["code"], protocol.INVALID_REQUEST)

    def test_internal_error_does_not_crash(self):
        original = tools.TOOL_BY_NAME["geo_audit_score"]["handler"]

        def boom(_args):
            raise RuntimeError("boom")

        tools.TOOL_BY_NAME["geo_audit_score"]["handler"] = boom
        try:
            response = call("tools/call", {"name": "geo_audit_score",
                                           "arguments": {"business_name": "x"}})
            self.assertEqual(response["error"]["code"], protocol.INTERNAL_ERROR)
        finally:
            tools.TOOL_BY_NAME["geo_audit_score"]["handler"] = original


class LineTest(unittest.TestCase):
    def test_parse_error(self):
        out = json.loads(protocol.handle_line("{not json"))
        self.assertEqual(out["error"]["code"], protocol.PARSE_ERROR)

    def test_blank_line_is_ignored(self):
        self.assertIsNone(protocol.handle_line("   "))

    def test_batch_request(self):
        out = json.loads(protocol.handle_line(json.dumps([
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}])))
        self.assertEqual(len(out), 2)
        self.assertEqual(len(out[1]["result"]["tools"]), 3)

    def test_unicode_round_trip(self):
        line = protocol.handle_line(json.dumps(
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "arguments": {}, "params": {"name": "generate_geo_files",
                                         "arguments": {"business_name": "이오대게", "language": "ko"}}},
            ensure_ascii=False))
        self.assertIn("이오대게", line)


if __name__ == "__main__":
    unittest.main()
