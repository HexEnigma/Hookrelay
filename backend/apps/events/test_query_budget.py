import pytest


@pytest.mark.django_db
def test_endpoints_use_a_fixed_number_of_queries_however_many_events_exist(
    auth_client, make_project, make_endpoint, make_event, django_assert_max_num_queries
):
    client = auth_client()
    project = make_project(owner=client.user)
    endpoint = make_endpoint(project)
    events = [make_event(endpoint) for _ in range(30)]
    base = '/api/v1/projects/%s/' % project.id
    with django_assert_max_num_queries(5):
        assert client.get(base + 'events/?limit=25').status_code == 200
    with django_assert_max_num_queries(5):
        assert client.get('/api/v1/events/%s/' % events[0].id).status_code == 200
    with django_assert_max_num_queries(7):
        assert client.get(base + 'dashboard/summary/').status_code == 200
    with django_assert_max_num_queries(6):
        assert client.get(base + 'dashboard/timeseries/?range=24h').status_code == 200
    with django_assert_max_num_queries(4):
        assert client.get('/api/v1/projects/').status_code == 200
