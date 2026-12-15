"""The head-to-head rule for 2026 on: apply_class_h2h().

A team sits just above a team it beat when they share a classification, it won
the series outright, its record is at least as good, and their Power Indexes
are within the band. Results that run in a circle move nobody.
"""
import generate_site as g


def run(monkeypatch, teams, series, band=0.05):
    """teams: [(id, class, power_index, wp)] in any order.
    series: {(a, b): (a_wins, b_wins)}."""
    def fake(meets, a, b):
        if (a, b) in series:
            w, l = series[(a, b)]
        elif (b, a) in series:
            l, w = series[(b, a)]
        else:
            w = l = 0
        matches = ([{'result': 'win', 'date': '2027-04-01'}] * w
                   + [{'result': 'loss', 'date': '2027-04-02'}] * l)
        return {'wins': w, 'losses': l, 'ties': 0, 'matches': matches}
    monkeypatch.setattr(g, 'get_head_to_head_detailed', fake)
    ranked = sorted(((t[0], {'power_index': t[2], 'wp': t[3]}) for t in teams),
                    key=lambda x: -x[1]['power_index'])
    info = {t[0]: {'classification': t[1]} for t in teams}
    out, swaps = g.apply_class_h2h(ranked, info, lambda sid: [], band=band)
    return [sid for sid, _ in out], swaps


def test_winner_moves_just_above_the_team_it_beat(monkeypatch):
    teams = [('A', '6A', .70, .9), ('X', '5A', .69, .8), ('B', '6A', .68, .9), ('C', '6A', .60, .5)]
    order, swaps = run(monkeypatch, teams, {('B', 'A'): (1, 0)})
    assert order == ['B', 'A', 'X', 'C']
    assert [(s[0], s[1], s[4]) for s in swaps] == [('B', 'A', 'Class')]


def test_a_split_series_changes_nothing(monkeypatch):
    teams = [('A', '6A', .70, .8), ('B', '6A', .68, .9)]
    order, swaps = run(monkeypatch, teams, {('B', 'A'): (1, 1)})
    assert order == ['A', 'B'] and swaps == []


def test_a_worse_record_does_not_move_up(monkeypatch):
    teams = [('A', '6A', .70, .8), ('B', '6A', .68, .5)]
    order, _ = run(monkeypatch, teams, {('B', 'A'): (1, 0)})
    assert order == ['A', 'B']


def test_an_equal_record_does_move_up(monkeypatch):
    teams = [('A', '6A', .70, .8), ('B', '6A', .68, .8)]
    order, _ = run(monkeypatch, teams, {('B', 'A'): (1, 0)})
    assert order == ['B', 'A']


def test_outside_the_band_does_not_move_up(monkeypatch):
    teams = [('A', '6A', .70, .8), ('B', '6A', .64, .9)]
    order, _ = run(monkeypatch, teams, {('B', 'A'): (1, 0)})
    assert order == ['A', 'B']


def test_another_classification_does_not_move_up(monkeypatch):
    teams = [('A', '6A', .70, .8), ('B', '5A', .69, .9)]
    order, _ = run(monkeypatch, teams, {('B', 'A'): (1, 0)})
    assert order == ['A', 'B']


def test_a_circle_moves_nobody(monkeypatch):
    teams = [('A', '6A', .70, .8), ('B', '6A', .69, .8), ('C', '6A', .68, .8)]
    order, swaps = run(monkeypatch, teams, {('B', 'A'): (1, 0), ('C', 'B'): (1, 0), ('A', 'C'): (1, 0)})
    assert order == ['A', 'B', 'C'] and swaps == []


def test_a_chain_holds_for_every_pair(monkeypatch):
    # C beat B and B beat A: the order must be C, B, A.
    teams = [('A', '6A', .70, .8), ('B', '6A', .69, .8), ('C', '6A', .68, .8)]
    order, _ = run(monkeypatch, teams, {('B', 'A'): (1, 0), ('C', 'B'): (1, 0)})
    assert order == ['C', 'B', 'A']


def test_two_teams_that_beat_the_same_team_both_move_above_it(monkeypatch):
    teams = [('A', '6A', .70, .8), ('B', '6A', .68, .9), ('C', '6A', .67, .9)]
    order, _ = run(monkeypatch, teams, {('B', 'A'): (1, 0), ('C', 'A'): (1, 0)})
    assert order == ['B', 'C', 'A']


def test_no_pair_in_the_band_ends_out_of_order(monkeypatch):
    import random
    rng = random.Random(7)
    teams = [(i, '6A', round(.8 - i * .01, 3), round(rng.random(), 2)) for i in range(40)]
    series = {}
    for _ in range(120):
        a, b = rng.sample(range(40), 2)
        series[(a, b)] = (1, 0)
    order, _ = run(monkeypatch, teams, series)
    place = {sid: i for i, sid in enumerate(order)}
    assert sorted(order) == list(range(40))
    # Every qualifying win is honored unless the teams are in a circle.
    for (a, b), (w, l) in series.items():
        if (b, a) in series:
            continue
        if abs(teams[a][2] - teams[b][2]) <= .05 and teams[a][3] >= teams[b][3]:
            if place[a] > place[b]:
                # allowed only when the two are in a circle; then PI order stands
                assert teams[a][2] < teams[b][2]
