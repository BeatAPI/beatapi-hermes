# BeatAPI Plugin for Hermes Agent

Official MIT-licensed [Hermes Agent](https://github.com/NousResearch/hermes-agent) repository for [BeatAPI](https://beatapi.io) — giving Hermes access to **135+ AI models (58 chat LLMs + 77 image/video/audio models)** with pay-as-you-go prepaid credits that never expire and no monthly subscription fee.

![BeatAPI for Hermes Agent](assets/catalog.png)

> **Affiliation disclosure:** This repository and both Hermes catalog entries (`beatapi` and `beatapi-provider`) are maintained by the BeatAPI team. BeatAPI is a paid third-party service and is not affiliated with Nous Research.

This repository follows a dual-plugin layout so you can install either half independently or both together:

| Plugin | Catalog Entry | Path in Repo | What It Adds |
| --- | --- | --- | --- |
| **BeatAPI Studio (Hosted MCP + Skill)** | `beatapi` | Repository root (`plugin.json` + `mcp.json` + `skills/beatapi/SKILL.md`) | Zero-Python Agent Plugins v1 package connecting to `https://studio.beatapi.io/mcp` via browser OAuth 2.1 for 69 visual models (35 image + 34 video), Creative Kits, and 21 studio workflows. |
| **BeatAPI Models (LLM Provider)** | `beatapi-provider` | [`beatapi-provider/`](beatapi-provider/README.md) | Pure-stdlib Python `ProviderProfile` adding **BeatAPI** (`https://api.beatapi.io/v1`) to `hermes model` and `--provider beatapi` for 58+ flagship chat LLMs. |

---

## 1. Install BeatAPI Studio (Hosted MCP + Skill)

Requires Hermes Agent `>=1.0.6`.

```bash
hermes plugins install beatapi --enable
hermes mcp login beatapi
hermes
```

Or install directly from GitHub:

```bash
hermes plugins install BeatAPI/beatapi-hermes --enable
hermes mcp login beatapi
```

### What happens on sign-in

1. `hermes mcp login beatapi` opens BeatAPI's OAuth 2.1 consent screen in your browser (PKCE S256).
2. Click **Approve** to connect your BeatAPI account — no API key needs to be copied.
3. Start a new chat (or run `/reload mcp`).

### Example prompts (explicit BeatAPI trigger)

The bundled `beatapi` skill **only activates when you explicitly name BeatAPI, pick a BeatAPI tool, or continue an existing BeatAPI workflow**. Generic media or chat requests continue using Hermes's built-in tools.

- `"Use BeatAPI to check the live price of an 8-second Muse Video 2 clip before generating anything."`
- `"With BeatAPI, plan a visual brief and generate a Muse Image 2 hero shot for a matte black coffee grinder."`
- `"Save a BeatAPI Creative Kit named 'roaster-brand' with my reference photo, then render a 6-second Seedance 2.6 product clip."`
- `"Check my BeatAPI account status and recent renders."`

### Hosted Studio MCP tools (`https://studio.beatapi.io/mcp`)

- `plan_visual_brief` — Plan a creative brief or pick from 21 studio workflows across 5 categories (read-only).
- `save_creative_kit` / `list_creative_kits` — Save and reuse character, product, or brand style kits with up to 4 public HTTPS reference images.
- `generate_image` — Generate or edit stills across 35 live image models (Muse Image 2, Nano Banana 3, GPT Image 2.6, Seedream 5.5, FLUX 3.1 Image, Midjourney V9, etc.).
- `generate_video` — Render videos across 34 live video models (Muse Video 2, Seedance 2.6, Seedance 2.6 Flash, Kling 4.5 Preview, Veo 3.1, HappyWan, MiniMax H3, PixVerse V7, etc.).
- `check_render_and_gallery` — Poll task status by `task_id` or browse recent image/video renders.
- `get_account_status` — Inspect connection status, credit balance, saved kit count, and recent visual tasks.

### Approvals and spending safety

- The `beatapi` MCP server is explicitly declared `trust: "untrusted"` with `timeout: 600` in `plugin.json`.
- Hermes asks for your approval (**Once**, **Session**, or **Always**) before every call to the server, and refuses unapproved calls during unattended CLI runs or scheduled cron jobs.
- Check live pricing anytime at `https://beatapi.io/pricing` or via the public JSON endpoint `https://api.beatapi.io/v1/pricing` (no authentication required).
- Prepaid credits never expire and carry no monthly subscription fee. Top up at `https://beatapi.io/dashboard/billing`. Failed per-render or per-second visual renders are refunded to your BeatAPI balance.

### Optional: Full BeatAPI capabilities gateway with an API key (audio, social/web data, headless jobs)

The default OAuth 2.1 endpoint (`https://studio.beatapi.io/mcp`) focuses on the 69 visual models (35 image + 34 video) and Creative Kits. If you also want audio models (Suno v6, Lyria 4, Seed TTS 3.0, Seed Audio 1.5), social/web data tools, or headless API-key authentication through BeatAPI's capabilities MCP (`https://beatapi.io/mcp`), configure it manually with `BEATAPI_API_KEY`:

```bash
hermes config set mcp_servers.beatapi-capabilities.url https://beatapi.io/mcp
hermes config set mcp_servers.beatapi-capabilities.headers.Authorization 'Bearer ${BEATAPI_API_KEY}'
hermes config set mcp_servers.beatapi-capabilities.trust untrusted
```

Create or revoke API keys at `https://beatapi.io/dashboard/apikeys`.

---

## 2. Install BeatAPI Models (58+ Chat LLMs)

Requires Hermes Agent `>=0.22.0`.

```bash
hermes plugins install beatapi-provider --enable
hermes model
```

Select **BeatAPI**, enter an API key from `https://beatapi.io/dashboard/apikeys`, and pick from 58+ flagship chat LLMs (Claude, GPT, Gemini, DeepSeek, Kimi, GLM, Qwen, Grok). See [`beatapi-provider/README.md`](beatapi-provider/README.md) for full provider details.

---

## Update and remove

```bash
hermes plugins update beatapi
hermes plugins remove beatapi
hermes mcp logout beatapi
```

---

## Disclosure, privacy, and support

- **Affiliation:** Maintained by the BeatAPI team (paid third-party service; not affiliated with Nous Research).
- **Root plugin (`beatapi`):** Configuration-only Agent Plugins v1 package (`plugin.json`, `mcp.json`, `skills/beatapi/SKILL.md`). Zero Python code, no hooks, no middleware, no shell commands, no local file access, no telemetry, and no self-updater.
- **Network calls (`beatapi`):** Connects only to `https://studio.beatapi.io/mcp` (and BeatAPI OAuth endpoints during `hermes mcp login beatapi`). Prompts, creative kit metadata, and submitted reference URLs go to BeatAPI and upstream model providers. Saved Creative Kit reference images are hosted on Beat Studio's R2 bucket as permanent link-accessible objects. Remote MCP tools can evolve on the server independently of the catalog SHA pin.
- **Credentials:** Managed exclusively by Hermes's built-in MCP OAuth store (for `beatapi`) and Hermes's provider credential flow (for `beatapi-provider`). Neither plugin reads local credential files or third-party auth stores.
- **Documentation:** https://docs.beatapi.io
- **Pricing & Models:** https://beatapi.io/pricing · https://beatapi.io/model
- **Privacy Policy:** https://beatapi.io/privacy-policy
- **Terms of Service:** https://beatapi.io/terms-of-service
- **Support:** support@beatapi.io

MIT License — see [LICENSE](LICENSE).
