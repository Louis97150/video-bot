import telebot
from telebot import types
import schedule
import time
import json
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

# --- CONFIGURATION ---
load_dotenv()  # lit .env (jamais commité)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

if not TOKEN:
    raise RuntimeError("Token manquant : crée un fichier .env avec TELEGRAM_BOT_TOKEN")

bot = telebot.TeleBot(TOKEN)

DATA_FILE = "gym_stats.json"

# --- INITIALISATION DES DONNEES ---
def init_data():
    if not os.path.exists(DATA_FILE):
        # On est en décembre 2026, objectif du mois : batch filmer/monter
        current_month = datetime.now().strftime("%Y-%m")
        initial_data = {
            "stock": {
                "filmee": 0,    # videos filmees
                "montee": 0,    # videos montees (prêtes à publier)
                "publiee": 0,   # videos publiees
            },
            "target_monthly_film": 12,   # 3/semaine x 4 semaines = 12 ce mois-ci
            "target_monthly_publish": 8,  # on publie plus tard, objectif doux
            "current_month": current_month,
            "weekly_batch": True,         # mode batch actif
            "last_reminder_date": None
        }
        save_data(initial_data)
    else:
        pass

def load_data():
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

# --- COMMANDS ---
@bot.message_handler(commands=['start'])
def send_welcome(message):
    if message.chat.id != ADMIN_ID:
        return
    data = load_data()
    month = data.get("current_month", "???")
    stock = data.get("stock", {})
    
    # Stats du mois en cours
    filmee = stock.get("filmee", 0)
    montee = stock.get("montee", 0)
    
    target = data.get("target_monthly_film", 12)
    pct = min(100, int((filmee / target) * 100)) if target > 0 else 0
    
    text = (f"🏋️ **LouisGymManager** — Mode BATCH activé\n\n"
            f"📅 Objectif CE MOIS ({month}) :\n"
            f"🎬 Filmer : {filmee}/{target} ({pct}%)\n"
            f"✂️ Monter : {montee} (prêtes à poster)\n"
            f"📤 Publier : {stock.get('publiee', 0)}\n\n"
            f"**Commandes :**\n"
            f"`/film` → +1 vidéo filmée\n"
            f"`/monte` → +1 vidéo montée\n"
            f"`/publie` → +1 vidéo publiée\n"
            f"`/stock` → statut complet\n"
            f"`/reset` → reset mois\n\n"
            f"💡 **Rappel :** batch 3x/semaine. Dimanche = gros tournage.")
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['film'])
def cmd_film(message):
    if message.chat.id != ADMIN_ID:
        return
    data = load_data()
    stock = data.get("stock", {"filmee": 0, "montee": 0, "publiee": 0})
    stock["filmee"] += 1
    save_data(data)
    
    month = data.get("current_month", "???")
    target = data.get("target_monthly_film", 12)
    filmee = stock["filmee"]
    pct = min(100, int((filmee / target) * 100)) if target > 0 else 0
    
    # Progress bar simple
    filled = min(10, int(pct / 10))
    bar = "█" * filled + "░" * (10 - filled)
    
    text = f"✅ **+1 filmé**\n\n📊 Ce mois ({month}) : {filmee}/{target}\n{bar} {pct}%\n\n" \
           f"Reste : {max(0, target - filmee)} vidéos à filmer.\n" \
           f"⏳ Objectif atteint → on passe au montage !"
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=['monte'])
def cmd_monte(message):
    if message.chat.id != ADMIN_ID:
        return
    data = load_data()
    stock = data.get("stock", {"filmee": 0, "montee": 0, "publiee": 0})
    
    if stock["filmee"] <= stock["montee"]:
        bot.send_message(message.chat.id, "⚠️ Tu n'as pas assez de vidéos filmées pour monter.")
        return
    
    stock["montee"] += 1
    save_data(data)
    
    montee = stock["montee"]
    text = f"✂️ **+1 montée**\n\n✅ Prêtes à publier : {montee}\n💡 Tape `/publie` quand tu les postes."
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=['publie'])
def cmd_publie(message):
    if message.chat.id != ADMIN_ID:
        return
    data = load_data()
    stock = data.get("stock", {"filmee": 0, "montee": 0, "publiee": 0})
    
    if stock["montee"] <= stock["publiee"]:
        bot.send_message(message.chat.id, "⚠️ Pas de vidéos prêtes à publier.")
        return
    
    stock["publiee"] += 1
    save_data(data)
    text = f"📤 **+1 publié**\n\nTotal ce mois : {stock['publiee']}\n🔥 Continue comme ça."
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=['stock'])
def cmd_stock(message):
    if message.chat.id != ADMIN_ID:
        return
    data = load_data()
    month = data.get("current_month", "???")
    stock = data.get("stock", {"filmee": 0, "montee": 0, "publiee": 0})
    target_film = data.get("target_monthly_film", 12)
    
    filmee = stock["filmee"]
    montee = stock["montee"]
    publiee = stock["publiee"]
    reste_film = max(0, target_film - filmee)
    
    # Barre de progression
    pct = min(100, int((filmee / target_film) * 100)) if target_film > 0 else 0
    filled = min(10, int(pct / 10))
    bar = "█" * filled + "░" * (10 - filled)
    
    text = (f"📊 **STATUT — {month}**\n\n"
            f"🎬 Filmées : {filmee}/{target_film}\n"
            f"{bar} {pct}%\n\n"
            f"✂️ Montées/prêtes : {montee}\n"
            f"📤 Publiées : {publiee}\n\n"
            f"⚠️ Reste à filmer : **{reste_film}** vidéos ce mois\n"
            f"💡 Objectif hebdo : ~3 vidéos filmées/semaine")
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['reset'])
def cmd_reset(message):
    if message.chat.id != ADMIN_ID:
        return
    init_data()  # Reset le fichier de données
    bot.send_message(message.chat.id, "🔄 Mois reset. On recommence à zéro.")

# --- REMINDER LOGIC ---
def weekly_reminder():
    """Rappel DOMANCHE soir — mode batch"""
    data = load_data()
    if not data.get("weekly_batch", False):
        return
    
    today_str = datetime.now().strftime("%Y-%m-%d")
    last_date = data.get("last_reminder_date", None)
    
    # On ne remind qu'une fois par jour max, et seulement si dimanche
    if today_str == last_date:
        return
    if datetime.now().weekday() != 6:  # 6 = dimanche
        return
    
    stock = data.get("stock", {"filmee": 0, "montee": 0, "publiee": 0})
    filmee = stock["filmee"]
    target = data.get("target_monthly_film", 12)
    reste = max(0, target - filmee)
    
    month = data.get("current_month", "???")
    pct = min(100, int((filmee / target) * 100)) if target > 0 else 0
    
    # Direct comme demandé — pas de pep talk
    text = (f"⏰ **REPRISE DOMANCHE**\n\n"
            f"📅 Mois en cours ({month}) : {pct}% atteint\n"
            f"🎬 Filmées : {filmee}/{target}\n"
            f"✂️ Montées : {stock['montee']}\n"
            f"📤 Publiées : {stock.get('publiee', 0)}\n\n")
    
    if reste > 3:
        text += f"⚠️ **Tu as du retard** — {reste} vidéos à filmer.\n"
        text += f"Mise de guerre ce dimanche : batch 4-5 vidéos minimum.\n"
        text += f"👉 Pas d'excuse. Tu filmes, je compte."
    else:
        text += f"✅ On est bon ce mois — juste {reste} restantes.\n"
        text += f"Dimanche : batch léger pour garder le rythme."
    
    bot.send_message(ADMIN_ID, text)
    
    # Sauvegarde qu'on a déjà remind aujourd'hui
    data["last_reminder_date"] = today_str
    save_data(data)

# --- SCHEDULE ---
def job():
    weekly_reminder()

schedule.every().day.at("21:30").do(job)

# --- MAIN ---
if __name__ == "__main__":
    init_data()
    
    print("=" * 50)
    print("🏋️ LouisGymManager - BOT ACTIF")
    print(f"📅 Mois en cours : {datetime.now().strftime('%Y-%m')}")
    print("🔔 Rappel dimanche 21h30")
    print("📱 Envoie `/start` au bot pour confirmer")
    print("=" * 50)
    
    # LANCEMENT EN BOUTON (écoute les messages entrants)
    try:
        print("⏳ Connexion à Telegram...")
        bot.polling(none_stop=True, interval=2)
    except KeyboardInterrupt:
        print("\n🛑 Bot arrêté.")
