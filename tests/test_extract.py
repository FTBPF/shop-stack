import datetime as dt
import pytest

from shop_stack import extraction as ext


def test_get_date_parameters():
    params = ext.get_date_parameters(
        dt.datetime(2025, 1, 1),
        dt.datetime(2025, 2, 1),
    )

    assert params[0].name == "start_date"
    assert params[1].name == "end_date"

    assert params[0].value == dt.datetime(2025, 1, 1)
    assert params[1].value == dt.datetime(2025, 2, 1)


class FakeJob:
    # Simula um BigQuery job que processa 1 GB.
    total_bytes_processed = 1_000_000_000


class FakeClient:
    # Simula o cliente BigQuery: cada query devolve um FakeJob.    
    def query(self, sql, job_config):
        return FakeJob()


def test_estimate_queries_cost():
    total = ext.estimate_queries_cost(
        FakeClient(),
        "SELECT * FROM users",
        [],
    )

    assert total == 1_000_000_000


def test_extract_refuses_when_over_max_gb(monkeypatch):
    with pytest.raises(ValueError):
        ext.extract(
            client=FakeClient(),
            start_date=dt.datetime(2025, 1, 1), 
            end_date=dt.datetime(2025, 2, 1), 
            dry_run=False, 
            max_gb=4.0
            )
