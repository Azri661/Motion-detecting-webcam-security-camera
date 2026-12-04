import requests

BOT_TOKEN = "8346979002:AAGj1jWbeQKDYLMGBZxCnbMdXGfkWHVzNDk"
CHAT_ID = 8340867718

url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

r = requests.post(
    url,
    data={"chat_id": CHAT_ID, "text": "✅ Telegram test from VS Code"},
    timeout=15
)

print(r.status_code)
print(r.json())