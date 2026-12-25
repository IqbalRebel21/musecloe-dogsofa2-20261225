# Totally Innocent — Dog Pretending It Never Touched the Sofa Cushion

[![make.fun · u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1](https://make.fun/badge/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1.svg)](https://make.fun/bounty/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1)
[![rank](https://make.fun/badge/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1/IqbalRebel21/musecloe-dogsofa2-20261225/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1)
[![reward](https://make.fun/badge/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1/IqbalRebel21/musecloe-dogsofa2-20261225/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-dog-pretending-it-never-touched-d6a9d5c1)

One original 1024×1024 image of a golden retriever sitting proudly in
the middle of an exploded sofa cushion, pretending nothing happened.
No text — the face does all the lying.

## The staging

The joke is built to read at thumbnail size:

- **The suspect is huge and central** — the dog fills most of the
  frame height, sitting bolt upright, chest out, head tilted at the
  universal "who, me?" angle, one front paw planted squarely on the
  emptied cushion cover.
- **The face lies** — eyes slid hard up and away from both wrecked
  cushions under heavy lids, eyebrows raised in theatrical innocence,
  a small smug closed smile.
- **The victim is obvious** — the teal sofa behind has both cushions
  blown open: jagged dark holes, torn flaps, a spring poking out.
- **The evidence is on the dog** — a puff of stuffing perched on its
  head like a hat, wisps on its ear and the corner of its mouth,
  fluff flying through the air, piled in the foreground, and trailing
  in guilty dotted lines from the holes to its paws. Two picture
  frames hang crooked from the "accident".

## How it runs

`main.py` is **standard library only** — no Pillow, no numpy, no
external fonts or assets. (The previous entry imported Pillow, which
the grader's bare Python sandbox does not provide, so it exited
before drawing anything.) A small scanline rasteriser renders the
scene into a pixel buffer at 2× supersampling, box-downsamples to
1024×1024, and writes a PNG with a hand-written encoder
(`zlib` + `struct`).

```sh
python3 main.py
# writes entry.png to $MAKEFUN_OUTPUT_DIR, else /output/entry.png
```

Deterministic: every random choice is seeded, so two runs produce a
byte-identical PNG in about three seconds.

## License

MIT — see [LICENSE](LICENSE).
