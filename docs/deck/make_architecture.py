"""Make docs/deck/assets/architecture_emr.png from docs/architecture_cloud.svg.

The diagram in docs/ is a template (bucket and profile left as placeholders).
For the deck it is filled with the values of the run of 9 December 2026, its
title and the PySpark row are cut (slide 4 has its own title, slide 9 shows the
chain), and it is rendered large enough to stay readable on a projector.

Usage: python docs/deck/make_architecture.py   (needs cairosvg)
"""

import os

import cairosvg

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "architecture_cloud.svg")
DST = os.path.join(HERE, "assets", "architecture_emr.png")

REPLACE = [
    ("AWS CLI (profil p8)", "AWS CLI (profil daria-cli)"),
    ("clé SSH, ~/p8/.aws (profil p8)", "clé SSH, ~/.aws (profil daria-cli)"),
    ("Amazon EMR 7.x – cluster", "Amazon EMR 7.14.0 – cluster"),
    (
        "bucket p8-fruits-&lt;initiales&gt;-2026 (accès public bloqué)",
        "bucket pomona-df-2026 (accès public bloqué, chiffré SSE-S3)",
    ),
    ("utilisateur p8 (CLI)", "utilisateur daria-cli (CLI)"),
    ("alerte avant 10 €", "alerte avant 10 USD"),
]

# Keep the local station, the AWS account box and the IAM / security / budget row;
# drop the title (y < 92) and the PySpark chain with its legend (y > 708).
VIEWBOX = "20 92 1560 616"

svg = open(SRC, encoding="utf-8").read()
for old, new in REPLACE:
    assert old in svg, f"not found in the template: {old}"
    svg = svg.replace(old, new)
svg = svg.replace(
    'width="1600" height="925" viewBox="0 0 1600 925"',
    f'width="1560" height="616" viewBox="{VIEWBOX}"',
    1,
)
assert VIEWBOX in svg
cairosvg.svg2png(bytestring=svg.encode("utf-8"), write_to=DST, output_width=1560 * 2)
print(DST)
