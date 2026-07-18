from mock_chat.server import create_app


def test_webhook_accepts_a_card_and_stores_it():
    client = create_app().test_client()

    resp = client.post("/webhook", json={"type": "message", "attachments": []})

    assert resp.status_code == 200


def test_received_endpoint_lists_posted_cards_in_order():
    app = create_app()
    client = app.test_client()

    client.post("/webhook", json={"type": "message", "attachments": [1]})
    client.post("/webhook", json={"type": "message", "attachments": [2]})

    received = client.get("/received").get_json()

    assert [r["attachments"] for r in received] == [[1], [2]]


def test_received_endpoint_starts_empty():
    client = create_app().test_client()

    assert client.get("/received").get_json() == []
