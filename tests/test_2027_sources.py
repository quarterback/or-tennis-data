"""Exercise the same 2027 inputs through ratings, committee and seeding."""
from collections import Counter, defaultdict
from pathlib import Path

import pytest

import build_committee_data as committee
import build_seeding_packet as packets
import generate_site as rankings
import merge_entered_data as merge
from conference import matchbook_teams, publication_links
from scripts.seed_reporting_db import plan
from season_duals import load_year
from statewide_inputs import read_batches
from test_merge_entered_data import scraped_meet, write_bundle, write_school

ROOT = Path(__file__).resolve().parents[1]
GIRLS = {v["name"]: k for k, v in matchbook_teams(2027)["Girls"].items()}
LINK = publication_links(2027)["Girls"]


def test_pilot_changes_entry_only():
    closed = plan(2027)
    pilot = plan(2027, ["6A-2"])
    assert len(closed) == 256 and not any(t[-1] for t in closed)
    assert [t[:-1] for t in closed] == [t[:-1] for t in pilot]
    assert any(t[-1] for t in pilot)
    assert all(t[-1] == t[4].startswith("6A-2 ") for t in pilot)
    assert GIRLS["Powder Valley"] not in LINK
    assert all(500_000_000 <= t[1] < 600_000_000 for t in pilot)


def batch_file(root, rows):
    path = root / "batches/2027/results.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((ROOT / "batches/template.csv").read_text().strip() + "\n" + rows)
    return path


def mixed_season(root, dual):
    c, r, e, v, p, b = (GIRLS[n] for n in (
        "Catlin Gabel", "Riverdale", "Oregon Episcopal", "Valley Catholic",
        "Powder Valley", "Baker"))
    dual.update(home=dict(school_id=c, name="Catlin Gabel"),
                away=dict(school_id=r, name="Riverdale"), conference=False)
    write_bundle(root, 2027, [dual])
    feed = defaultdict(list)
    for i, (home, away) in enumerate(((r, c), (c, e), (v, c), (e, r), (r, v))):
        m = scraped_meet(i + 1, f"2027-04-{14+i}", LINK[home], LINK[away], 6, 2)
        feed[LINK[home]].append(m)
        feed[LINK[away]].append(m)
    for sid, results in feed.items():
        write_school(root, 2027, sid, 2, results)
    batch_file(root, (
        f"1,2027-04-14,Girls,varsity,{c},{r},0,8,yes,,,\n"
        f"2,2027-04-15,Girls,varsity,{e},{c},8,0,,,,\n"
        f"3,2027-04-19,Girls,varsity,{e},{v},5,3,yes,WWWW,WLLL,\n"
        f"4,2027-04-19,Girls,varsity,{p},{b},3,5,,,,\n"
        f"5,2027-04-19,Girls,jv,{p},{b},5,3,,,,\n"))
    return c, r, e, v, p, b


def test_mixed_statewide_season(tmp_path, monkeypatch, full_card_dual):
    for variable, folder in (("DATA_DIR", "data"), ("JV_DATA_DIR", "data_jv"),
                             ("BUNDLE_DIR", "entered"), ("BATCH_DIR", "batches")):
        monkeypatch.setattr(merge, variable, str(tmp_path / folder))
    monkeypatch.setattr(packets, "DATA_DIR", merge.DATA_DIR)
    c, r, e, v, p, b = mixed_season(tmp_path, full_card_dual)
    stats = merge.merge_year(2027)
    assert stats["batch_added"] == 3 and stats["batch_skipped"] == 2
    assert merge.merge_year(2027)["files_written"] == 0
    original = merge.load_bundle(2027)[0]
    assert original["schools"]["winners"][0]["id"] == c
    duals = load_year(2027, data_dir=merge.DATA_DIR)
    assert Counter(d["source"] for d in duals) == {"entered": 1, "imported": 4, "batch": 2}
    coach = next(d for d in duals if d["source"] == "entered")
    assert coach["winner_id"] == LINK[c]
    assert coach["meet"]["conference"] is False
    assert load_year(2027, data_dir=merge.JV_DATA_DIR)[0]["winner_id"] == p
    entries = rankings.build_rankings(merge.DATA_DIR, ROOT / "master_school_list.csv")[0]
    teams = {t["school_id"]: t for t in entries}
    assert set(teams) == {LINK[c], LINK[r], LINK[e], LINK[v], p, LINK[b]}
    assert teams[LINK[c]]["record"] == "2-1-0"
    assert teams[LINK[c]]["league_record"] == "1-1-0"
    assert teams[p]["record"] == "0-1-0"
    for sid in (c, r, e, v):
        assert teams[LINK[sid]]["rank"] and teams[LINK[sid]]["power_index"] > 0
    board = committee.build(2027, "4A/3A/2A/1A", "Girls", entries, duals, {})
    results = [r for t in board["teams"] for r in t["results"]]
    assert Counter(r["source"] for r in results) == {"entered": 2, "imported": 8, "batch": 4}
    assert all(r["sets"] is None for r in results if r["source"] == "batch")
    assert len(packets.load_duals(2027, 2, {LINK[x] for x in (c, r, e, v)})) == 5
    assert "5</b> league duals" in packets.build_league(2027, teams[LINK[c]]["league"], 2, entries)


def test_reject_batch_before_merge(tmp_path):
    row = f'1,2027-03-25,Girls,varsity,{GIRLS["Baker"]},{GIRLS["Powder Valley"]},6,2,,WWLL,WWLL,\n'
    batch_file(tmp_path, row)
    with pytest.raises(ValueError, match="results.csv:2:.*disagree"):
        read_batches(2027, tmp_path / "batches")
    batch_file(tmp_path, row.replace("WWLL", "WWWL") * 2)
    with pytest.raises(ValueError, match="duplicate"):
        read_batches(2027, tmp_path / "batches")


def test_unconfirmed_results_are_not_published(tmp_path, monkeypatch, full_card_dual):
    from export_entered_meets import EXPORTED_STATUSES
    assert EXPORTED_STATUSES == ("confirmed",)
    monkeypatch.setattr(merge, "BUNDLE_DIR", str(tmp_path / "entered"))
    for status in ("draft", "reported", "returned", "void"):
        write_bundle(tmp_path, 2027, [dict(full_card_dual, status=status)])
        assert merge.load_bundle(2027) == []
