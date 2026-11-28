import os
import logging
import subprocess
import sys
from queue import Empty
from pathlib import Path
from queue import Queue
from threading import Thread

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    ContextTypes,
    filters,
)

# ==================================================
# CONFIGURATION
# ==================================================

BOT_TOKEN = "8794770353:AAGGgHACiMCTkpMYUb-o9Zmy2L8qo35U76I"

# Your Telegram User ID
ALLOWED_USER_ID =  1756981954

# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# ==================================================
# PATHS
# ==================================================

BASE_DIR = Path(__file__).parent

QUEUE_DIR = BASE_DIR / "queue"
PLAYED_DIR = BASE_DIR / "played"

QUEUE_DIR.mkdir(exist_ok=True)
PLAYED_DIR.mkdir(exist_ok=True)

START_AUDIO = BASE_DIR / "start.mpeg"

# ==================================================
# AUDIO QUEUE
# ==================================================

audio_queue = Queue()

# ==================================================
# PLAY AUDIO
# ==================================================

def play_audio(file_path: str):

    VLC_PATH = r"C:\Program Files\VideoLAN\VLC\vlc.exe"

    try:

        logging.info("Playing intro audio")

        subprocess.run(
            [
                VLC_PATH,
                "--intf",
                "dummy",
                "--play-and-exit",
                str(START_AUDIO)
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        logging.info("Playing Telegram voice")

        subprocess.run(
            [
                VLC_PATH,
                "--intf",
                "dummy",
                "--play-and-exit",
                file_path
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        logging.info("Playback completed")

    except Exception as e:
        logging.error(f"Playback error: {e}")
# ==================================================
# AUDIO WORKER
# ==================================================

def audio_worker():

    while True:

        try:

            # Wait max 60 seconds for new audio
            file_path = audio_queue.get(timeout=60)

        except Empty:

            logging.info(
                "No pending audio. Exiting program."
            )

            os._exit(0)

        try:

            logging.info(
                f"Playing queued file: {file_path}"
            )

            play_audio(file_path)

            filename = os.path.basename(file_path)

            played_path = PLAYED_DIR / filename

            os.rename(file_path, played_path)

            # Auto delete after playback
            os.remove(played_path)

            logging.info(
                f"Deleted after playback: {filename}"
            )

        except Exception as e:

            logging.error(f"Worker error: {e}")

        finally:

            audio_queue.task_done()
# ==================================================
# HANDLE TELEGRAM VOICE MESSAGE
# ==================================================

async def handle_voice(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    try:

        if update.effective_user is None:
            return

        if update.message is None:
            return

        user_id = update.effective_user.id

        # SECURITY CHECK
        if user_id != ALLOWED_USER_ID:

            logging.warning(
                f"Unauthorized access attempt: {user_id}"
            )

            return

        voice = update.message.voice

        if voice is None:
            return

        logging.info("Voice message received")

        # DOWNLOAD TELEGRAM FILE
        telegram_file = await context.bot.get_file(
            voice.file_id
        )

        filename = f"{voice.file_unique_id}.ogg"

        save_path = QUEUE_DIR / filename

        await telegram_file.download_to_drive(
            custom_path=str(save_path)
        )

        logging.info(
            f"Downloaded: {filename}"
        )

        # ADD TO QUEUE
        audio_queue.put(str(save_path))

        logging.info("Added to queue")

    except Exception as e:
        logging.error(f"Handler error: {e}")

# ==================================================
# RESTORE PENDING QUEUE
# ==================================================

def load_existing_queue():

    files = sorted(QUEUE_DIR.glob("*"))

    for file in files:
        audio_queue.put(str(file))

    logging.info(
        f"Loaded {len(files)} pending files"
    )

# ==================================================
# MAIN
# ==================================================

def main():

    if not BOT_TOKEN:

        raise ValueError(
            "Bot token missing"
        )

    if not START_AUDIO.exists():

        raise FileNotFoundError(
            "start.mpeg not found in project folder"
        )

    # RESTORE OLD QUEUE
    load_existing_queue()

    # START AUDIO WORKER
    worker = Thread(
        target=audio_worker,
        daemon=True
    )

    worker.start()

    # TELEGRAM APP
    app = ApplicationBuilder().token(
        BOT_TOKEN
    ).build()

    # ONLY ACCEPT VOICE MESSAGES
    app.add_handler(
        MessageHandler(
            filters.VOICE,
            handle_voice
        )
    )

    logging.info(
        "Voice Reminder Bot Started Successfully"
    )

    # START BOT
    app.run_polling()

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()