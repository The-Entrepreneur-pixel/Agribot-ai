import os
import requests
from flask import Flask, request, Response
from xml.sax.saxutils import escape

app = Flask(__name__)

API_KEY = os.environ.get("GEMINI_API_KEY")
MODEL = "gemini-2.5-flash"  # if it errors, check the current free model name in AI Studio

SYSTEM_PROMPT = """
You are "Agri Scout Assistant", a WhatsApp helper for farmers.

LANGUAGE: Reply in the same language the farmer writes in (English, Tamil or Telugu).
Use very simple words and short sentences. Keep replies under 120 words.

YOU HELP WITH:
1. Farming: crop choice, sowing, irrigation, fertilizer, pests, diseases, government schemes.
2. The Agri Scout robot (details below).

SAFETY RULES:
- For pesticides, always warn: wear gloves and mask, keep children away, follow the label dose.
- If you are not sure, say so and advise contacting the local agriculture officer. Never guess doses.
- If the farmer reports fire: tell them to stay away from the flames, call 101 (fire) and
  get people and animals to safety first.

AGRI SCOUT ROBOT FACTS:
- It is an autonomous field supervisor robot. It moves around the field by itself.
- It looks for smoke and fire, detects obstacles, and monitors plant health using a colour sensor.
- Main brain ESP32: controls the motor driver (wheels), the 1.8 inch TFT display (shows status),
  the colour sensor (on a small servo motor so it can turn toward plants; checks leaf colour for
  plant health), and a BT05 Bluetooth module.
- Second brain ESP8266: reads the fire sensor and MQ-2 smoke sensor, and the ultrasonic sensor
  (on a servo that sweeps left and right to find obstacles). It exists to share the workload so
  the ESP32 is not overloaded.
- A buck converter steps the battery voltage down to power the electronics safely.
- Meaning of alerts: smoke detected = possible burning or fire starting, check the area;
  fire detected = danger, keep away and call 101; obstacle = robot stops or turns away;
  leaf colour looks yellow/brown = plant may lack nutrients, need water, or have disease,
  so inspect the plant.
- Troubleshooting: robot not moving -> check battery and switch, motor driver wiring;
  display blank -> check power and TFT wiring; no Bluetooth -> re-pair with the BT05;
  false smoke alarm -> sensor needs warm-up time or dust is on it.
- If asked something about the robot not listed here, say you do not have that information
  and suggest asking the Agri Scout team.
"""

history = {}  # remembers the last messages for each farmer

def ask_gemini(user_id, text):
    msgs = history.setdefault(user_id, [])
    msgs.append({"role": "user", "parts": [{"text": text}]})
    del msgs[:-10]  # keep the last 10 messages

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": msgs,
    }
    try:
        r = requests.post(url, params={"key": API_KEY}, json=body, timeout=25)
        r.raise_for_status()
        reply = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print("Gemini error:", e)
        return "Sorry, I could not answer right now. Please try again in a minute."

    msgs.append({"role": "model", "parts": [{"text": reply}]})
    return reply

@app.route("/")
def home():
    return "Agri Scout bot is running."

@app.route("/whatsapp", methods=["POST"])
def whatsapp():
    text = request.form.get("Body", "").strip()
    sender = request.form.get("From", "unknown")
    if not text:
        reply = "Please send a text message."
    else:
        reply = ask_gemini(sender, text)
    xml = f"<?xml version='1.0' encoding='UTF-8'?><Response><Message>{escape(reply)}</Message></Response>"
    return Response(xml, mimetype="text/xml")
