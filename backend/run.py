import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Sirf loopback pe bind (security rule), debug off
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=False)
