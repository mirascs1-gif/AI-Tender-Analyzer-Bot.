import telebot
import pdfplumber
import os
from groq import Groq
from flask import Flask
from threading import Thread

# ================= НАСТРОЙКИ =================
TOKEN = os.environ.get("BOT_TOKEN")
GROQ_KEY = os.environ.get("GROQ_API_KEY")

client = Groq(api_key=GROQ_KEY)
bot = telebot.TeleBot(TOKEN)
# =============================================

# Веб-сервер для UptimeRobot
app = Flask('')
@app.route('/')
def home(): return "Бот работает!"

def run():
    # Render сам назначит порт через переменную окружения PORT
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run)
    t.start()

client = Groq(api_key=GROQ_KEY)
bot = telebot.TeleBot(TOKEN)

def extract_with_llama(text):
    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": (
                    "Ты техписатель. Сформируй ТЗ без воды по пунктам: "
                    "1. КРАТКИЕ ДАННЫЕ ЛОТА (№, Наименование, Кол-во, Цена, Срок, Место, Стандарты). "
                    "2. ТЕХНИЧЕСКАЯ СПЕЦИФИКАЦИЯ (ТЗ) детально по пунктам: Материал, Функции, Допуски, "
                    "Качество (ГОСТы), Эксплуатация (Гарантия). Исключи вводные слова."
                )},
                {"role": "user", "content": f"Текст техспецификации: {text[:15000]}"}
            ],
            temperature=0.0,
        )
        return completion.choices[0].message.content
    except Exception as e:
        return f"Ошибка ИИ: {e}"

@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(message.chat.id, "Привет! Бот на Render работает 24/7. Присылай PDF.")

@bot.message_handler(content_types=['document'])
def handle_pdf(message):
    status = bot.send_message(message.chat.id, "⌛ Анализирую документ...")
    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded = bot.download_file(file_info.file_path)
        with open("temp.pdf", "wb") as f: f.write(downloaded)
        
        full_text = ""
        with pdfplumber.open("temp.pdf") as pdf:
            for page in pdf.pages: full_text += (page.extract_text() or "") + "\n"
        os.remove("temp.pdf")

        result = extract_with_llama(full_text)
        clean_result = result.replace("_", " ").replace("*", "")

        if len(clean_result) > 4000:
            for i in range(0, len(clean_result), 4000):
                bot.send_message(message.chat.id, clean_result[i:i+4000])
        else:
            bot.send_message(message.chat.id, f"✅ ГОТОВО:\n\n{clean_result}")
        bot.delete_message(message.chat.id, status.message_id)
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка: {str(e)}")

if __name__ == "__main__":
    keep_alive()
    print("Бот запущен!")
    bot.polling(none_stop=True)