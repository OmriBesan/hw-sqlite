import pytest
from analyze import condorcet_winner, net_support_for_candidate1
from testcases import parse_testcases

testcases = parse_testcases("testcases.txt")

def run_testcase(party:str):
    if party == "condorcet_winner":
        return f"{condorcet_winner()}"
    else:
        candidate1,candidate2 = party.split(",")
        return f"{net_support_for_candidate1(candidate1,candidate2)}"


@pytest.mark.parametrize("testcase", testcases, ids=[testcase["name"] for testcase in testcases])
def test_cases(testcase):
    actual_output = run_testcase(testcase["input"])
    assert actual_output == testcase["output"], f"Expected {testcase['output']}, got {actual_output}"


def test_new_cases():
    import sqlite3
    import tempfile
    from pathlib import Path
    from unittest.mock import patch

    import analyze

    # 1. Reversal anti-symmetry and return types
    margin_gantz_lapid = net_support_for_candidate1("בני גנץ", "יאיר לפיד")
    margin_lapid_gantz = net_support_for_candidate1("יאיר לפיד", "בני גנץ")
    assert type(margin_gantz_lapid) is int
    assert margin_gantz_lapid == 47
    assert margin_lapid_gantz == -47
    assert margin_gantz_lapid == -margin_lapid_gantz

    # 2. Self-comparison returns zero
    assert net_support_for_candidate1("בנימין נתניהו", "בנימין נתניהו") == 0
    assert net_support_for_candidate1("נפתלי בנט", "נפתלי בנט") == 0

    # 3. Unknown candidate handling
    with pytest.raises(ValueError):
        net_support_for_candidate1("מועמד לא קיים", "יאיר לפיד")
    with pytest.raises(ValueError):
        net_support_for_candidate1("בני גנץ", "מועמד לא קיים")

    # 4. Pair containing tied ranking in poll.db (row #70 ties Lapid and Sa'ar at 3.0)
    assert net_support_for_candidate1("יאיר לפיד", "גדעון סער") == -54
    assert net_support_for_candidate1("גדעון סער", "יאיר לפיד") == 54

    # 5. Condorcet winner and return type
    winner = condorcet_winner()
    assert isinstance(winner, str)
    assert winner == "נפתלי בנט"

    # 6. Synthetic Condorcet cycle and explicit ties without modifying poll.db
    with tempfile.TemporaryDirectory() as tmpdir:
        cycle_db = Path(tmpdir) / "cycle.db"
        conn = sqlite3.connect(cycle_db)
        try:
            conn.execute(
                "CREATE TABLE codes_for_questions (Variable TEXT, Position REAL, Label TEXT)"
            )
            conn.executemany(
                "INSERT INTO codes_for_questions VALUES (?, ?, ?)",
                [("Q6_1", 1.0, "A"), ("Q6_2", 2.0, "B"), ("Q6_3", 3.0, "C")],
            )
            conn.execute(
                "CREATE TABLE list_of_answers (Q6_1 REAL, Q6_2 REAL, Q6_3 REAL)"
            )
            # 3-way Condorcet cycle + a 3-way tie row (2.0, 2.0, 2.0) that contributes 0
            conn.executemany(
                "INSERT INTO list_of_answers VALUES (?, ?, ?)",
                [
                    (1.0, 2.0, 3.0),
                    (3.0, 1.0, 2.0),
                    (2.0, 3.0, 1.0),
                    (2.0, 2.0, 2.0),
                ],
            )
            conn.commit()
        finally:
            conn.close()

        with patch.object(analyze, "DB_PATH", cycle_db):
            assert net_support_for_candidate1("A", "B") == 1
            assert net_support_for_candidate1("B", "C") == 1
            assert net_support_for_candidate1("C", "A") == 1
            assert condorcet_winner() == "אין"
