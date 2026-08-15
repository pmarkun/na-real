from app.services.extraction import citation_is_valid, normalize_text, page_texts


def test_normalize_text_joins_hyphenated_lines() -> None:
    assert normalize_text("atendi-\nmento   público") == "atendimento público"


def test_page_text_and_literal_citation() -> None:
    pages = page_texts("[PÁGINA 1]\nPrimeiro texto.\n\n[PÁGINA 2]\nAmpliar o SUS nacional.")
    assert pages == {1: "Primeiro texto.", 2: "Ampliar o SUS nacional."}
    assert citation_is_valid("Ampliar o SUS nacional.", 2, 2, pages)
    assert citation_is_valid("“Ampliar o SUS nacional”", 2, 2, pages)
    assert not citation_is_valid("Reduzir impostos.", 2, 2, pages)
