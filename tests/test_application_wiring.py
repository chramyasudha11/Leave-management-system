from app import create_app


def test_all_application_blueprints_are_registered():
    app = create_app({"TESTING": True})
    endpoints = {rule.endpoint for rule in app.url_map.iter_rules()}
    assert "auth.login" in endpoints
    assert "leaves.list_requests" in endpoints
    assert "approvals.approval_queue" in endpoints


def test_health_route_remains_available():
    app = create_app({"TESTING": True})
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}
