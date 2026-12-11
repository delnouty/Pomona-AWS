"""Build the defence deck docs/P8_soutenance_FR.pdf (15 slides, 16:9).

Usage (needs reportlab and pillow; cairosvg only to redraw the architecture image):
    python docs/deck/make_deck.py            # writes docs/P8_soutenance_FR.pdf
    python docs/deck/make_deck.py out.pdf    # writes another file

The slide order follows the official plan: 1 problem and data, 2 S3 + EMR
environment, 3 PySpark chain, 4 demonstration, 5 synthesis and conclusion.
"""

from __future__ import annotations

import os
import re
import sys

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
DOCS = os.path.dirname(HERE)
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DOCS, "P8_soutenance_FR.pdf")

W, H = 960, 540
M = 40
CW = W - 2 * M
FOOTER_Y = 30

# ---------------------------------------------------------------- fonts
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts", "/Library/Fonts"]


def _font(name):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    import reportlab

    return os.path.join(os.path.dirname(reportlab.__file__), "fonts", name)


pdfmetrics.registerFont(TTFont("DV", _font("DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", _font("DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DVM", _font("DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DV", boldItalic="DVB")

# ---------------------------------------------------------------- colours
NAVY = HexColor("#1f3a5f")
INK = HexColor("#1f2937")
GREY = HexColor("#6b7280")
LINE = HexColor("#d1d5db")
HEAD_FILL = HexColor("#e8eef7")
ZEBRA = HexColor("#f9fafb")
CODE_FILL = HexColor("#f3f4f6")
PARTS = {
    1: ("PROBLÉMATIQUE ET DONNÉES", HexColor("#d97706")),
    2: ("ENVIRONNEMENT BIG DATA : S3 ET EMR", HexColor("#2563eb")),
    3: ("CHAÎNE DE TRAITEMENT PYSPARK", HexColor("#6d28d9")),
    4: ("DÉMONSTRATION", HexColor("#15803d")),
    5: ("SYNTHÈSE ET CONCLUSION", NAVY),
}
ORANGE = PARTS[1][1]
BLUE = PARTS[2][1]
PURPLE = PARTS[3][1]
GREEN = PARTS[4][1]

NBSP = "\u00a0"


def fr(text: str) -> str:
    """Keep French numbers and short units on one line: 22 688, 1 280 × 1 280, 98 Mo."""
    text = re.sub(r"(?<=\d) (?=\d{3}\b)", NBSP, text)
    text = text.replace(" × ", NBSP + "×" + NBSP)
    text = re.sub(r"(?<=\d) (?=(Mo|Go|s|min|h|%|USD|images|cœurs)\b)", NBSP, text)
    text = re.sub(r" (?=[:;»?!])", NBSP, text)
    text = text.replace("« ", "«" + NBSP)
    return text


def style(size=14, color=INK, bold=False, leading=None, font=None):
    return ParagraphStyle(
        "s",
        fontName=font or ("DVB" if bold else "DV"),
        fontSize=size,
        leading=leading or size * 1.32,
        textColor=color,
        alignment=TA_LEFT,
    )


def mono(t):
    return "<font name='DVM'>" + t.replace(" ", NBSP) + "</font>"


# ---------------------------------------------------------------- blocks
class Block:
    def wrap(self, w):  # -> height
        raise NotImplementedError

    def draw(self, c, x, ytop, w):
        raise NotImplementedError


class Par(Block):
    def __init__(self, html, **kw):
        self.p = Paragraph(fr(html), style(**kw))

    def wrap(self, w):
        return self.p.wrap(w, 1000)[1]

    def draw(self, c, x, ytop, w):
        h = self.wrap(w)
        self.p.drawOn(c, x, ytop - h)


class Tag(Block):
    """Small upper-case section label."""

    def __init__(self, text, color, size=11):
        self.p = Paragraph(fr(text.upper()), style(size, color, bold=True))

    def wrap(self, w):
        return self.p.wrap(w, 100)[1]

    def draw(self, c, x, ytop, w):
        h = self.wrap(w)
        self.p.drawOn(c, x, ytop - h)


class Bullets(Block):
    def __init__(self, items, size=15, gap=9, mark="•", mark_color=BLUE):
        self.items = [Paragraph(fr(i), style(size)) for i in items]
        self.size, self.gap, self.mark, self.mc = size, gap, mark, mark_color
        self.ind = size * 1.1

    def wrap(self, w):
        return sum(p.wrap(w - self.ind, 1000)[1] for p in self.items) + self.gap * (
            len(self.items) - 1
        )

    def draw(self, c, x, ytop, w):
        y = ytop
        for p in self.items:
            h = p.wrap(w - self.ind, 1000)[1]
            c.setFillColor(self.mc)
            c.setFont("DVB", self.size)
            c.drawString(x, y - self.size * 1.02, self.mark)
            p.drawOn(c, x + self.ind, y - h)
            y -= h + self.gap


class Tbl(Block):
    def __init__(self, rows, fracs, size=13.5, pad=6, header=True, bold_first=False):
        self.rows, self.fracs, self.size, self.pad = rows, fracs, size, pad
        self.header, self.bold_first = header, bold_first

    def _table(self, w):
        cells = []
        for r, row in enumerate(self.rows):
            line = []
            for k, txt in enumerate(row):
                b = (r == 0 and self.header) or (k == 0 and self.bold_first)
                line.append(
                    Paragraph(
                        fr(txt), style(self.size, NAVY if r == 0 and self.header else INK, bold=b)
                    )
                )
            cells.append(line)
        t = Table(cells, colWidths=[f * w for f in self.fracs])
        cmds = [
            ("GRID", (0, 0), (-1, -1), 0.6, LINE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), self.pad),
            ("BOTTOMPADDING", (0, 0), (-1, -1), self.pad),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]
        if self.header:
            cmds.append(("BACKGROUND", (0, 0), (-1, 0), HEAD_FILL))
        start = 1 if self.header else 0
        for r in range(start, len(self.rows)):
            if (r - start) % 2 == 1:
                cmds.append(("BACKGROUND", (0, r), (-1, r), ZEBRA))
        t.setStyle(TableStyle(cmds))
        return t

    def wrap(self, w):
        return self._table(w).wrap(w, 1000)[1]

    def draw(self, c, x, ytop, w):
        t = self._table(w)
        h = t.wrap(w, 1000)[1]
        t.drawOn(c, x, ytop - h)


class Code(Block):
    def __init__(self, text, size=11.5, fill=CODE_FILL):
        self.lines = text.strip("\n").split("\n")
        self.size, self.fill = size, fill
        self.lead = size * 1.38
        self.pad = 11

    def wrap(self, w):
        return len(self.lines) * self.lead + 2 * self.pad - (self.lead - self.size)

    def draw(self, c, x, ytop, w):
        h = self.wrap(w)
        c.setFillColor(self.fill)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.8)
        c.roundRect(x, ytop - h, w, h, 6, stroke=1, fill=1)
        c.setFillColor(INK)
        c.setFont("DVM", self.size)
        y = ytop - self.pad - self.size * 0.85
        for line in self.lines:
            c.drawString(x + self.pad, y, line)
            y -= self.lead
        widest = max(pdfmetrics.stringWidth(s, "DVM", self.size) for s in self.lines)
        assert widest + 2 * self.pad <= w + 0.5, (
            f"code line too wide: {widest:.0f} > {w - 2 * self.pad:.0f}"
        )


class Callout(Block):
    def __init__(self, html, color, fill, size=14):
        self.p = Paragraph(fr(html), style(size))
        self.color, self.fill = color, fill
        self.pad = 12

    def wrap(self, w):
        return self.p.wrap(w - 2 * self.pad - 4, 1000)[1] + 2 * self.pad

    def draw(self, c, x, ytop, w):
        h = self.wrap(w)
        c.setFillColor(self.fill)
        c.setStrokeColor(self.color)
        c.setLineWidth(1.3)
        c.roundRect(x, ytop - h, w, h, 7, stroke=1, fill=1)
        self.p.drawOn(c, x + self.pad + 2, ytop - h + self.pad)


class Img(Block):
    def __init__(self, path, max_h=None, frame=True):
        self.path, self.max_h, self.frame = path, max_h, frame
        iw, ih = ImageReader(path).getSize()
        self.ratio = ih / iw

    def size(self, w):
        iw, ih = w, w * self.ratio
        if self.max_h and ih > self.max_h:
            ih, iw = self.max_h, self.max_h / self.ratio
        return iw, ih

    def wrap(self, w):
        return self.size(w)[1]

    def draw(self, c, x, ytop, w):
        iw, ih = self.size(w)
        x0 = x + (w - iw) / 2
        c.drawImage(self.path, x0, ytop - ih, iw, ih, mask="auto")
        if self.frame:
            c.setStrokeColor(LINE)
            c.setLineWidth(0.8)
            c.rect(x0, ytop - ih, iw, ih)


class Gap(Block):
    def __init__(self, h):
        self.h = h

    def wrap(self, w):
        return self.h

    def draw(self, c, x, ytop, w):
        pass


class V(Block):
    """Vertical stack. gap is the minimum gap between children."""

    def __init__(self, *kids, gap=10):
        self.kids, self.gap = kids, gap

    def wrap(self, w):
        return sum(k.wrap(w) for k in self.kids) + self.gap * (len(self.kids) - 1)

    def draw(self, c, x, ytop, w, extra=0.0):
        y = ytop
        n = max(len(self.kids) - 1, 1)
        for k in self.kids:
            k.draw(c, x, y, w)
            y -= k.wrap(w) + self.gap + extra / n


class Hz(Block):
    """Columns: list of (fraction, block)."""

    def __init__(self, *cols, gap=36):
        self.cols, self.gap = cols, gap

    def widths(self, w):
        free = w - self.gap * (len(self.cols) - 1)
        return [f * free for f, _ in self.cols]

    def wrap(self, w):
        return max(b.wrap(cw) for (_, b), cw in zip(self.cols, self.widths(w)))

    def draw(self, c, x, ytop, w):
        for (_, b), cw in zip(self.cols, self.widths(w)):
            b.draw(c, x, ytop, cw)
            x += cw + self.gap


# ---------------------------------------------------------------- page frame
c = canvas.Canvas(OUT, pagesize=(W, H))
c.setTitle("Fruits! — P8 Déployer un modèle dans le cloud — soutenance")
c.setAuthor("P8 Fruits!")
page = 0


def frame(part, title, subtitle=None):
    """Draw the slide frame and return the top y of the content area."""
    global page
    page += 1
    name, col = PARTS[part]
    c.setFillColor(HexColor("#ffffff"))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(col)
    c.rect(0, H - 6, W, 6, stroke=0, fill=1)
    c.setFont("DVB", 10)
    c.drawString(M, H - 27, f"{part} · {name}")
    c.setFillColor(NAVY)
    c.setFont("DVB", 26)
    c.drawString(M, H - 62, title)
    top = H - 80
    if subtitle:
        p = Paragraph(fr(subtitle), style(13.5, GREY))
        h = p.wrap(CW, 100)[1]
        p.drawOn(c, M, H - 74 - h)
        top = H - 80 - h - 4
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(M, FOOTER_Y, W - M, FOOTER_Y)
    c.setFillColor(GREY)
    c.setFont("DV", 8.5)
    c.drawString(M, FOOTER_Y - 13, "Fruits! · P8 Déployer un modèle dans le cloud · soutenance")
    c.drawRightString(W - M, FOOTER_Y - 13, str(page))
    return top - 14


def place(body: V, top, spread=True, max_gap=34):
    """Draw body between top and the footer, spreading spare height over the gaps."""
    bottom = FOOTER_Y + 22
    h = body.wrap(CW)
    assert h <= top - bottom + 0.5, f"slide {page}: content {h:.0f} pt > room {top - bottom:.0f} pt"
    extra = 0.0
    if spread and len(body.kids) > 1:
        extra = min(top - bottom - h, max_gap * (len(body.kids) - 1))
    body.draw(c, M, top, CW, extra=extra)


def end():
    c.showPage()


# ================================================================ 1. title
page += 1
c.setFillColor(NAVY)
c.rect(0, 0, W, H, stroke=0, fill=1)
c.setFillColor(ORANGE)
c.rect(0, H - 8, W, 8, stroke=0, fill=1)
white = HexColor("#ffffff")
soft = HexColor("#c7d2e0")
c.setFillColor(white)
c.setFont("DV", 14)
c.drawString(70, 380, "Projet 8 · Déployer un modèle dans le cloud")
c.setFont("DVB", 32)
c.drawString(70, 330, "Fruits! — une chaîne de traitement")
c.drawString(70, 290, "d'images Big Data sur AWS EMR")
c.setFillColor(soft)
c.setFont("DV", 15)
c.drawString(70, 225, "PySpark · MobileNetV2 · PCA Spark ML · Amazon S3 · région eu-west-3 (Paris)")
c.setFont("DV", 13)
c.drawString(70, 125, "Soutenance · décembre 2026")
c.setFont("DV", 11)
c.drawString(
    70, 103, fr("Exécution sur le cluster : 9 décembre 2026 · 22 688 images · 131 variétés")
)
end()

# ================================================================ 2. problématique
top = frame(1, "La problématique")
place(
    V(
        Hz(
            (
                0.5,
                V(
                    Tag("Contexte", ORANGE),
                    Bullets(
                        [
                            "<b>Fruits!</b> : jeune start-up de l'AgriTech qui veut sensibiliser le grand public "
                            "à la biodiversité des fruits.",
                            "Première étape : une <b>application mobile</b> qui reconnaît un fruit photographié.",
                            "Le nombre d'images va croître : il faut <b>dès maintenant</b> une architecture Big Data "
                            "qui passe à l'échelle.",
                        ],
                        size=14.5,
                    ),
                    gap=8,
                ),
            ),
            (
                0.5,
                V(
                    Tag("Objectifs de ce projet", ORANGE),
                    Bullets(
                        [
                            "Mettre en place l'<b>environnement Big Data</b> dans le cloud (stockage + calcul).",
                            "Écrire la <b>chaîne PySpark</b> : chargement, prétraitement, extraction de features, "
                            "<b>réduction de dimension (PCA)</b>.",
                            "<b>Exécuter toute la chaîne dans le cloud</b>, résultats écrits sur le stockage cloud.",
                        ],
                        size=14.5,
                    ),
                    gap=8,
                ),
            ),
        ),
        Tbl(
            [
                ["Contrainte", "Ce que cela impose"],
                [
                    "Passage à l'échelle",
                    "tout est distribué avec Spark ; rien n'est chargé en entier sur une machine",
                ],
                [
                    "Diffusion du modèle",
                    "les poids de MobileNetV2 envoyés <b>une fois</b> à chaque machine (broadcast)",
                ],
                [
                    "Réduction de dimension",
                    "PCA calculée avec <b>Spark ML</b>, pas avec une bibliothèque mono-machine",
                ],
                [
                    "RGPD",
                    "données stockées et traitées sur des serveurs <b>dans l'Union européenne</b>",
                ],
                ["Coûts", "cluster allumé uniquement pour les tests et la démonstration"],
            ],
            [0.25, 0.75],
            size=13.5,
            pad=6,
        ),
        gap=24,
    ),
    top,
)
end()

# ================================================================ 3. Fruits-360
top = frame(1, "Le jeu de données Fruits-360")
place(
    V(
        Hz(
            (
                0.64,
                Tbl(
                    [
                        ["Caractéristique", "Valeur"],
                        ["Variétés (classes)", "<b>131</b> (Apple Braeburn, Banana, Kiwi…)"],
                        ["Format", "JPEG couleur, <b>100 × 100</b> pixels, fond blanc"],
                        ["Étiquette", "nom du dossier de l'image"],
                        [
                            "Dossier <b>Test</b>",
                            "<b>22 688 images</b> (98 Mo) — <b>traité dans le cloud</b>",
                        ],
                        [
                            "Dossier Training",
                            "67 692 images — réservé à l'entraînement d'un futur classifieur",
                        ],
                        ["Données personnelles", "aucune (photos de fruits)"],
                    ],
                    [0.36, 0.64],
                    size=14,
                    pad=8,
                ),
            ),
            (
                0.36,
                Code(
                    """
Test/
├── Apple Braeburn/
│   ├── r_0_100.jpg
│   └── ...
├── Banana/
├── Kiwi/
└── ... (131 dossiers)
""",
                    size=13,
                ),
            ),
            gap=30,
        ),
        Callout(
            "<b>Deux environnements, un seul code.</b> En local : un extrait d'images pour développer et tester "
            "gratuitement. Dans le cloud : <b>toutes les images du dossier Test</b> depuis S3. "
            "Seule la configuration change.",
            ORANGE,
            HexColor("#fffbeb"),
            size=14.5,
        ),
        gap=30,
    ),
    top,
    max_gap=70,
)
end()

# ================================================================ 4. architecture
top = frame(2, "Architecture cloud")
legend = Hz(
    (
        0.5,
        Par(
            "<b>1</b> envoi des images (aws s3 sync) · <b>2</b> création du cluster, bootstrap lu depuis S3 · "
            "<b>3</b> tunnel SSH vers le maître · <b>4</b> exécution du notebook dans JupyterHub",
            size=11,
            color=GREY,
        ),
    ),
    (
        0.5,
        Par(
            "<b>5</b> lecture des images et écriture des résultats sur S3 depuis les nœuds · "
            "<b>6</b> téléchargement des résultats (aws s3 cp) · <b>7</b> arrêt du cluster (terminate-clusters)",
            size=11,
            color=GREY,
        ),
    ),
    gap=30,
)
room = top - (FOOTER_Y + 22) - legend.wrap(CW) - 10
place(
    V(Img(os.path.join(ASSETS, "architecture_emr.png"), max_h=room, frame=False), legend, gap=10),
    top,
    spread=False,
)
end()

# ================================================================ 5. briques
top = frame(2, "Les briques de l'architecture et leur rôle", "Critère C1-CE1")
place(
    V(
        Tbl(
            [
                ["Brique Big Data", "Service AWS", "Rôle dans l'architecture"],
                [
                    "Stockage distribué",
                    "<b>Amazon S3</b>",
                    "images d'entrée, features, composantes PCA, notebooks et journaux ; lu et écrit directement "
                    "par Spark (" + mono("s3://") + ")",
                ],
                [
                    "Calcul distribué",
                    "<b>Amazon EMR</b> (Spark sur YARN)",
                    "1 nœud maître (driver, YARN) + 2 nœuds core (exécuteurs) ; cluster éphémère",
                ],
                [
                    "Interface de travail",
                    "<b>JupyterHub + Livy</b>",
                    "le notebook PySpark envoie chaque cellule au cluster",
                ],
                [
                    "Environnement logiciel",
                    "<b>Bootstrap action</b>",
                    "mêmes versions de TensorFlow, pandas… sur tous les nœuds",
                ],
                [
                    "Supervision",
                    "<b>Spark History Server</b>",
                    "jobs, étapes, exécuteurs : preuve de la distribution",
                ],
                [
                    "Sécurité",
                    "<b>IAM</b>, groupe de sécurité, tunnel SSH",
                    "accès au cluster depuis une seule adresse IP",
                ],
                [
                    "Maîtrise des coûts",
                    "<b>AWS Budgets</b>, arrêt automatique",
                    "alerte à 10 USD/mois ; arrêt après 1 h d'inactivité",
                ],
            ],
            [0.21, 0.29, 0.50],
            size=14,
            pad=8,
        ),
    ),
    top,
)
end()

# ================================================================ 6. choix + RGPD
top = frame(2, "Choix des outils et conformité RGPD", "Critères C1-CE2 et C3-CE2")
place(
    V(
        Hz(
            (
                0.40,
                V(
                    Tag("Pourquoi EMR + S3", BLUE),
                    Bullets(
                        [
                            "Spark <b>géré</b> : pas d'installation de Hadoop/Spark à la main.",
                            "Cluster <b>éphémère</b>, facturé à la seconde ; les données restent dans S3.",
                            "<b>Alternatives</b> : Databricks (exploitation plus simple, coût de licence), "
                            "EMR Serverless (paiement par job), une seule machine (ne passe pas à l'échelle).",
                        ],
                        size=14.5,
                        gap=11,
                    ),
                    gap=10,
                ),
            ),
            (
                0.60,
                V(
                    Tag("RGPD : mesures et preuves (vérifiées le 9/12/2026)", BLUE),
                    Tbl(
                        [
                            ["Mesure", "Mise en œuvre", "Preuve"],
                            [
                                "Stockage dans l'UE",
                                "bucket en eu-west-3 (Paris)",
                                mono("get-bucket-location") + " → eu-west-3",
                            ],
                            [
                                "Traitement dans l'UE",
                                "cluster EMR en eu-west-3",
                                "nom DNS du nœud maître :<br/>"
                                + mono("….eu-west-3.compute")
                                + "<br/>"
                                + mono(".amazonaws.com"),
                            ],
                            [
                                "Confidentialité",
                                "Block Public Access (4 réglages), chiffrement SSE-S3",
                                "paramètres du bucket",
                            ],
                            [
                                "Accès au cluster",
                                "SSH depuis <b>une seule IP</b> (/32), puis tunnel",
                                "règle du groupe de sécurité",
                            ],
                        ],
                        [0.25, 0.37, 0.38],
                        size=12.5,
                        pad=6,
                    ),
                    gap=10,
                ),
            ),
            gap=30,
        ),
        Callout(
            "La région UE est <b>nécessaire mais pas suffisante</b> : avec des données personnelles, il faudrait aussi "
            "un contrat de sous-traitance, une durée de conservation, l'information des personnes et des journaux d'accès.",
            BLUE,
            HexColor("#eff6ff"),
            size=14,
        ),
        gap=24,
    ),
    top,
    max_gap=60,
)
end()

# ================================================================ 7. démarche
top = frame(
    2,
    "Démarche de mise en œuvre de l'environnement EMR",
    "Toutes les commandes, dans l'ordre : " + mono("aws/aws_steps.sh"),
)


class Card(Block):
    def __init__(self, n, title, body, when, col, fill, h):
        self.n, self.title, self.when, self.col, self.fill, self.h = n, title, when, col, fill, h
        self.body = Paragraph(fr(body), style(13))

    def wrap(self, w):
        return self.h

    def draw(self, c, x, ytop, w):
        h = self.h
        c.setFillColor(self.fill)
        c.setStrokeColor(self.col)
        c.setLineWidth(1.2)
        c.roundRect(x, ytop - h, w, h, 8, stroke=1, fill=1)
        c.setFillColor(self.col)
        c.circle(x + 22, ytop - 32, 12, stroke=0, fill=1)
        c.setFillColor(HexColor("#ffffff"))
        c.setFont("DVB", 13)
        c.drawCentredString(x + 22, ytop - 36.5, str(self.n))
        c.setFillColor(NAVY)
        c.setFont("DVB", 15)
        c.drawString(x + 44, ytop - 37, fr(self.title))
        bh = self.body.wrap(w - 32, 200)[1]
        self.body.drawOn(c, x + 16, ytop - 58 - bh)
        c.setFillColor(self.col)
        c.setFont("DV", 10.5)
        c.drawRightString(x + w - 12, ytop - 15, self.when)


once = (BLUE, HexColor("#eff6ff"), "une fois")
each = (ORANGE, HexColor("#fff7ed"), "à chaque séance")
steps = [
    (1, "AWS CLI + profil IAM", "accès au compte depuis le terminal", once),
    (2, "Bucket S3 à Paris", mono("aws s3 sync") + " des 22 688 images", once),
    (3, "Script bootstrap", "envoyé dans S3, lu par chaque nœud au démarrage", once),
    (4, "Clé SSH + rôles EMR", mono("create-key-pair") + ", " + mono("create-default-roles"), once),
    (
        5,
        "Création du cluster",
        mono("aws emr create-cluster") + " : <b>facturation à partir d'ici</b>",
        each,
    ),
    (6, "Attente « WAITING »", "démarrage + bootstrap : ≈ 10 min", each),
    (7, "Pare-feu + tunnel SSH", "port 22 pour mon IP ; ports 9443 et 18080", each),
    (8, "JupyterHub", "notebook, noyau PySpark, section 4.10", each),
    (9, "Résiliation", mono("terminate-clusters") + " ; les données restent dans S3", each),
]
legend7 = Par(
    "<font color='#2563eb'><b>■</b></font> une seule fois pour le projet    "
    "<font color='#d97706'><b>■</b></font> à chaque séance de travail (le cluster est facturé de l'étape 5 à l'étape 9)",
    size=12,
    color=GREY,
)
gap7 = 14
card_h = (top - (FOOTER_Y + 22) - legend7.wrap(CW) - 16 - 2 * gap7) / 3
rows7 = [
    Hz(
        *[(1 / 3, Card(n, t, b, w[2], w[0], w[1], card_h)) for n, t, b, w in steps[i : i + 3]],
        gap=16,
    )
    for i in (0, 3, 6)
]
place(V(*rows7, legend7, gap=gap7), top, spread=False)
end()

# ================================================================ 8. configuration
top = frame(
    2,
    "Configuration du cluster",
    "Testée sur emr-7.14.0 · 1 nœud maître + 2 nœuds core m5.xlarge (4 vCPU, 16 Go)",
)
place(
    V(
        Hz(
            (
                0.64,
                Code(
                    r"""
aws emr create-cluster --name p8-fruits \
  --release-label emr-7.14.0 \
  --applications Name=Hadoop Name=Spark Name=Livy Name=JupyterHub \
  --instance-groups \
      InstanceGroupType=MASTER,InstanceCount=1,InstanceType=m5.xlarge \
      InstanceGroupType=CORE,InstanceCount=2,InstanceType=m5.xlarge \
  --use-default-roles --ec2-attributes KeyName=p8-emr-key \
  --bootstrap-actions Path=s3://$BUCKET/bootstrap-emr.sh \
  --configurations file://$HOME/p8/emr-config.json \
  --steps file://$HOME/p8/emr-steps.json \
  --log-uri s3://$BUCKET/logs/ \
  --auto-termination-policy IdleTimeout=3600
""",
                    size=10.2,
                ),
            ),
            (
                0.36,
                Code(
                    r"""
#!/bin/bash   (bootstrap-emr.sh)
set -euxo pipefail
sudo python3 -m pip install \
  --ignore-installed packaging
sudo python3 -m pip install \
  tensorflow-cpu==2.16.2 \
  keras==3.5.0 numpy==1.26.4 \
  pandas==2.2.3 pyarrow==17.0.0 \
  pillow==10.4.0
python3 -c "import tensorflow"
""",
                    size=10.2,
                ),
            ),
            gap=18,
        ),
        Tbl(
            [
                ["Réglage", "Pourquoi"],
                [
                    "<b>Bootstrap</b> sur tous les nœuds",
                    "les exécuteurs ont besoin de TensorFlow : l'installer depuis le notebook ne l'installerait que sur le maître",
                ],
                [
                    "<b>Mêmes versions</b> qu'en local",
                    "le code testé en local tourne à l'identique sur le cluster",
                ],
                [
                    "<b>Python 3.9</b> pour PySpark, exécuteurs de <b>6 Go + 2 Go</b>",
                    "TensorFlow est installé pour ce Python ; un exécuteur tient sur chaque nœud core",
                ],
                [
                    "<b>Arrêt automatique</b> après 1 h",
                    "filet de sécurité si l'on oublie de résilier",
                ],
            ],
            [0.36, 0.64],
            size=12.5,
            pad=5,
        ),
        gap=16,
    ),
    top,
)
end()

# ================================================================ 9. chaîne PySpark
top = frame(
    3,
    "La chaîne de traitement PySpark",
    "Notebook, section 4.10 — exécutée sur le cluster, lecture et écriture dans S3",
)


class Flow(Block):
    def __init__(self, items, col, fill, size=12):
        self.items = [(t, Paragraph(fr(b), style(size))) for t, b in items]
        self.col, self.fill = col, fill
        self.arrow = 14

    def _bw(self, w):
        n = len(self.items)
        return (w - self.arrow * (n - 1)) / n

    def wrap(self, w):
        bw = self._bw(w)
        return max(p.wrap(bw - 20, 400)[1] for _, p in self.items) + 52

    def draw(self, c, x, ytop, w):
        bw, h = self._bw(w), self.wrap(w)
        for i, (t, p) in enumerate(self.items):
            bx = x + i * (bw + self.arrow)
            c.setFillColor(self.fill)
            c.setStrokeColor(self.col)
            c.setLineWidth(1.3)
            c.roundRect(bx, ytop - h, bw, h, 7, stroke=1, fill=1)
            c.setFillColor(self.col)
            c.setFont("DVB", 12.5)
            c.drawString(bx + 10, ytop - 23, t)
            assert pdfmetrics.stringWidth(t, "DVB", 12.5) <= bw - 16, t
            ph = p.wrap(bw - 20, 400)[1]
            p.drawOn(c, bx + 10, ytop - 34 - ph)
            if i < len(self.items) - 1:
                ax, ay = bx + bw + 3, ytop - h / 2
                c.setStrokeColor(self.col)
                c.setLineWidth(1.5)
                c.line(ax, ay, ax + self.arrow - 8, ay)
                c.setFillColor(self.col)
                pth = c.beginPath()
                pth.moveTo(ax + self.arrow - 6, ay)
                pth.lineTo(ax + self.arrow - 12, ay + 4)
                pth.lineTo(ax + self.arrow - 12, ay - 4)
                pth.close()
                c.drawPath(pth, stroke=0, fill=1)


place(
    V(
        Flow(
            [
                (
                    "1. Lecture",
                    mono("binaryFile") + " sur " + mono("s3://…/Test") + " ; étiquette = dossier",
                ),
                ("2. Prétraitement", "décodage, RGB, 224 × 224, mise à l'échelle [−1, 1]"),
                ("3. MobileNetV2", "transfer learning : vecteur de 1 280 features"),
                ("4. Centrage", mono("StandardScaler") + "<br/>" + mono("withMean=True")),
                ("5. PCA Spark ML", "k pour 90 % de la variance"),
                ("6. Écriture S3", "Parquet (features, PCA) et CSV (variance)"),
            ],
            PURPLE,
            HexColor("#f5f3ff"),
        ),
        Hz(
            (
                0.60,
                Code(
                    """
images = spark.read.format("binaryFile") \\
    .option("pathGlobFilter", "*.jpg") \\
    .option("recursiveFileLookup", "true") \\
    .load("s3://pomona-df-2026/Test")
images = images.withColumn(
    "label",
    element_at(split(images["path"], "/"), -2))
""",
                    size=12,
                ),
            ),
            (
                0.40,
                Bullets(
                    [
                        "Spark lit les images <b>directement dans S3</b> (EMRFS).",
                        "<b>Évaluation paresseuse</b> : rien n'est calculé avant une action ("
                        + mono("count")
                        + ", "
                        + mono("write")
                        + ").",
                        "Toutes les sorties sont écrites <b>directement dans S3</b> (critère C2-CE3).",
                    ],
                    size=14.5,
                    gap=12,
                    mark_color=PURPLE,
                ),
            ),
            gap=30,
        ),
        gap=34,
    ),
    top,
    max_gap=20,
)
end()

# ================================================================ 10. broadcast + UDF
top = frame(3, "Extraction des features : broadcast et pandas UDF", "Critère C3-CE3")
place(
    V(
        Hz(
            (
                0.5,
                V(
                    Tag("Diffusion des poids (driver)", PURPLE),
                    Code(
                        """
weights = new_model.get_weights()
bc_weights = sc.broadcast(weights)

def model_fn():        # sur chaque exécuteur
    model = MobileNetV2(weights=None, ...)
    new_model = Model(
        inputs=model.input,
        outputs=model.layers[-2].output)
    new_model.set_weights(bc_weights.value)
    return new_model
""",
                        size=11,
                    ),
                    gap=8,
                ),
            ),
            (
                0.5,
                V(
                    Tag("Pandas UDF par lots (exécuteurs)", PURPLE),
                    Code(
                        """
@pandas_udf("array<float>")
def featurize_udf(batches):
    model = model_fn()     # une fois par tâche
    for s in batches:
        yield featurize_series(model, s)

spark.conf.set(
    "spark.sql.execution.arrow.maxRecordsPerBatch",
    "256")
features_df.write.parquet("s3://.../Results")
""",
                        size=11,
                    ),
                    gap=8,
                ),
            ),
            gap=24,
        ),
        Tbl(
            [
                ["Mesure sur le cluster", "Valeur", "Ce que cela montre"],
                [
                    "Poids diffusés",
                    "260 tableaux, 9,0 Mo",
                    "une copie par exécuteur, pas une par tâche ; aucun téléchargement sur les exécuteurs",
                ],
                [
                    "Modèle reconstruit à partir des poids diffusés",
                    "<b>identique : True</b>",
                    "le broadcast est correct",
                ],
                ["Taille des lots Arrow", "256 images", "la mémoire des lots reste maîtrisée"],
            ],
            [0.30, 0.20, 0.50],
            size=13,
            pad=5,
        ),
        gap=18,
    ),
    top,
    max_gap=50,
)
end()

# ================================================================ 11. PCA
top = frame(3, "Réduction de dimension : PCA avec Spark ML")
place(
    V(
        Hz(
            (
                0.47,
                V(
                    Code(
                        """
scaler = StandardScaler(
    inputCol="features_vec",
    outputCol="features_centered",
    withMean=True, withStd=False)
centered = scaler.fit(features) \\
                 .transform(features)

pca = PCA(k=k, inputCol="features_centered",
          outputCol="pca_vec").fit(centered)
pca.transform(centered) ... \\
   .write.parquet("s3://.../Results_PCA")
""",
                        size=11.5,
                    ),
                    Tbl(
                        [
                            ["Résultat", "Valeur"],
                            ["Dimension avant / après", "1 280 → <b>185</b>"],
                            ["Variance conservée", "<b>90,0 %</b>"],
                            ["Composantes pour 50 % / 80 %", "14 / 80"],
                            ["Durée (ajustement + écriture)", "16,5 s"],
                        ],
                        [0.62, 0.38],
                        size=13.5,
                        pad=6,
                    ),
                    gap=18,
                ),
            ),
            (
                0.53,
                V(
                    Img(os.path.join(ASSETS, "pca_emr.png")),
                    Callout(
                        "La matrice de covariance ne fait que <b>1 280 × 1 280</b> : la PCA reste légère même avec "
                        "beaucoup plus d'images.",
                        PURPLE,
                        HexColor("#f5f3ff"),
                        size=13.5,
                    ),
                    gap=18,
                ),
            ),
            gap=28,
        ),
    ),
    top,
)
end()

# ================================================================ 12. exécution
top = frame(
    3,
    "Exécution sur le cluster et résultats",
    "Spark History Server et sorties dans S3 — exécution du 9 décembre 2026",
)
place(
    V(
        Hz(
            (
                0.60,
                V(
                    Img(os.path.join(ASSETS, "spark_timeline.png")),
                    Par(
                        "Event Timeline : exécuteurs ajoutés (bleu) et retirés (rouge) par l'allocation dynamique de Spark.",
                        size=11,
                        color=GREY,
                    ),
                    Img(os.path.join(ASSETS, "spark_executors.png")),
                    Par(
                        "Executors : <b>Active(3)</b> = driver + exécuteurs 6 et 7, <b>8 cœurs</b> ; "
                        "<b>Dead(5)</b> = exécuteurs 1 à 5, libérés plus tôt par l'allocation dynamique.",
                        size=11,
                        color=GREY,
                    ),
                    gap=5,
                ),
            ),
            (
                0.40,
                Tbl(
                    [
                        ["Mesure", "Valeur"],
                        ["Images / variétés", "<b>22 688 / 131</b> (tout le dossier Test)"],
                        [
                            "Cluster",
                            "1 maître + 2 core m5.xlarge ; <b>2 exécuteurs sur 2 machines</b>, 8 cœurs",
                        ],
                        ["Extraction des features", "<b>353 s</b>, 0 tâche en échec"],
                        ["PCA", "<b>16,5 s</b> ; 1 280 → 185 dimensions, 90,0 % de variance"],
                        ["Validation", "lignes = attendu = 22 688"],
                        [
                            "Sorties dans S3",
                            mono("Results/")
                            + ", "
                            + mono("Results_PCA/")
                            + ", "
                            + mono("Results_PCA_variance/")
                            + ", avec "
                            + mono("_SUCCESS"),
                        ],
                        ["Coût du cluster", "≈ 1,15 USD (estimation)"],
                    ],
                    [0.36, 0.64],
                    size=11.5,
                    pad=5,
                ),
            ),
            gap=22,
        ),
    ),
    top,
)
end()

# ================================================================ 13. démonstration
top = frame(4, "Démonstration", "Exécution du script PySpark sur le cloud (vidéo)")


class Step(Block):
    def __init__(self, n, title, body, col, size=15):
        self.n, self.title, self.col = n, title, col
        self.body = Paragraph(fr(body), style(size))
        self.size = size

    def wrap(self, w):
        return max(self.body.wrap(w - 290, 200)[1], 28)

    def draw(self, c, x, ytop, w):
        h = self.wrap(w)
        cy = ytop - 14
        c.setFillColor(self.col)
        c.circle(x + 14, cy, 14, stroke=0, fill=1)
        c.setFillColor(HexColor("#ffffff"))
        c.setFont("DVB", 14)
        c.drawCentredString(x + 14, cy - 5, str(self.n))
        c.setFillColor(self.col)
        c.setFont("DVB", 15.5)
        c.drawString(x + 42, cy - 5.5, self.title)
        bh = self.body.wrap(w - 290, 200)[1]
        self.body.drawOn(c, x + 290, ytop - 14 + self.size * 0.42 - bh + self.size * 0.3)
        _ = h


place(
    V(
        Step(
            1,
            "Console AWS · EMR",
            "cluster <b>p8-fruits</b> en état <b>Waiting</b>, région <b>Paris</b>, 3 machines",
            GREEN,
        ),
        Step(
            2,
            "Console AWS · S3",
            "bucket <b>pomona-df-2026</b> : " + mono("Test/") + " et ses 131 dossiers",
            GREEN,
        ),
        Step(
            3,
            "JupyterHub",
            "session Spark, chargement des images : <b>22 688 images, 131 classes</b> ; lancement de l'extraction",
            GREEN,
        ),
        Step(
            4,
            "Spark History Server",
            "onglet <b>Executors</b> : tâches sur les <b>deux</b> machines",
            GREEN,
        ),
        Step(
            5,
            "Console AWS · S3",
            mono("Results/")
            + ", "
            + mono("Results_PCA/")
            + " et leurs fichiers "
            + mono("_SUCCESS"),
            GREEN,
        ),
        Callout(
            "Vidéo enregistrée pendant une exécution sur le cluster EMR (2 min).",
            GREEN,
            HexColor("#f0fdf4"),
            size=14.5,
        ),
        gap=22,
    ),
    top,
    max_gap=30,
)
end()

# ================================================================ 14. synthèse
top = frame(5, "Synthèse")
place(
    V(
        Hz(
            (
                0.46,
                V(
                    Tag("Ce qui a été réalisé", NAVY),
                    Bullets(
                        [
                            "Environnement Big Data <b>S3 + EMR à Paris</b>, créé par script ("
                            + mono("aws/aws_steps.sh")
                            + ").",
                            "Chaîne PySpark complète <b>exécutée dans le cloud</b> : lecture S3, MobileNetV2 avec "
                            "<b>broadcast</b>, pandas UDF, <b>PCA Spark ML</b>, écriture S3.",
                            "<b>22 688 images</b> : 1 280 → 185 dimensions (90 % de variance) en ≈ 6 min, sur 2 machines.",
                            "Problèmes de déploiement résolus et documentés (bootstrap, version de Python, mémoire des "
                            "exécuteurs) : notebook, section 6.",
                        ],
                        size=15,
                        gap=16,
                        mark_color=NAVY,
                    ),
                    gap=10,
                ),
            ),
            (
                0.54,
                V(
                    Tag("Traitements critiques au passage à l'échelle (C3-CE1)", NAVY),
                    Tbl(
                        [
                            ["Traitement", "Réponse / piste"],
                            ["Diffusion du modèle", "broadcast : une copie par exécuteur"],
                            ["Inférence sur CPU", "lots de 256 ; piste : GPU"],
                            ["Milliers de petits fichiers S3", "piste : regrouper en Parquet"],
                            ["Répartition des données", "partitions selon la taille du cluster"],
                            ["PCA", "distribuée ; covariance 1 280 × 1 280"],
                            ["Collecte vers le driver", "validation distribuée, 5 lignes"],
                        ],
                        [0.47, 0.53],
                        size=13.5,
                        pad=11,
                    ),
                    gap=10,
                ),
            ),
            gap=30,
        ),
    ),
    top,
)
end()

# ================================================================ 15. conclusion
top = frame(5, "Conclusion et perspectives")
place(
    V(
        Callout(
            "<b>À ce volume (98 Mo), le cluster n'est pas plus rapide qu'un ordinateur seul.</b> Son intérêt : "
            "<b>ajouter des machines sans changer le code</b> quand les images se compteront en millions.",
            NAVY,
            HexColor("#eef2f7"),
            size=16,
        ),
        Hz(
            (
                0.5,
                V(
                    Tag("Limites", ORANGE),
                    Bullets(
                        [
                            "Qualité des features <b>non évaluée</b> : aucun classifieur entraîné.",
                            "Sécurité de démonstration : administrateur sans MFA, mot de passe JupyterHub par défaut.",
                            "Mode interactif (notebook + tunnel), pas adapté à la production.",
                        ],
                        size=16,
                        gap=16,
                        mark_color=ORANGE,
                    ),
                    gap=10,
                ),
            ),
            (
                0.5,
                V(
                    Tag("Perspectives", NAVY),
                    Bullets(
                        [
                            "Entraîner un <b>classifieur</b> sur les composantes PCA.",
                            "Regrouper les images en <b>Parquet</b>, fixer le partitionnement.",
                            "Passer en <b>jobs</b> "
                            + mono("spark-submit")
                            + " (étapes EMR ou EMR Serverless).",
                            "Droits minimaux et MFA pour la production.",
                        ],
                        size=16,
                        gap=16,
                        mark="→",
                        mark_color=NAVY,
                    ),
                    gap=10,
                ),
            ),
            gap=36,
        ),
        gap=34,
    ),
    top,
    max_gap=16,
)
end()

c.save()
print(f"{OUT}: {page} slides")
