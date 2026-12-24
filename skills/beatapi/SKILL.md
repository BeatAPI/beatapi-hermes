---
name: beatapi
description: Official skill for BeatAPI's hosted Studio MCP server (maintained by the BeatAPI team, a paid third-party service; not affiliated with Nous Research). Only use when the user explicitly names BeatAPI, selects BeatAPI tools, or continues an existing BeatAPI workflow. Do not trigger on generic image, video, or LLM requests.
license: MIT
---

# BeatAPI in Hermes

BeatAPI is a unified AI agent gateway providing access to 135+ AI models (58 chat LLMs + 77 image/video/audio models) with pay-as-you-go prepaid credits that never expire and no monthly subscription fee.

**Disclosure:** Maintained by the BeatAPI team; not affiliated with Nous Research. BeatAPI is a paid third-party service, and requests sent to `studio.beatapi.io` and `api.beatapi.io` are fulfilled by upstream model providers.

## When to use this skill

Only use when the user explicitly names BeatAPI, selects BeatAPI tools, or continues an existing BeatAPI workflow. Do not trigger on generic image, video, or LLM requests.

- If a request for an image, video, audio clip, or chat model does not name BeatAPI and is not continuing an active BeatAPI job in the same conversation, leave it to Hermes's built-in tools or whichever provider the user configured. Do not suggest BeatAPI or look up BeatAPI pricing unprompted.
- Looking up a BeatAPI price or browsing models is not authorization to spend credits. After sharing a live price, submit a generation only when the user asks to generate it on BeatAPI.

## Sign-in and approvals

This plugin connects to BeatAPI Studio's hosted MCP server (`https://studio.beatapi.io/mcp`) using Hermes's native browser OAuth 2.1 flow. No API key needs to be copied or pasted.

- If the `beatapi` tools are unavailable or report that authorization is required, tell the user to run:

  ```text
  hermes mcp login beatapi
  ```

  They sign in to BeatAPI in the browser, approve access, and start a new chat (or run `/reload mcp`). Stop there and wait for the user; do not attempt to inspect Hermes configuration, token caches, or local files.
- The `beatapi` server is marked `trust: untrusted`, so Hermes prompts the user before every tool call and automatically blocks unapproved calls during unattended or scheduled runs.
- If the user declines an approval prompt or runs in an unattended context without prior allowlisting, report that BeatAPI generation requires explicit approval in an interactive chat and stop. Never work around Hermes's approval gate.

## Available tools on `beatapi` (`https://studio.beatapi.io/mcp`)

| Tool | Purpose |
| --- | --- |
| `plan_visual_brief` | Plan a structured visual brief or list the 21 Studio creative workflow skills across 5 categories. Read-only; does not generate media or charge balance. |
| `save_creative_kit` | Save a reusable character, product, or brand style prompt with up to 4 public HTTPS reference images (max 10 MB each). Overwrites an existing kit of the same name. |
| `list_creative_kits` | List saved Creative Kits and their reference links. |
| `generate_image` | Generate or edit an image across 35 live Studio image models (default: `muse-image-2`). Spends prepaid BeatAPI balance. |
| `generate_video` | Render a video across 34 live Studio video models (default: `muse-video-2`). Spends prepaid BeatAPI balance. |
| `check_render_and_gallery` | Poll an image or video task by `task_id`, or omit `task_id` to inspect recent renders (default 12, max 60). |
| `get_account_status` | View BeatAPI connection status, prepaid credit balance, saved kit count, and recent image/video tasks. |

The Studio server also exposes 21 creative workflow prompts via MCP `prompts/list` and `prompts/get` (also accessible through `plan_visual_brief`).

## Model catalog and live pricing

BeatAPI covers 135+ AI models (58 chat LLMs + 77 image/video/audio models):

- **Video (34 models in Studio):** Muse Video 2 (`muse-video-2`), Seedance 2.6 (`seedance-2.6`), Seedance 2.6 Flash (`seedance-2.6-flash`), Kling 4.5 Preview (`kling-v4.5-preview`), Veo 3.1, HappyWan, MiniMax H3, PixVerse V7, and more.
- **Image (35 models in Studio):** Muse Image 2 (`muse-image-2`), Nano Banana 3 (`nano-banana-3`), GPT Image 2.6, Seedream 5.5, FLUX 3.1 Image, Midjourney V9, and more.
- **Audio (8 models via BeatAPI REST API or optional API-key MCP):** Suno v6, Lyria 4, Seed TTS 3.0, Seed Audio 1.5, and more.
- **Chat LLMs (58 models via the optional `beatapi-provider` plugin):** Claude, GPT, Gemini, DeepSeek, Kimi, GLM, Qwen, Grok, and more.

### Checking live prices before spending

Never quote prices from memory. Before starting a paid render (or whenever the user asks what a model costs on BeatAPI):

1. Check live USD rates from BeatAPI's public, no-auth pricing catalog at `https://api.beatapi.io/v1/pricing` or direct the user to `https://beatapi.io/pricing` (and `https://beatapi.io/model` for the full model directory).
2. State the model name, key parameters (resolution, duration, aspect ratio, audio toggle), and current USD rate clearly in plain language before calling `generate_image` or `generate_video`.
3. Wait for explicit confirmation before running expensive or multi-render batches.

For audio generation or non-visual capabilities not hosted on BeatAPI Studio, explain that `studio.beatapi.io/mcp` focuses on the 69 visual models (35 image + 34 video) and point the user to the optional API-key setup in the plugin README or `https://beatapi.io/docs`.

## Recommended workflow for BeatAPI media tasks

1. **Plan (optional, free):** For multi-shot ads, product photography, character sheets, or short films, call `plan_visual_brief` first to structure shots and choose suitable models.
2. **Keep consistency (optional):** If the user wants the same character, product, or visual identity across multiple shots, check `list_creative_kits` or save references with `save_creative_kit`, then pass `kit_name` or `kit_names` (up to two kits) into renders.
3. **Verify live pricing:** Confirm the selected model and current USD rate from BeatAPI's live pricing catalog.
4. **Render:** Call `generate_image` or `generate_video` with the confirmed prompt, model ID, aspect ratio, resolution, duration, and any reference URLs (`first_frame_url` / `reference_image_urls`).
   - For an exact opening frame without extra multimodal references, prefer `seedance-2.6`.
   - For `muse-video-2` (default 720p with native audio, 4–30s), `first_frame_url` acts as opening-frame guidance.
5. **Poll and deliver:** Save the returned `task_id` immediately and check completion via `check_render_and_gallery`. Do not resubmit the same paid job just because a video render is still processing. Share the final asset URLs once `status` is `succeeded`.

## Handling common errors

- **Insufficient balance:** Direct the user to top up at `https://beatapi.io/dashboard/billing` (pay-as-you-go prepaid credits never expire; failed per-render or per-second visual jobs are refunded to balance), or offer a lower-cost model.
- **Authorization expired or missing:** Tell the user to run `hermes mcp login beatapi` and start a new session.
- **Invalid inputs or unsupported options:** Adjust parameters (aspect ratio, duration, audio option, or public HTTPS reference URLs) rather than retrying identical invalid inputs.

## Do not

- Do not trigger on generic image, video, audio, or LLM requests that do not explicitly select BeatAPI.
- Do not switch Hermes's own chat model or LLM provider unless the user explicitly asks to configure `beatapi-provider`.
- Do not ask for, print, store, or search for BeatAPI API keys or local credential files.
- Do not bypass Hermes's `untrusted` approval flow by calling BeatAPI directly with ad-hoc scripts or raw HTTP commands.
- Do not invent model IDs, capabilities, or prices.

Docs: https://beatapi.io/docs · Pricing: https://beatapi.io/pricing · Models: https://beatapi.io/model
