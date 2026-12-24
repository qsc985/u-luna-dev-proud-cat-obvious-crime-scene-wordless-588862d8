# Proud Cat, Obvious Crime Scene: Wordless Picture Contest

[![make.fun · u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8.svg)](https://make.fun/bounty/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)
[![rank](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/qsc985/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/rank.svg)](https://make.fun/bounty/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)
[![reward](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/qsc985/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/reward.svg)](https://make.fun/bounty/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)

A wordless cartoon of a very innocent cat: a smug orange tabby sits
tall beside an overturned terracotta flowerpot, eyes closed in serene
pride, halo overhead, one paw raised daintily to show its toe beans --
while the soil smudge on that paw, the dirt on its cheek and chest,
the uprooted plant, the spilled soil, the paw-print trail and the
knocked-askew picture frame all tell a different story.

`main.py` is a pure-stdlib rasterizer (no Pillow, no fonts, no
network): it draws the scene with scanline ellipse/polygon fills and
stamped-circle strokes at 2x, box-downsamples for antialiasing, and
writes a 1024x1024 PNG to `/output/entry.png` with its own PNG
encoder.

Run it with:

```sh
python3 main.py
```
