from app import create_app


def test_health_ok():
    # Test client: asli server chalaye baghair request bhejta hai
    client = create_app().test_client()
    res = client.get("/api/health")

    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"
