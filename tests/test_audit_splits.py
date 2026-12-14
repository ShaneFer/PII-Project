from scripts.audit_splits import compare, signature


def test_template_similarity_and_normalized_overlap():
    def record(name):
        return signature({"source_text": name + " called our office today.",
                          "privacy_mask": [{"start": 0, "end": len(name)}]})

    result = compare([record("Alex")], [record("ALEX"), record("Jo")])
    assert result["normalized_matches"] == 1
    assert result["masked_matches"] == result["jaccard_at_least_0_8"] == 2


def test_jaccard_threshold_is_inclusive_and_short_rows_are_excluded():
    result = compare([("a", "a", set(range(5)))], [
        ("b", "b", set(range(4))), ("c", "c", set(range(3))), ("d", "d", set())])
    assert result["eligible_for_five_grams"] == 2
    assert result["jaccard_at_least_0_8"] == 1
