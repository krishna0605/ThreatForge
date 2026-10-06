"""The dashboard needs an account. Its numbers are tested in test_scan_search.py."""


def test_an_account_is_needed(client):
    assert client.get('/api/dashboard/overview').status_code == 401
