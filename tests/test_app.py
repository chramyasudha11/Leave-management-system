from app import create_app


def test_home_page_renders():
    app = create_app({"TESTING": True})
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert b"Leave management, made simple" in response.data


def test_health_endpoint():
    app = create_app({"TESTING": True})
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}

def test_static_stylesheet_is_served():
    app = create_app({"TESTING": True})
    response = app.test_client().get("/static/css/style.css")
    assert response.status_code == 200
    assert b"body" in response.data
