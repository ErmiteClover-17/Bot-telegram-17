import os
import requests
import io
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, CommandHandler, filters
from gtts import gTTS

# On lit depuis Render, plus jamais en dur
TELEGRAM_TOKEN = os.environ.get("9011885047:AAGHYUdRftoPm4RslyHuGZ9nEPw-3uUcdxQ")
GROQ_API_KEY = os.environ.get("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")
WEBHOOK_URL = os.environ.get("WEBHOOK_URL")
PORT = int(os.environ.get("PORT", 10000))

historique = {}
todos = {}
memos = {}
persos = {}

PERSONNALITES = {
    "pro": "Tu es Ermite, secrétaire pro. Efficace",
    "amical": "Tu es Ermite, pote sympa. Chill, des blagues et des emojis.",
    "coach": "Tu es Ermite, coach motivant. Tu pousses à l'action.",
    "technique": "Tu es Ermite, dev senior. Réponses précises et avec du code.",
    "court": "Tu es Ermite. Réponds en 1 phrase max. Très sec.",
    "creatif": "Tu es Ermite, artiste. Idées folles, métaphores, style animé."
}

def get_personnalite(chat_id):
    mode = persos.get(chat_id, "pro")
    return PERSONNALITES.get(mode, PERSONNALITES["pro"])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    persos[chat_id] = "pro"
    if chat_id not in historique:
        historique[chat_id] = [{"role": "system", "content": get_personnalite(chat_id)}]
    await update.message.reply_text("Bienvenue chef 👊 Ermite Secrétaire V5.2 Multi-Cerveau. Tape /help")

async def aide(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texte = """
**Commandes Ermite:**
/start - Bienvenue
/help - Cette aide
/reset - Effacer mémoire
/resumer - Résumé en 5 points
/mail sujet - Génère un mail pro
/agenda tâche - Ajouter un todo
/trad langue texte - Traduction auto
/code demande - Générer/expliquer du code
/recherche question - Recherche web
/perso mode - Changer perso
/memo nom texte - Sauvegarder un mémo
/image prompt - Générer une image
/fichier - Analyse photo/fichier + texte
/vocal texte - Répond en vocal
/status - Je suis en ligne
"""
    await update.message.reply_text(texte)

async def image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = ' '.join(context.args)
    if not prompt: return await update.message.reply_text("Donne moi un prompt. Ex: /image un ermite au coucher de soleil")
    await update.message.reply_text("Je dessine ça chef... 🎨")
    try:
        url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(prompt)}?width=1024&height=1024&seed=-1"
        r = requests.get(url, timeout=90)
        await update.message.reply_photo(photo=io.BytesIO(r.content), caption=f"Voilà: {prompt}")
    except Exception as e:
        await update.message.reply_text(f"L'IA d'image a bugué. Erreur: {e}")

async def fichier(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if update.message.photo:
        await update.message.reply_text("Photo reçue. Analyse en cours...")
        description = ' '.join(context.args) or "Décris cette image en détail"
        prompt = [{"role": "system", "content": get_personnalite(chat_id)},
                  {"role": "user", "content": description}]
        answer = await appeler_groq(prompt)
        await update.message.reply_text(f"**Analyse:**\n{answer}")
    elif update.message.document:
        doc = await update.message.document.get_file()
        await doc.download_to_drive("temp.txt")
        with open("temp.txt", "r", encoding="utf-8", errors="ignore") as f:
            contenu = f.read()[:3000]
        prompt = [{"role": "system", "content": get_personnalite(chat_id)},
                  {"role": "user", "content": f"Résume ce fichier:\n{contenu}"}]
        answer = await appeler_groq(prompt)
        await update.message.reply_text(f"**Analyse fichier:**\n{answer}")
    else:
        await update.message.reply_text("Envoie moi une photo ou un fichier.txt")

async def resumer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id not in historique or len(historique[chat_id]) < 3:
        return await update.message.reply_text("Pas assez de conversation")
    prompt_resume = historique[chat_id] + [{"role": "user", "content": "Résume en 5 points clés."}]
    answer = await appeler_groq(prompt_resume)
    await update.message.reply_text(f"**Résumé:**\n{answer}")

async def mail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    sujet = ' '.join(context.args)
    prompt = [{"role": "system", "content": get_personnalite(chat_id)},
              {"role": "user", "content": f"Ecris un email professionnel sur: {sujet}"}]
    answer = await appeler_groq(prompt)
    await update.message.reply_text(f"**Brouillon Mail:**\n\n{answer}")

async def agenda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    tache = ' '.join(context.args)
    if not tache: return await update.message.reply_text("Donne moi une tâche")
    if chat_id not in todos: todos[chat_id] = []
    todos[chat_id].append(tache)
    liste = "\n".join([f"- {t}" for t in todos[chat_id]])
    await update.message.reply_text(f"Ajouté ✅\n\n**Agenda:**\n{liste}")

async def trad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2: return await update.message.reply_text("Usage: /trad anglais Bonjour")
    langue = context.args[0]
    texte = ' '.join(context.args[1:])
    prompt = [{"role": "user", "content": f"Traduis en {langue}: {texte}"}]
    answer = await appeler_groq(prompt)
    await update.message.reply_text(f"**Traduction {langue}:**\n{answer}")

async def code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    demande = ' '.join(context.args)
    prompt = [{"role": "system", "content": PERSONNALITES["technique"]},
              {"role": "user", "content": demande}]
    answer = await appeler_groq(prompt)
    await update.message.reply_text(f"```\n{answer}\n```")

async def recherche(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    question = ' '.join(context.args)
    try:
        r = requests.get(f"https://api.duckgo.com/?q={question}&format=json", timeout=10)
        res = r.json().get("AbstractText") or "Pas de résumé. Je réponds de tête."
        prompt = [{"role": "system", "content": get_personnalite(chat_id)},
                  {"role": "user", "content": f"Question: {question}. Info: {res}. Réponds."}]
        answer = await appeler_groq(prompt)
        await update.message.reply_text(f"**Résultat:**\n{answer}")
    except:
        await update.message.reply_text("Erreur recherche.")

async def perso(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    mode = context.args[0].lower() if context.args else ""
    if mode in PERSONNALITES:
        persos[chat_id] = mode
        if chat_id in historique:
            historique[chat_id][0] = {"role": "system", "content": get_personnalite(chat_id)}
        await update.message.reply_text(f"Personnalité: {mode} ✅")
    else:
        await update.message.reply_text(f"Modes: {', '.join(PERSONNALITES.keys())}")

async def memo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if len(context.args) < 2: return await update.message.reply_text("Usage: /memo nom texte")
    nom = context.args[0]
    texte = ' '.join(context.args[1:])
    if chat_id not in memos: memos[chat_id] = {}
    memos[chat_id][nom] = texte
    await update.message.reply_text(f"Mémo '{nom}' sauvegardé ✅")

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    historique[chat_id] = [{"role": "system", "content": get_personnalite(chat_id)}]
    if chat_id in todos: todos[chat_id] = []
    await update.message.reply_text("Mémoire effacée 😤")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Ermite en ligne 24/7 ✅")

async def vocal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texte = ' '.join(context.args)
    if not texte: return
    tts = gTTS(text=texte, lang='fr')
    audio_file = io.BytesIO()
    tts.write_to_fp(audio_file)
    audio_file.seek(0)
    await update.message.reply_voice(voice=audio_file)

async def appeler_groq(messages):
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
        json={"model": "llama-3.1-8b-instant", "messages": messages, "temperature": 0.7},
        timeout=60
    )
    return response.json()["choices"][0]["message"]["content"]

async def repondre(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_text = update.message.text
    user_nom = update.message.from_user.first_name
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")
    try:
        if chat_id not in historique:
            historique[chat_id] = [{"role": "system", "content": get_personnalite(chat_id)}]
        historique[chat_id].append({"role": "user", "content": f"{user_nom}: {user_text}"})
        answer = await appeler_groq(historique[chat_id])
        historique[chat_id].append({"role": "assistant", "content": answer})
        if len(historique[chat_id]) > 20:
            historique[chat_id] = [historique[chat_id][0]] + historique[chat_id][-19:]
        await update.message.reply_text(answer)
    except Exception as e:
        await update.message.reply_text(f"Erreur serveur 😤 {e}")

async def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", aide))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("image", image))
    app.add_handler(CommandHandler("fichier", fichier))
    app.add_handler(CommandHandler("resumer", resumer))
    app.add_handler(CommandHandler("mail", mail))
    app.add_handler(CommandHandler("agenda", agenda))
    app.add_handler(CommandHandler("trad", trad))
    app.add_handler(CommandHandler("code", code))
    app.add_handler(CommandHandler("recherche", recherche))
    app.add_handler(CommandHandler("perso", perso))
    app.add_handler(CommandHandler("memo", memo))
    app.add_handler(CommandHandler("vocal", vocal))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), repondre))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, fichier))
    
    print("Bot Ermite V5.2 démarré en webhook")
    await app.run_webhook(listen="0.0.0.0", port=PORT, webhook_url=WEBHOOK_URL)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())