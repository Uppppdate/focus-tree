from focus_tree.app import QUOTES


def test_quote_collection_has_forty_five_unique_lines() -> None:
    assert len(QUOTES) == 45
    assert len({quote.strip() for quote in QUOTES}) == 45
