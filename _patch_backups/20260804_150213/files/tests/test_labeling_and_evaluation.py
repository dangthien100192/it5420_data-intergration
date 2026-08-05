import pytest

from integration.evaluation import classification_metrics
from integration.labeling import parse_label


def test_label_parser():
    assert parse_label("MATCH") == 1
    assert parse_label("NON_MATCH") == 0
    assert parse_label("UNCERTAIN") is None
    with pytest.raises(ValueError):
        parse_label("maybe")


def test_classification_metrics():
    result = classification_metrics([(1, 1), (1, 0), (0, 0), (0, 1)])
    assert result["accuracy"] == 0.5
    assert result["precision"] == 0.5
    assert result["recall"] == 0.5
