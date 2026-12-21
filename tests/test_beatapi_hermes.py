"""Unit and compliance tests for BeatAPI/beatapi-hermes.

Uses Python standard library only so tests run cleanly without Hermes or
third-party packages installed.
"""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import re
import struct
import sys
import types
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
PROVIDER_DIR = REPO_ROOT / "beatapi-provider"

PLUGIN_SCHEMA_V1 = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
MCP_SCHEMA_V1 = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
PLUGIN_FIELDS = {
    "$schema",
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}
REMOTE_MCP_FIELDS = {"type", "url", "headers"}
PLUGIN_NAME_RE = re.compile(r"^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
SKILL_NAME_RE = re.compile(r"^(?!.*--)[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_HERMES_IMPORTS = {
    "providers",
    "providers.base",
    "hermes_cli.urllib_security",
}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "open", "__import__"}
EXECUTABLE_MAGICS = (
    b"\x7fELF",      # ELF
    b"MZ",           # PE
    b"\x00asm",      # WebAssembly
    b"\xfe\xed\xfa\xce",
    b"\xce\xfa\xed\xfe",
    b"\xfe\xed\xfa\xcf",
    b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe",
)


def _parse_simple_yaml_frontmatter(text: str) -> dict[str, str]:
    """Minimal stdlib YAML parser for flat key: value frontmatter."""
    if not text.startswith("---\n"):
        raise AssertionError("SKILL.md missing opening YAML frontmatter delimiter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise AssertionError("SKILL.md missing closing YAML frontmatter delimiter")
    result: dict[str, str] = {}
    for line in text[4:end].splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, sep, value = stripped.partition(":")
        if not sep:
            raise AssertionError(f"Malformed frontmatter line: {line!r}")
        val = value.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        result[key.strip()] = val
    return result


def _load_provider_module():
    """Import beatapi-provider/__init__.py with lightweight Hermes stubs."""
    registered: list[object] = []

    @dataclass
    class StubProviderProfile:
        name: str
        api_mode: str = "chat_completions"
        aliases: tuple = ()
        display_name: str = ""
        description: str = ""
        signup_url: str = ""
        env_vars: tuple = ()
        base_url: str = ""
        models_url: str = ""
        auth_type: str = "api_key"
        supports_vision: bool = False
        default_aux_model: str = ""
        fallback_models: tuple = ()
        model_capabilities: dict = field(default_factory=dict)

    providers_mod = types.ModuleType("providers")
    providers_mod.register_provider = registered.append  # type: ignore[attr-defined]
    providers_base_mod = types.ModuleType("providers.base")
    providers_base_mod.ProviderProfile = StubProviderProfile  # type: ignore[attr-defined]

    spec = importlib.util.spec_from_file_location(
        "beatapi_provider_under_test", PROVIDER_DIR / "__init__.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)

    with mock.patch.dict(
        sys.modules,
        {"providers": providers_mod, "providers.base": providers_base_mod},
    ):
        spec.loader.exec_module(module)
    return module, registered


class FakeHTTPResponse(io.BytesIO):
    def __init__(self, payload: object):
        raw = json.dumps(payload).encode("utf-8") if not isinstance(payload, bytes) else payload
        super().__init__(raw)
        self.status = 200

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


class TestPortablePluginManifest(unittest.TestCase):
    def test_plugin_json_schema_and_hermes_extension(self) -> None:
        plugin_path = REPO_ROOT / "plugin.json"
        self.assertTrue(plugin_path.is_file())
        data = json.loads(plugin_path.read_text(encoding="utf-8"))

        self.assertEqual(data["$schema"], PLUGIN_SCHEMA_V1)
        self.assertTrue(set(data).issubset(PLUGIN_FIELDS))
        self.assertEqual(data["name"], "beatapi")
        self.assertRegex(data["name"], PLUGIN_NAME_RE)
        self.assertEqual(data["license"], "MIT")
        self.assertTrue(data["homepage"].startswith("https://"))
        self.assertEqual(data["repository"], "https://github.com/BeatAPI/beatapi-hermes")

        desc = data["description"]
        self.assertIn("135+ AI models", desc)
        self.assertIn("58 chat LLMs", desc)
        self.assertIn("77 image/video/audio models", desc)
        self.assertNotIn("70+", desc)

        hermes_ext = data["extensions"]["com.nousresearch.hermes"]
        beatapi_server = hermes_ext["servers"]["beatapi"]
        self.assertEqual(beatapi_server["trust"], "untrusted")
        self.assertEqual(beatapi_server["timeout"], 600)

    def test_mcp_json_matches_plugin_json_servers(self) -> None:
        mcp_path = REPO_ROOT / "mcp.json"
        self.assertTrue(mcp_path.is_file())
        mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
        plugin = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))

        self.assertEqual(set(mcp), {"$schema", "mcpServers"})
        self.assertEqual(mcp["$schema"], MCP_SCHEMA_V1)
        servers = mcp["mcpServers"]
        self.assertIn("beatapi", servers)

        for name, cfg in servers.items():
            self.assertTrue(set(cfg).issubset(REMOTE_MCP_FIELDS), f"Unexpected keys on {name}")
            self.assertEqual(cfg["type"], "streamable-http")
            self.assertTrue(cfg["url"].startswith("https://"))

        self.assertEqual(servers["beatapi"]["url"], "https://studio.beatapi.io/mcp")

        declared = set(plugin["extensions"]["com.nousresearch.hermes"]["servers"])
        self.assertTrue(declared.issubset(set(servers)))

    def test_skill_frontmatter_and_trigger_boundaries(self) -> None:
        skill_path = REPO_ROOT / "skills" / "beatapi" / "SKILL.md"
        self.assertTrue(skill_path.is_file())
        text = skill_path.read_text(encoding="utf-8")
        fm = _parse_simple_yaml_frontmatter(text)

        self.assertEqual(fm["name"], "beatapi")
        self.assertRegex(fm["name"], SKILL_NAME_RE)
        self.assertEqual(fm["license"], "MIT")
        self.assertGreater(len(fm["description"]), 20)
        self.assertLessEqual(len(fm["description"]), 1024)

        # @teknium1 admission rule: explicit trigger scope + affiliation disclosure
        self.assertIn("Only use when the user explicitly names BeatAPI", fm["description"])
        self.assertIn("Do not trigger on generic image, video, or LLM requests", fm["description"])
        self.assertIn("not affiliated with Nous Research", fm["description"])
        self.assertIn("Maintained by the BeatAPI team", text)

        # Model accuracy & live pricing flow
        self.assertNotIn("70+", text)
        for expected in (
            "135+ AI models",
            "58 chat LLMs",
            "77 image/video/audio models",
            "Muse Video 2",
            "Seedance 2.6",
            "Kling 4.5",
            "Muse Image 2",
            "Nano Banana 3",
            "Claude",
            "GPT",
            "Gemini",
            "DeepSeek",
            "https://api.beatapi.io/v1/pricing",
            "hermes mcp login beatapi",
        ):
            self.assertIn(expected, text)

    def test_catalog_banner_png_dimensions_and_size(self) -> None:
        banner = REPO_ROOT / "assets" / "catalog.png"
        self.assertTrue(banner.is_file())
        raw = banner.read_bytes()
        self.assertLess(len(raw), 1024 * 1024)
        self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", raw[16:24])
        self.assertEqual((width, height), (1200, 600))
        self.assertEqual(width, height * 2)


class TestBeatAPIProvider(unittest.TestCase):
    def test_provider_plugin_yaml_fields(self) -> None:
        manifest_path = PROVIDER_DIR / "plugin.yaml"
        self.assertTrue(manifest_path.is_file())
        text = manifest_path.read_text(encoding="utf-8")
        for expected in (
            "name: beatapi-provider",
            "kind: model-provider",
            "version: 1.0.0",
            "author: BeatAPI",
            "license: MIT",
            'requires_hermes: ">=0.22.0"',
            "- BEATAPI_API_KEY",
        ):
            self.assertIn(expected, text)

    def test_provider_uses_stdlib_and_public_hermes_api_only(self) -> None:
        source = (PROVIDER_DIR / "__init__.py").read_text(encoding="utf-8")
        tree = ast.parse(source)

        stdlib = set(
            getattr(
                sys,
                "stdlib_module_names",
                {"__future__", "json", "logging", "typing", "urllib"},
            )
        )
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    self.assertIn(top, stdlib, f"Non-stdlib import: {alias.name}")
                    self.assertNotIn(top, {"os", "subprocess", "shutil", "pathlib"})
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                allowed = top in stdlib or node.module in ALLOWED_HERMES_IMPORTS
                self.assertTrue(allowed, f"Disallowed import: {node.module}")
                self.assertNotIn(top, {"os", "subprocess", "shutil", "pathlib"})
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(
                    node.func.id,
                    FORBIDDEN_CALLS,
                    f"Forbidden builtin call: {node.func.id}",
                )

    def test_provider_registration_and_metadata(self) -> None:
        mod, registered = _load_provider_module()
        self.assertEqual(len(registered), 1)
        profile = registered[0]
        self.assertIs(profile, mod.beatapi_provider)
        self.assertEqual(profile.name, "beatapi")
        self.assertEqual(profile.base_url, "https://api.beatapi.io/v1")
        self.assertEqual(profile.models_url, "https://api.beatapi.io/v1/text/models")
        self.assertEqual(profile.env_vars, ("BEATAPI_API_KEY", "BEATAPI_BASE_URL"))
        self.assertEqual(profile.auth_type, "api_key")
        self.assertIn(profile.default_aux_model, profile.fallback_models)
        hint = profile.missing_credentials_hint()
        self.assertIn("BEATAPI_API_KEY", hint)
        self.assertIn("https://beatapi.io/dashboard/apikeys", hint)

    def test_pickable_model_ids_shapes_and_filters(self) -> None:
        mod, _ = _load_provider_module()

        # BeatAPI /v1/text/models nested payload
        nested = {
            "data": {
                "object": "list",
                "data": [
                    {"id": "claude-sonnet-5-5", "endpoints": ["anthropic", "openai"]},
                    {"id": "gpt-6.3-astra", "endpoints": ["openai", "openai-response"]},
                    {"id": "claude-sonnet-5-5", "endpoints": ["openai"]},  # duplicate
                    {"id": "disabled-model", "available": False, "endpoints": ["openai"]},
                    {"id": "non-openai-only", "endpoints": ["anthropic"]},
                    {"id": "muse-video-2", "type": "video"},
                ],
            }
        }
        self.assertEqual(
            mod.pickable_model_ids(nested),
            ["claude-sonnet-5-5", "gpt-6.3-astra"],
        )

        # Standard OpenAI /v1/models payload
        standard = {
            "object": "list",
            "data": [
                {"id": "deepseek-v4.1-flash"},
                {"id": "gemini-4-neon"},
                {"id": "text-embedding-x", "category": "embedding"},
            ],
        }
        self.assertEqual(
            mod.pickable_model_ids(standard),
            ["deepseek-v4.1-flash", "gemini-4-neon"],
        )

        # Bare list payload
        self.assertEqual(
            mod.pickable_model_ids([{"id": "kimi-k3.1-pro"}, {"id": ""}, "bad"]),
            ["kimi-k3.1-pro"],
        )

    def test_fetch_models_public_default_without_sending_key(self) -> None:
        mod, _ = _load_provider_module()
        seen: list[tuple[str, str | None]] = []

        def fake_open(req, *, timeout):
            seen.append((req.full_url, req.get_header("Authorization")))
            return FakeHTTPResponse(
                {
                    "data": {
                        "object": "list",
                        "data": [{"id": "claude-opus-5-5", "endpoints": ["openai"]}],
                    }
                }
            )

        with mock.patch.object(mod, "_open_url", side_effect=fake_open):
            ids = mod.beatapi_provider.fetch_models(api_key="demo-bearer-value")

        self.assertEqual(ids, ["claude-opus-5-5"])
        self.assertEqual(seen, [("https://api.beatapi.io/v1/text/models", None)])

    def test_fetch_models_falls_back_to_v1_models_with_key(self) -> None:
        mod, _ = _load_provider_module()
        seen: list[tuple[str, str | None]] = []

        def fake_open(req, *, timeout):
            seen.append((req.full_url, req.get_header("Authorization")))
            if req.full_url.endswith("/text/models"):
                raise OSError("temporary network glitch")
            return FakeHTTPResponse({"data": [{"id": "deepseek-v4.1-flash"}]})

        with mock.patch.object(mod, "_open_url", side_effect=fake_open):
            ids = mod.beatapi_provider.fetch_models(api_key="demo-bearer-value")

        self.assertEqual(ids, ["deepseek-v4.1-flash"])
        self.assertEqual(
            seen,
            [
                ("https://api.beatapi.io/v1/text/models", None),
                ("https://api.beatapi.io/v1/models", "Bearer demo-bearer-value"),
            ],
        )

    def test_fetch_models_custom_base_url_isolated(self) -> None:
        mod, _ = _load_provider_module()
        seen: list[tuple[str, str | None]] = []

        def fake_open(req, *, timeout):
            seen.append((req.full_url, req.get_header("Authorization")))
            return FakeHTTPResponse({"data": [{"id": "proxy-claude"}]})

        with mock.patch.object(mod, "_open_url", side_effect=fake_open):
            ids = mod.beatapi_provider.fetch_models(
                api_key="demo-bearer-value",
                base_url="https://proxy.example.com/v1/",
            )

        self.assertEqual(ids, ["proxy-claude"])
        self.assertEqual(
            seen,
            [("https://proxy.example.com/v1/models", "Bearer demo-bearer-value")],
        )

    def test_fetch_models_returns_none_on_error(self) -> None:
        mod, _ = _load_provider_module()
        with mock.patch.object(mod, "_open_url", side_effect=OSError("offline")):
            self.assertIsNone(mod.beatapi_provider.fetch_models())
            self.assertIsNone(mod.beatapi_provider.fetch_models(api_key="demo-bearer-value"))


class TestSecurityAndHygiene(unittest.TestCase):
    def test_no_bytecode_or_executable_binaries(self) -> None:
        for path in REPO_ROOT.rglob("*"):
            if ".git" in path.parts or not path.is_file():
                continue
            self.assertNotIn(
                path.suffix.lower(),
                {".pyc", ".pyo", ".so", ".dylib", ".dll", ".exe", ".wasm"},
                f"Disallowed binary/bytecode file: {path}",
            )
            header = path.read_bytes()[:8]
            for magic in EXECUTABLE_MAGICS:
                self.assertFalse(
                    header.startswith(magic),
                    f"Executable header found in {path}",
                )

    def test_no_hardcoded_secrets_or_stale_70_plus_claims(self) -> None:
        secret_patterns = [
            re.compile(r"sk-[A-Za-z0-9]{20,}"),
            re.compile(r"ghp_[A-Za-z0-9]{20,}"),
            re.compile(r"AKIA[0-9A-Z]{16}"),
            re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        ]
        for path in REPO_ROOT.rglob("*"):
            if ".git" in path.parts or not path.is_file() or path.suffix.lower() == ".png":
                continue
            content = path.read_text(encoding="utf-8")
            for pat in secret_patterns:
                self.assertIsNone(pat.search(content), f"Secret-like literal in {path}")
            if path.name != Path(__file__).name:
                self.assertNotIn("70+", content, f"Stale '70+' model count in {path}")


if __name__ == "__main__":
    unittest.main()
