from integration.fusion import MatchEdge, build_clusters


def test_must_not_link_prevents_transitive_merge():
    records = ["a::1", "b::1", "c::1"]
    edges = [
        MatchEdge("a::1", "b::1", 0.99),
        MatchEdge("b::1", "c::1", 0.99),
        MatchEdge("a::1", "c::1", 0.0, must_not_link=True),
    ]
    clusters = build_clusters(records, edges, threshold=0.9)
    assert not any(set(cluster) == set(records) for cluster in clusters)


def test_same_source_records_do_not_enter_same_cluster_transitively():
    records = ["a::1", "b::1", "a::2"]
    edges = [MatchEdge("a::1", "b::1", 0.99), MatchEdge("b::1", "a::2", 0.99)]
    clusters = build_clusters(records, edges, threshold=0.9, record_sources={"a::1": "a", "b::1": "b", "a::2": "a"})
    assert not any({"a::1", "a::2"}.issubset(cluster) for cluster in map(set, clusters))
