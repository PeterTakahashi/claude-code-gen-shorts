---
name: stock-video-shorts
description: Produce 9:16 vertical YouTube Shorts by COMBINING STOCK-SERVICE VIDEO CLIPS (Pexels / Pixabay / Envato) with Remotion — NOT Gemini image generation. This is the DEFAULT/recommended way to make shorts in this repo. Use when the user asks to "make a short", "○○のショートを作って", "ストック動画で作って", or wants explainer / trivia / TOP5 content. Two sub-formats: `concept-explainer` (single-topic explainer with darkened stock-video background + Iconify icons + KaTeX formulas + active karaoke captions + BGM/SFX) and `remotion-toplist` (TOP5 ranking with one stock clip per entry). Cost is flat (free Pexels/Pixabay API or Envato monthly subscription) instead of per-image Gemini billing, and these videos average higher views than the static-image style. Default to this skill unless the user explicitly wants anime/illustration (then use /youtube-shorts).
---

# stock-video-shorts — combine stock footage + Remotion (the DEFAULT method)

Use this skill when making shorts in **claude-code-gen-shorts**. Instead of generating still images with Gemini and stitching them (the older `/youtube-shorts` static-image method), you **download real stock video clips and compose them in Remotion** with icons, formulas, captions, BGM and SFX.

**Why this is the default**
- **Cost is flat, not per-unit.** Pexels & Pixabay have free HTTP APIs; Envato is a flat monthly subscription. Making more videos does NOT increase cost the way per-image Gemini billing does. (Static-image method ≈ $0.20/short and scales with volume.)
- **It performs better.** On this channel's real data, stock-video shorts average **1,563 views (median 1,508)** vs the static-image method's **1,084 (median 1,087)** — and they're younger.
- Pick the static-image method (`/youtube-shorts`) only when the user explicitly wants an anime / illustration look.

## Two sub-formats

### A. `concept-explainer` — single-topic explainer (money, science, IT concepts, health)
Fully code-generated. Scenes of kinds `title | diagram | formula | points`, each with a darkened stock-video background, Iconify icons, optional KaTeX formula, and **active (karaoke) captions** synced to the narration.

- Orchestrator: `python -m src.concept_explainer_gen <project> <short_id>` (`--force-audio` to re-synth narration).
- Per scene it: fetches darkened stock bg (Pexels/Pixabay via `tools/stock_video_fetch.py`), synthesizes Irodori narration (scene 0 = energetic hook), writes `remotion/public/data/<id>.json`, renders the `ConceptExplainer` Remotion composition.
- Composition: `remotion/src/ConceptExplainer.tsx` (registered in `Root.tsx`).

**Short yaml** (`projects/<proj>/shorts/<id>.yaml`):
```yaml
id: money-compound-interest
composition: concept-explainer
voice_speed: 1.35
accent: '#ffd54a'                 # per-short accent colour (vary it between shorts)
background: financial charts dark  # global fallback bg query (English)
scenes:
  - kind: title
    title: 複利の力
    subtitle: お金がお金を生む理由
    lottie: lottie/concept.json    # plays one full loop, then gone
    icons: [lucide:piggy-bank, lucide:percent, lucide:coins]  # cycle every ~0.6s
    bg_queries: [rising chart dark, gold coins dark, calculator dark]  # cross-cuts across a long scene
    narration: 知らないと一生損する、複利の力を30秒で解説します。
  - kind: diagram
    header: 利息が利息を生む
    layout: horizontal             # or vertical (default)
    bg_query: gold coins stacking dark
    nodes:
      - { icon: lucide:piggy-bank, label: 元本 }
      - { icon: lucide:trending-up, label: 利息 }
    narration: 複利は利息にも利息がつき、雪だるま式に増えます。
  - kind: formula
    header: 複利の公式
    bg_query: glowing data numbers dark
    latex: A = P\left(1 + \frac{r}{n}\right)^{nt}   # plain scalar, valid LaTeX, NO ':' inside
    note: 時間 t の指数で増える
    narration: 続ける年数が長いほど爆発的に増えます。
  - kind: points
    header: 活かす3つのコツ
    bg_query: business desk dark
    items:
      - { icon: lucide:clock, text: 早く始める }
      - { icon: lucide:repeat, text: 再投資する }
    narration: 早く始め、再投資し、手数料を抑える。
ja:
  title: '複利の力とは？30秒で #Shorts'
  description: |
    ...
    #Shorts #お金 #投資
```

Authoring rules:
- `title` scene first; its narration is the energetic hook (don't hold one image — `icons` cycle, `lottie` plays once then exits).
- Icons: use valid `lucide:*` names (piggy-bank, trending-up, coins, percent, clock, calculator, shield, landmark, globe, scale, rocket, …). An invalid name renders an empty box.
- `bg_query`/`bg_queries`: English, concrete, "…dark" so the darkened scrim keeps text readable. Multiple queries → the scene cross-cuts between clips (so a long scene isn't one static shot).
- Captions are generated from `narration` (active karaoke, chunked at 、。, char-by-char accent fill). Japanese wraps safely (`lineBreak: strict`) — keep node labels short.
- Vary `accent` colour and diagram `layout` between shorts so a batch doesn't look identical.

### B. `remotion-toplist` — TOP5 ranking
One stock clip per ranked entry. Orchestrator: `python -m src.remotion_toplist_gen <project> <short_id>` (carries the project's Irodori voice config; `--source both|pexels|envato`). Build helper: `tools/remotion_toplist_build.py`. Composition: `remotion/src/Toplist.tsx`.

## Stock sources & the cache
- **Pexels / Pixabay** (free API, `PEXELS_API_KEY` / `PIXABAY_API_KEY` in `.env`): fast, parallel — the default for backgrounds.
- **Envato** (subscription, browser automation via `envato-agent-browser`): higher quality but SLOW (per-clip browser fetch). The toplist `fetch_stock` falls back to Pexels on any Envato failure.
- Fetched clips are cached under `remotion/public/stock/<id>/` and can grow to **hundreds of GB**. It is a regenerable cache — safe to delete (`rm -rf remotion/public/stock`); finished mp4s live in `projects/*/output/`. Pexels re-fetch is fast; Envato re-fetch is slow.

## Assets (committed, referenced by the composition)
`remotion/public/bgm/calm.mp3` (BGM, low volume), `remotion/public/sfx/{whoosh,pop}.wav` (scene-change / element-entrance SFX, mixkit — commercial OK), `remotion/public/lottie/concept.json`.
- ⚠️ The default BGM `calm.mp3` is "Inspired" by Kevin MacLeod (incompetech), **CC-BY** → a credit line is required in each video description. Swap to a no-attribution Pixabay track for new channels.

## Pipeline gotchas
- **Irodori TTS must be up** (port 10104) or narration synthesis fails → restart `nohup bash tools/irodori-tts/start.sh`. Narration uses the Irodori male voice (`clone_ref2`).
- After generating, present the mp4 with the `! open "<path>"` command (the assistant's own `open` doesn't surface to the user's GUI).
- Upload only after human OK. For a brand-new project, register it in the DB first (`src.db.upsert_series`, theme must satisfy the CHECK constraint) or the upload crashes mid-batch on the `videos_series_id_fkey` FK (the YouTube upload still succeeds; only the DB write fails). Pass `--token` explicitly (never `--channel`) and verify channelTitle. See the money_concept example.

## Standard workflow
1. Confirm theme/channel. 2. Propose the panel/scene plan + narration, get OK. 3. Write `projects/<proj>/shorts/<id>.yaml`. 4. Generate with `concept_explainer_gen` (or `remotion_toplist_gen`). 5. Show the mp4. 6. After approval, upload public with the explicit token. 7. Sync stats (`youtube_stats_sync --skip-dislikes`).
