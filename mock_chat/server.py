"""A local stand-in for a chat platform's incoming webhook (Teams/Slack-
style). Stores every card it receives so a local run or a test can inspect
what was actually sent.

Run directly for local development: python -m mock_chat.server
"""

from flask import Flask, jsonify, request


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["RECEIVED"] = []

    @app.post("/webhook")
    def webhook():
        payload = request.get_json(force=True)
        app.config["RECEIVED"].append(payload)
        return jsonify({"ok": True})

    @app.get("/received")
    def received():
        return jsonify(app.config["RECEIVED"])

    return app


if __name__ == "__main__":
    create_app().run(port=8100)
