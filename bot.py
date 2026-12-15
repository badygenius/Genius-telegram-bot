import os
import requests
from flask import Flask

app = Flask(__name__)

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]
AD_LINK = os.environ["AD_LINK"]

@app.route("/")
def home():
    return "Genius Graphic Bot is running!"

@app.route("/post")
def post_ad():
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    data = {
        "chat_id": CHANNEL,
        "text": "📢 Habari! Tembelea hapa:",
        "reply_markup": {
            "inline_keyboard": [[
                {"text": "BONYEZA HAPA", "url": AD_LINK}
            ]]
        }
    }

    response = requests.post(url, json=data)
    return response.text

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
