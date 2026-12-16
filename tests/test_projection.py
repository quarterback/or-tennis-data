"""Projected rank blends last season in, and never touches the real ranking."""
import generate_site as gs


def row(year, sid, pi, wins=0, losses=0, rank=1):
    return {'year': year, 'gender': 'Girls', 'school_id': sid, 'power_index': pi,
            'wins': wins, 'losses': losses, 'ties': 0, 'rank': rank}


def test_last_season_leads_early_and_fades():
    # Last season: team 1 well above team 2.
    last = [row(2026, 1, 0.8), row(2026, 2, 0.4)]
    # This season after one dual each, team 2 is slightly ahead.
    early = [row(2027, 1, 0.55, wins=0, losses=1, rank=2), row(2027, 2, 0.6, wins=1, rank=1)]
    gs.attach_projection(early, prior_rows=last)
    proj = {r['school_id']: r for r in early}
    assert proj[1]['proj_rank'] == 1, 'one dual should not outweigh last season'
    # Power rank and Power Index are untouched.
    assert proj[2]['rank'] == 1 and proj[2]['power_index'] == 0.6

    # After twenty duals this season decides.
    late = [row(2027, 1, 0.55, wins=10, losses=10, rank=2), row(2027, 2, 0.6, wins=14, losses=6, rank=1)]
    gs.attach_projection(late, prior_rows=last)
    assert {r['school_id']: r['proj_rank'] for r in late} == {2: 1, 1: 2}


def test_no_prior_season_uses_this_season_alone():
    rows = [row(2027, 9, 0.5, wins=1)]
    gs.attach_projection(rows, prior_rows=[])
    assert rows[0]['proj_index'] == 0.5
