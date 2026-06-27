Author 3 NEW YouTube Shorts scripts (YAML) for the **__PROJ__** channel (theme: __THEME__) in /Users/apple/dev/claude-code/claude-code-gen-shorts. Write 3 files to projects/__PROJ__/shorts/<id>.yaml.

FIRST run `ls projects/__PROJ__/shorts/` and read a few existing filenames. Pick 3 DISTINCT "TOP5" topics + filenames that are NOT already present (be creative; vary from prior days). Theme to draw from: __THEME__.

Use this EXACT schema (composition: remotion-toplist):
```yaml
id: __PREFIX__-<kebab-topic>
composition: remotion-toplist
voice_speed: 1.35
title: {text: "<topic> TOP5", subtitle: "", narration: <1 JA intro sentence>, duration_sec: 2.5, stock_query: <ONE english stock-video query>}
hook: {narration: <2 punchy JA sentences that raise the stakes>, stock_queries: [<exactly 3 english queries>]}
scene_change_sfx: short whoosh transition swoosh, quick
entries:   # exactly 5, rank 5,4,3,2,1 ; rank 1 is the climax and comes LAST, its narration starts "そして第1位、"
  - {rank: 5, ja_name: <name>, caption: <punchy JA <=18 chars>, narration: <2 JA sentences starting "第5位、">, stock_queries: [<exactly 2 english>], sfx_prompt: <short english>}
  - {rank: 4, ...}
  - {rank: 3, ...}
  - {rank: 2, ...}
  - {rank: 1, ...}
ja: {title: '<topic> TOP5、1位は<...> #Shorts', description: "<3-4 JA lines>\n#Shorts #<tag> #<tag>", hook_caption: <short JA>}
```

HARD RULES:
- title.stock_query = exactly 1; hook.stock_queries = exactly 3; every entry.stock_queries = exactly 2.
- stock_queries are LITERAL, VISUAL, CONCRETE English stock-VIDEO search phrases that match that line's subject (they drive Envato search). Use 2 different shots per rank. AVOID heavy 4K studio terms like "chalkboard filled with equations" (they time out) — prefer real-world footage phrases.
- Narration: Japanese, energetic, 1-2 sentences/line. Use only well-established facts; round/qualify uncertain numbers ("約","〜と言われています"); never fabricate statistics, studies, dates, or names. For psychology/dating themes frame as tendencies, responsibly.
- id MUST equal the filename stem, prefix "__PREFIX__-". NO heygen, NO en_name, NO i18n blocks.
- Validate each file parses as YAML before finishing.

Output nothing but a one-line confirmation per file. Do not ask questions; just create the 3 files.
