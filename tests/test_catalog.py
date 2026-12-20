"""Catalog tools: every Scavio endpoint. HTTP is stubbed: no key or network."""

import json

import pytest
from autogen_core import CancellationToken
from scavio import ScavioClient

from autogen_scavio import get_scavio_agent_tools, get_scavio_platform_tools


def by_name(tools):
    return {t.name: t for t in tools}


async def run(tool, args):
    return await tool.run_json(args, CancellationToken())


async def test_agent_tools_reach_every_endpoint():
    tools = by_name(get_scavio_agent_tools(client=ScavioClient(api_key="sk_test")))
    assert sorted(tools) == ["call_tool", "get_tool_details", "search_tools"]
    found = await run(tools["search_tools"], {"query": "etsy ceramic mug"})
    assert found["tools"][0]["name"] == "etsy_search"
    details = await run(tools["get_tool_details"], {"name": "etsy_search"})
    assert details["path"] == "/api/v1/etsy/search"
    refused = await run(tools["call_tool"], {"name": "etsy_search"})
    assert "needs query" in json.dumps(refused)
    assert tools["call_tool"].schema["parameters"]["required"] == ["name"]


async def test_platform_tools_one_per_endpoint(monkeypatch):
    c = ScavioClient(api_key="sk_test")
    seen = []
    monkeypatch.setattr(
        c.tools,
        "call",
        lambda name, args=None: seen.append((name, args)) or {"data": {}},
    )
    tools = by_name(get_scavio_platform_tools(["costco", "Home Depot"], client=c))
    assert "scavio_costco_gas" in tools and "scavio_homedepot_clearance" in tools
    clearance = tools["scavio_homedepot_clearance"]
    assert "credit" in clearance.description
    assert "store_id" in clearance.schema["parameters"]["required"]
    await run(clearance, {"store_id": "1103"})
    assert seen == [("homedepot_clearance", {"store_id": "1103"})]


async def test_errors_come_back_as_data(monkeypatch):
    c = ScavioClient(api_key="sk_test")

    def boom(name, args=None):
        raise RuntimeError("upstream down")

    monkeypatch.setattr(c.tools, "call", boom)
    tools = by_name(get_scavio_platform_tools("homedepot", client=c))
    out = await run(tools["scavio_homedepot_clearance"], {"store_id": "1"})
    assert out == {"error": "upstream down"}


def test_unknown_platform_fails_loudly():
    with pytest.raises(Exception, match="Unknown platform"):
        get_scavio_platform_tools("not-a-site", client=ScavioClient(api_key="sk_test"))


def test_missing_key(monkeypatch):
    monkeypatch.delenv("SCAVIO_API_KEY", raising=False)
    with pytest.raises(ValueError):
        get_scavio_agent_tools()
