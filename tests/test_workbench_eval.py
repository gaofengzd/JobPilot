from eval.workbench_eval import Usage, offline, ranks


def test_rank_ties_and_provenance():
    assert ranks([2, 1, 1, 3]) == [3, 1.5, 1.5, 4]
    result = offline()
    assert "synthetic" in result["ranking_source"]
    assert not result["skills"]["failures"]
    assert result["ranking"]["1.3"]["ndcg_at_3"] == 1
    assert result["ranking"]["1.3"]["spearman"] == 1
    assert result["ranking"]["1.1"]["ndcg_at_3"] < 1


def test_no_invented_price():
    usage = Usage()
    usage.records.append((100, 50))
    assert usage.report(None)["estimated_cost_cny"] is None
    assert usage.report([2, 4])["estimated_cost_cny"] == 0.0004
    usage.records.append((None, None))
    assert usage.report([2, 4])["estimated_cost_cny"] is None
