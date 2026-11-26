# Broader concussion screen: candidates and inclusion rule

Written 2026-11-05. Both the candidate list (`candidates.csv`) and this rule were frozen before any candidate was news-checked, and before anything was computed about any candidate's win-probability band, violent hits, removal, EPA or finishing status. Development seasons 2009–2023 only.

## Why

The "Head" check (`explore_headlabels/`) showed that the frozen label rule misses concussions that were reported in the news but listed differently, or not at all. A concussion leaves no next-week listing for any of these reasons:
- the injury report used another body part;
- the game was the team's last of the season;
- the listing was missed.

This screen looks for those concussions systematically.

## Candidates (174 QB-games, `candidates.csv`)

"Starter" means the first passer on a team's dropbacks in the game. "Exit" means 5 or more team dropbacks came after his last one. Games already in the corrected label set are excluded (the 95 games of `explore_headlabels` (b+fixes) plus the 80 frozen games).

| Pool | Definition | n |
|---|---|---|
| A | The starter exits, and an injury note in the play-by-play names him (his last name within 40 characters of "injur") | 144 |
| B_final | The starter exits with no injury note, in his team's last game of the season, so no next-week injury report exists | 20 |
| C | The starter does not exit, has no listing in weeks W−1 or W, and has a new week W+1 listing of Neck, Eye, Jaw, Face, Migraine or Headache | 10 |

Not screened:
- Exits with no injury note that were not the team's last game (about 344). These are mostly benchings, so the yield is low.
- Finishers whose next-week listing names some other body part.

A concussed player who finished and was never diagnosed cannot be found this way. That limit applies to every label set in the paper.

## Classification

Each candidate gets one `label_class` from contemporaneous public reporting:
- **CONCUSSION_THIS_GAME:** reporting says he had a concussion, concussion symptoms, or a protocol evaluation that led to a diagnosis, from an injury in this game.
- **CONCUSSION_OTHER_TIMING:** a concussion, but from practice or another game.
- **NOT_CONCUSSION:** the injury was reported as something else, with no concussion reported.
- **UNCLEAR:** reporting is not enough to decide, or a concussion was announced and then retracted.

## Label sets

- **(d) Primary.** `explore_headlabels` (b+fixes) plus the CONCUSSION_THIS_GAME candidates.
- **(e) Sensitivity.** (d) plus the UNCLEAR candidates.
- **(d-listed).** (d) restricted to games with some next-week injury-report listing. This separates the effect of adding news-only concussions.

The paper's frozen rule (a) and `explore_headlabels` (b+fixes) are reported alongside.

## Implementation

- An added game leaves the undiagnosed comparison group wherever one is used.
- A season-final game is attributed directly to that game. There is no W−1 mapping for it.
- Classifications are final as recorded in `news/` and will not be revised after outcomes are seen.
- Nothing in this screen reads or computes on 2024–2025 data.

## Known asymmetry

Pools A and B select players who left the game. Adding confirmed concussions from those pools adds removals and no finishers. The screen should therefore raise the removal rate in every game-state band. It is not designed to favour any one band, since an injury note or a season-final game does not depend on the score. Still, this is why (d-listed) is reported.

## Addendum: independent enumeration (written 2026-11-05, before any results)

Four agents are building a list of every QB concussion reported in the news, 2009–2023 (`enum/`). They start from public reporting, not from the injury report, and they see none of our labels or data.

**Matching.** Each enumerated concussion is matched to a QB-game: injury game → game_id, QB → gsis_id. It is then classed as one of:
1. already in the (b+fixes) set;
2. in the screen candidates;
3. new, meaning in neither.

**Main use.** The overlap measures how many news-reported QB concussions each label set finds (its recall).

**Adding games.** "New" CONFIRMED same-game concussions where the QB had a dropback in that game join the primary set (d). PROBABLE and RETRACTED ones join only the sensitivity set (e). Retrospective reports, such as a player saying years later that he played concussed, never join (d).

**Practice injuries.** Practice and unknown-setting concussions are counted for recall but never added to any game-level set.
