#!/usr/bin/env python3
"""Render the SSAC 2027 abstract as a formatted PDF (letter, academic style)."""
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, KeepTogether)

OUT = "abstract_ssac2027.pdf"
doc = SimpleDocTemplate(OUT, pagesize=letter,
                        leftMargin=1 * inch, rightMargin=1 * inch,
                        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
                        title="Concussions in Plain Sight",
                        author="Jacob Ruan")

ss = getSampleStyleSheet()
title = ParagraphStyle("T", parent=ss["Title"], fontName="Times-Bold",
                       fontSize=14, leading=17, alignment=TA_CENTER,
                       spaceAfter=4)
meta = ParagraphStyle("M", parent=ss["Normal"], fontName="Times-Roman",
                      fontSize=10, leading=12.5, alignment=TA_CENTER,
                      textColor=colors.HexColor("#444444"), spaceAfter=10)
body = ParagraphStyle("B", parent=ss["Normal"], fontName="Times-Roman",
                      fontSize=10, leading=13.1, alignment=TA_JUSTIFY,
                      spaceAfter=6)
cap = ParagraphStyle("C", parent=ss["Normal"], fontName="Times-Roman",
                     fontSize=8.5, leading=10.5, alignment=TA_JUSTIFY,
                     textColor=colors.HexColor("#333333"), spaceBefore=5)

def sec(name, text):
    return Paragraph(f"<b>{name}.</b> {text}", body)

story = [
    Paragraph("Concussions in Plain Sight: Impaired Play and Scoreboard-Dependent "
              "Removal After Head Hits in the NFL", title),
    Paragraph("Jacob Ruan &nbsp;&middot;&nbsp; Research Paper Competition — American Football Track", meta),

    sec("Introduction",
        "Survey research estimates that 12&ndash;78% of sport concussions go unreported, but no "
        "method exists to detect them observationally. We ask whether NFL concussions are visible "
        "in public play-by-play data before diagnosis: do quarterbacks who remain in games after "
        "violent hits show the performance signature of diagnosed cases, and do removal decisions "
        "respond to competitive stakes rather than medical need? These questions bear directly on "
        "protocol reform, spotter-system effectiveness, and the reliability of the injury data "
        "underlying league safety policy."),

    sec("Methods",
        "Public data only: nflverse play-by-play (339,347 QB dropbacks, 2009&ndash;2025, including "
        "22,207 violent events &mdash; sacks or defensive roughing/unnecessary-roughness/"
        "lowering-the-helmet penalty hits), weekly injury reports (2,307 concussion episodes; 90 "
        "QB-games followed by a new concussion listing the subsequent week), and OverTheCap "
        "contract data. We estimate within-game event studies around each QB&rsquo;s first violent "
        "event, comparing post-hit EPA-per-dropback changes in later-diagnosed versus "
        "hit-but-undiagnosed QBs, with three falsification tests: lower-body-injury games as a "
        "negative control, pre-event trend checks, and placebo events. Removal behavior is "
        "estimated by difference-in-differences: excess QB removal after violent versus quiet "
        "snaps, across win-probability bands (close versus decided games). All specifications were "
        "frozen on the 2009&ndash;2023 development window and confirmed in a single pre-registered "
        "run on held-out 2024&ndash;2025 data (Table 1). Code, pre-registration, and data-build "
        "scripts are public."),

    sec("Results",
        "Twenty-one of 90 QBs (23%) finished the game that placed them on the concussion report; "
        "77% of these 90 games &mdash; including all 21 finished ones &mdash; contain no in-game "
        "injury annotation in the official play-by-play record. Later-diagnosed QBs who continued "
        "playing declined by 0.33 EPA per dropback relative to hit-but-undiagnosed QBs "
        "(z&nbsp;=&nbsp;&minus;3.35, p&nbsp;&lt;&nbsp;0.001) &mdash; approximately the gap between "
        "an elite starter and a backup, emerging mid-game. The decline is head-specific: QBs "
        "playing through lower-body injuries show no excess decline (&minus;0.03, p&nbsp;=&nbsp;0.47), "
        "and pre-event trends are flat. Removal decisions track stakes precisely where medical "
        "need was real: within diagnosed games, removal after a violent hit was 15.6 percentage "
        "points more likely when the game was already decided than when close (p&nbsp;=&nbsp;0.04), "
        "while the same comparison across all games in quarters 1&ndash;3 is null (p&nbsp;=&nbsp;0.83)."),

    sec("Conclusion",
        "Concussions hide in plain sight in public data: a quarter of concussed QBs finish their "
        "games, visibly impaired by performance measures yet invisible to the official in-game "
        "record, and removal timing follows the scoreboard, not just symptoms. The findings "
        "support performance-anomaly triggers as a sideline screening complement, strengthen the "
        "case for removal authority independent of competitive context, and quantify the "
        "undercount in the surveillance data leagues cite. The method &mdash; detection of "
        "unreported injury from performance and participation records &mdash; extends to any "
        "league with public event data."),

    Spacer(1, 10),
]

hdr = ParagraphStyle("H", parent=ss["Normal"], fontName="Times-Bold", fontSize=9, leading=11, alignment=TA_CENTER)
cell = ParagraphStyle("CE", parent=ss["Normal"], fontName="Times-Roman", fontSize=9, leading=11, alignment=TA_CENTER)
lft = ParagraphStyle("L", parent=cell, alignment=0)

rows = [
    ["Pre-registered statistic", "Development\n2009–2023", "Sealed\n2024–2025", "Pooled\n2009–2025"],
    ["S1  Diagnosed QB-games: finished the game", "19/80 (23.8%)", "2/10 (20.0%)", "21/90 (23.3%)"],
    ["S2  No in-game injury annotation", "59/80 (73.8%)", "10/10 (100%)", "69/90 (76.7%)"],
    ["S3  Post-hit EPA/dropback, diagnosed − undiagnosed", "−0.333 (p = 0.002)", "−0.290", "−0.327 (p = 0.001)"],
    ["S4  Removal DiD, decided − close (diagnosed games)", "+0.155 (p = 0.054)", "+0.177", "+0.156 (p = 0.036)"],
    ["S4-null  Same DiD, all games, quarters 1–3", "+0.000 (p = 0.96)", "−0.007", "−0.001 (p = 0.83)"],
]
data = [[Paragraph(r[0], hdr if i == 0 else lft)] +
        [Paragraph(x.replace("\n", "<br/>"), hdr if i == 0 else cell) for x in r[1:]]
        for i, r in enumerate(rows)]
t = Table(data, colWidths=[2.85 * inch, 1.25 * inch, 1.15 * inch, 1.25 * inch])
t.setStyle(TableStyle([
    ("LINEABOVE", (0, 0), (-1, 0), 1.0, colors.black),
    ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
    ("LINEBELOW", (0, -1), (-1, -1), 1.0, colors.black),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
]))
story += [
    KeepTogether([t,
    Paragraph("<b>Table 1.</b> All four pre-registered statistics, estimated with specifications "
              "frozen on the development window, then confirmed in a single pre-registered run on "
              "held-out 2024&ndash;2025 data before pooling. Sealed-window estimates are reported "
              "without p-values per the pre-registration (two seasons; directional consistency "
              "criteria). S4-null is the falsification test: the incentive effect exists only in "
              "games where a concussion was medically in progress.", cap)]),
]

doc.build(story)
print("wrote", OUT)
