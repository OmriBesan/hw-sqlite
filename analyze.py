from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).with_name("poll.db")
VALID_Q6_COLUMNS = frozenset(f"Q6_{i}" for i in range(1, 9))


def _pairwise_margin(cursor: sqlite3.Cursor, col1: str, col2: str) -> int:
    """Return net voter preference between two validated Q6 ranking columns.

    >>> conn = sqlite3.connect(":memory:")
    >>> _ = conn.execute("CREATE TABLE list_of_answers (Q6_1 REAL, Q6_2 REAL)")
    >>> _ = conn.executemany(
    ...     "INSERT INTO list_of_answers VALUES (?, ?)",
    ...     [(1.0, 2.0), (1.0, 3.0), (2.0, 2.0)],
    ... )
    >>> _pairwise_margin(conn.cursor(), "Q6_1", "Q6_2")
    2
    >>> conn.close()
    """
    if col1 not in VALID_Q6_COLUMNS or col2 not in VALID_Q6_COLUMNS:
        raise ValueError(f"Invalid Q6 column identifier: {col1!r}, {col2!r}")

    # Lower rank number (1) means stronger preference; ties and NULLs yield 0.
    cursor.execute(
        f'SELECT COALESCE(SUM('
        f'CASE WHEN "{col1}" < "{col2}" THEN 1 '
        f'WHEN "{col1}" > "{col2}" THEN -1 '
        f'ELSE 0 END), 0) '
        f"FROM list_of_answers"
    )
    return int(cursor.fetchone()[0])


def net_support_for_candidate1(candidate1: str, candidate2: str) -> int:
    """Return voters preferring candidate1 over candidate2 minus the reverse.

    >>> net_support_for_candidate1("בני גנץ", "יאיר לפיד")
    47
    >>> net_support_for_candidate1("יאיר לפיד", "בני גנץ")
    -47
    >>> net_support_for_candidate1("ניר ברקת", "נפתלי בנט")
    -45
    >>> net_support_for_candidate1("בני גנץ", "בני גנץ")
    0
    >>> net_support_for_candidate1("מועמד לא קיים", "יאיר לפיד")
    Traceback (most recent call last):
        ...
    ValueError: Unknown candidate: 'מועמד לא קיים'
    """
    db = sqlite3.connect(DB_PATH)
    try:
        cursor = db.cursor()
        cursor.execute(
            "SELECT Label, Variable FROM codes_for_questions "
            "WHERE Variable GLOB 'Q6_[1-8]' AND Label IN (?, ?)",
            (candidate1, candidate2),
        )
        mapping = dict(cursor.fetchall())
        if candidate1 not in mapping:
            raise ValueError(f"Unknown candidate: {candidate1!r}")
        if candidate2 not in mapping:
            raise ValueError(f"Unknown candidate: {candidate2!r}")

        return _pairwise_margin(cursor, mapping[candidate1], mapping[candidate2])
    finally:
        db.close()


def condorcet_winner() -> str:
    """Return the Condorcet winner across all Q6 options, or 'אין' if none exists.

    >>> condorcet_winner()
    'נפתלי בנט'
    >>> isinstance(condorcet_winner(), str)
    True
    """
    db = sqlite3.connect(DB_PATH)
    try:
        cursor = db.cursor()
        cursor.execute(
            "SELECT Label, Variable FROM codes_for_questions "
            "WHERE Variable GLOB 'Q6_[1-8]' ORDER BY Position"
        )
        candidates = cursor.fetchall()
        if len(candidates) < 2:
            return "אין"

        for candidate, col1 in candidates:
            if all(
                _pairwise_margin(cursor, col1, col2) > 0
                for other, col2 in candidates
                if other != candidate
            ):
                return str(candidate)
        return "אין"
    finally:
        db.close()


if __name__ == '__main__':
    import doctest
    print(doctest.testmod())

    # Use this code for testing via console input-output:
    # party = input()
    # if party == "condorcet_winner":
    #     print(condorcet_winner())
    # else:
    #     candidate1,candidate2 = party.split(",")
    #     print(net_support_for_candidate1(candidate1,candidate2))
