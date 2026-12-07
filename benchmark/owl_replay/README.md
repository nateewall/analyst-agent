# Owl replay study

This folder tests a fast stand-in for Owl's Monte Carlo. Owl (owlplanner with the HiGHS solver) solves one deterministic retirement plan. A decision rule then replays that plan year by year on each market path, with no re-solve. The yardstick is Owl re-solving each path with perfect hindsight (the F03 truth).

The rule kept at the end is **V0, "shares with guardrails"** (rules revision 2026-12-06b). Each year it follows the plan's account shares, inside an income cap and a conversion ceiling. When it falls short of the need, it tops up in this order: taxable, then pre-tax, then HSA, then Roth (Roth last).

The study covers:

- single retirees (52 records);
- married couples with all money on one spouse (70 records over 9 specs);
- deaths at 85, as three survivor arms;
- six hand-built couples with money on both spouses.

## Results in brief

- **Singles:** V0 fails on 33.50% of paths, against 31.97% for Owl's yardstick. Rule-caused failures run at 1.27 per 100 paths.
- **Couples, money on one spouse:** 32.49% against 31.82%, with 0.45 rule-caused failures per 100 paths. On the same 32 households run both ways, couples have about half the singles' rate.
- **Couples, money on both spouses:** the six hand-built couples do worse, with 1.58 rule-caused failures per 100 paths.
- **Where the rule fails:** almost all rule-caused failures are small misses in the last plan year.
- **No refinement passes the adoption rule,** for couples or for singles. Keep V0 with Roth last.

Two variants were tested and reported but not adopted, because they break Roth last:

- **V6:** pre-tax last.
- **V7:** a cap-aware top-up.

Whether to give up Roth last is the owner's choice.

## Reading order

| File | What it is |
| --- | --- |
| `married/combined_picture.md` | Single and married results side by side: the summary to start with |
| `married/full_report.md` | The full married run: results by spec, survivor arms, two-holder couples, triggers, adoption and checks |
| `broad/report.md` | The single-retiree broad run of V0 and its ablations V1 to V5 |
| `broad/topup/report.md` | The top-up test: V0 against V6 (pre-tax last), V7 (cap-aware) and Owl |
| `married/pilot_report.md` | The married pilot on spec IV-1 |
| `married/design.md` | How couples are mapped onto Owl and the replay, with its review log |
| `scope.md` | The original scope of the replay simulator |
| `rules/report.md` | The first scoping of proportional rules (R1 to R7) that led to V0 |

## Layout

| Path | What it holds |
| --- | --- |
| `broad/rules/` | The single-person replay rule (`rules.py`, V0 to V7, counters), the cell runner and their checks |
| `broad/cases/`, `broad/run/` | The single-retiree catalog, case conversion and grid drivers |
| `broad/analysis/` | Table scripts (`run_all.sh` rebuilds `tables/` from the raw cells) and the final tables |
| `broad/topup/` | The top-up grid driver, analysis scripts and tables, checks and recount |
| `married/map/` | How Owl and the replay treat couples, the married specs and their draws |
| `married/cases/` | The married converter (`convert_married.py`), catalog and manifests |
| `married/rules/` | Tier 1 (`rules.py` with a holder branch and the VM/VS variants) and Tier 2 (`rules2.py`, `run_cell2.py`, per-spouse state) |
| `married/run/` | `grid_married.py` (pilot and full sets) and the chunk driver `run_full.sh` |
| `married/checks/` | Check scripts E1 to E11 and their outputs in `out/`, including `full_gate_review.json` |
| `married/analysis/`, `married/analysis_t2/` | Table scripts and tables: `tables/` (pilot) and `tables_full/` (full run, with `T2/` for two-holder couples) |
| `married/spot/` | An independent recount of the headline numbers from the raw cells (`spot_full.py`, `spot_full.out`) |
| `married/full_prep/`, `married/full_run/` | Pre-run feasibility and gate review, and the run's index patcher and code stamp |
| `rules/`, `rules_hsa/`, `tails/`, `verify_rules/`, `verify_tails/`, `scope/`, `map/`, `review_scope/` | Earlier scoping: candidate rules, HSA handling, tail and latency measures, and their checks |
| `workflows/` | The orchestration scripts that ran each stage with builder, auditor and verifier agents |

## Not in this folder

The following are left out for size. They can be rebuilt with the scripts here.

| Left out | Size | How to get it back |
| --- | --- | --- |
| Raw replay and truth cells (`broad/raw/`, `married/raw/`) | about 7 GB | Run the grid drivers. Owl truth cells take most of the time, about 8 hours for the married full grid on 4 cores |
| Older raw cells (`broad/archive/`) | 1.2 GB | Kept only for the pre-fix comparison in `broad/report.md` |
| Owl setup caches, parquet and pickle extracts (`data/`, `data_full/`, `setup_cache/`) | about 2.6 GB | Rebuilt by the case setup and by `analysis/extract.py` |
| Verifier working copies, backups and logs | about 1.3 GB | Not needed |
| `broad/analysis/tables/C_events_by_cell.csv` | 7.5 MB | `broad/analysis/run_all.sh` |

## Running it

- **Python environment:** Python 3.13 with this repo installed with the `owl` extra (`owlplanner==2026.11.19`).
- **Date:** pin it to 2026-12-06. The runners do this through FixedDate, and every cell records `date_pin`. Results change with Owl's notion of "today".
- **Paths:** many scripts and reports refer to the original working folder, `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/`. Paths inside reports are relative to it. To rerun as written, put this folder at that path or symlink it there.
- **CPU lock:** runs take a flock on `perf/cpu.lock` under that working folder, so that timings and parallel solves do not collide.
