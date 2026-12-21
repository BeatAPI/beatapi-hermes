# BeatAPI Model Provider for Hermes Agent

Run [Hermes Agent](https://github.com/NousResearch/hermes-agent) on **58+ flagship chat LLMs** (Claude, GPT, Gemini, DeepSeek, Kimi, GLM, Qwen, Grok) with one API key and pay-as-you-go prepaid credits that never expire, through BeatAPI's OpenAI-compatible API (`https://api.beatapi.io/v1`).

> **Affiliation disclosure:** Maintained by the BeatAPI team. BeatAPI is a paid third-party service and is not affiliated with Nous Research.

## Install

Requires Hermes Agent `>=0.22.0` (`hermes --version`).

```bash
hermes plugins install beatapi-provider --enable
hermes model
```

Or install directly from GitHub:

```bash
hermes plugins install BeatAPI/beatapi-hermes/beatapi-provider --enable
hermes model
```

Pick **BeatAPI**, enter an API key from `https://beatapi.io/dashboard/apikeys`, and select a model. For a single run:

```bash
hermes chat --provider beatapi -m claude-sonnet-5-5
```

## What it adds

- Registers **BeatAPI** (`beatapi`, aliases `beat-api` / `beatapi.io`) in `hermes model`, `hermes setup`, `hermes doctor`, and `--provider beatapi`.
- Live model discovery reads BeatAPI's public chat catalog (`GET https://api.beatapi.io/v1/text/models`, no key required) and falls back to `GET https://api.beatapi.io/v1/models` when an API key is provided, or to curated flagship defaults if offline.
- Sets `deepseek-v4.1-flash` as `default_aux_model` for low-cost Hermes background tasks (titles, summaries, compression).
- Respects `BEATAPI_BASE_URL` if you route requests through a custom proxy or gateway.
- Zero third-party Python dependencies (Python standard library + Hermes's public provider APIs only).

## Disclosure, costs, and privacy

- **Service & billing:** BeatAPI is a prepaid, pay-as-you-go service with no monthly fee and credits that never expire. Live rates are published at `https://beatapi.io/pricing`.
- **Network calls:** Prompts, tool schemas, and `BEATAPI_API_KEY` are sent to `https://api.beatapi.io/v1` (or `BEATAPI_BASE_URL` when set) through Hermes's own client, and served by upstream model providers. The model picker reads `GET https://api.beatapi.io/v1/text/models` (or `GET <base_url>/models` for custom base URLs / authenticated fallback).
- **Credentials:** `BEATAPI_API_KEY` is read and stored exclusively by Hermes. This plugin reads and writes no files and never inspects environment files or other tools' credentials.
- **No extras:** No tools, hooks, middleware, shell commands, background processes, telemetry, or self-updating code.
- **Privacy Policy:** https://beatapi.io/privacy-policy
- **Terms of Service:** https://beatapi.io/terms-of-service
- **Docs & Support:** https://docs.beatapi.io · support@beatapi.io

Looking for BeatAPI's multimodal image & video Studio MCP server and creative skill? See the [root README](../README.md).
