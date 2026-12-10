from flask import Flask, render_template
from flask_socketio import SocketIO

app = Flask(__name__)
app.config["SECRET_KEY"] = "long-nardi-secret-key"

socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="eventlet"
)


@app.route("/")
def index():
    return render_template("index.html")


@socketio.on("connect")
def on_connect():
    print("Player connected")


@socketio.on("disconnect")
def on_disconnect():
    print("Player disconnected")


if __name__ == "__main__":
    socketio.run(
        app,
        host="0.0.0.0",
        port=10000,
        debug=False
    )
