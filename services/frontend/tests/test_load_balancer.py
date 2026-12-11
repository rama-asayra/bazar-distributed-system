import pytest
from concurrent.futures import ThreadPoolExecutor
from app.clients.load_balancer import RoundRobinLoadBalancer

def test_round_robin_distribution():
    balancer = RoundRobinLoadBalancer(
        ["http://catalog-1:5001", "http://catalog-2:5001"]
    )
    assert balancer.next_url() == "http://catalog-1:5001"
    assert balancer.next_url() == "http://catalog-2:5001"
    assert balancer.next_url() == "http://catalog-1:5001"
    assert balancer.next_url() == "http://catalog-2:5001"


def test_single_replica():
    balancer = RoundRobinLoadBalancer(
        ["http://catalog-1:5001"]
    )
    for _ in range(10):
        assert balancer.next_url() == "http://catalog-1:5001"


def test_empty_replica_list():
    with pytest.raises(ValueError):
        RoundRobinLoadBalancer([])


def test_concurrent_requests():
    balancer = RoundRobinLoadBalancer(
        ["http://catalog-1:5001", "http://catalog-2:5001"]
    )