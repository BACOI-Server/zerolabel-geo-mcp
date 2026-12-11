"""Interoperability test against the official MCP Python SDK client.

Skipped when `mcp` is not installed:

    python3 -m pip install mcp
    python3 -m unittest tests.test_official_sdk -v
"""

import asyncio
import os
import sys
import unittest

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    HAVE_MCP = True
except Exception:  # pragma: no cover - optional dependency
    HAVE_MCP = False

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(HERE, "server.py")


@unittest.skipUnless(HAVE_MCP, "official mcp SDK not installed")
class OfficialSdkTest(unittest.TestCase):
    def test_handshake_list_and_calls(self):
        async def run():
            params = StdioServerParameters(command=sys.executable, args=[SERVER], env=dict(os.environ))
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    self.assertTrue(getattr(init, 'server_info', None).name)
                    listed = await session.list_tools()
                    names = [tool.name for tool in listed.tools]
                    self.assertEqual(names, ["geo_audit_score", "generate_geo_files",
                                             "zerolabel_blind_rubric"])
                    audit = await session.call_tool("geo_audit_score", {
                        "business_name": "SDK Test", "live_check": False,
                        "checks": {"faq": "yes"}})
                    self.assertFalse(getattr(audit, 'isError', getattr(audit, 'is_error', False)))
                    self.assertIn("SDK Test", audit.content[0].text)
                    files = await session.call_tool("generate_geo_files", {
                        "business_name": "SDK Test", "industry": "cafe"})
                    self.assertIn("CafeOrCoffeeShop", files.content[0].text)
                    blind = await session.call_tool("zerolabel_blind_rubric", {
                        "question": "Q",
                        "responses": [{"author": "a", "text": "one"},
                                      {"author": "b", "text": "two"}], "seed": 1})
                    self.assertIn("Answer key", blind.content[0].text)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
