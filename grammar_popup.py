import os
import sys
import time
import queue
import logging
import threading
import tkinter as tk
from tkinter import simpledialog, messagebox
import requests
import pyperclip
import pyautogui
import keyboard

HOTKEY = "ctrl+alt+g"
MODEL = "gemini-3.5-flash-lite"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(BASE_DIR, "config.txt")
LOG_FILE = os.path.join(BASE_DIR, "debug.log")

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    encoding="utf-8",
)

ui_queue = queue.Queue()
is_busy = False
active_popup = None
root = None


def get_api_key():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            key = f.read().strip()
            if key:
                return key
    return None


def save_api_key(key):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        f.write(key.strip())


def prompt_api_key():
    key = simpledialog.askstring(
        "Gemini API Key",
        "Masukkan Gemini API Key kamu dari Google AI Studio:",
        parent=root,
    )
    if key and key.strip():
        save_api_key(key)
        logging.info("API key disimpan ke config.txt")
        return key.strip()
    return None


def release_modifiers():
    for key in ("alt", "left alt", "right alt", "ctrl", "left ctrl", "right ctrl", "shift"):
        try:
            keyboard.release(key)
        except Exception:
            pass
    time.sleep(0.2)


def fix_grammar(text, api_key):
    prompt = (
        "Fix the English grammar, spelling, and phrasing of the following chat message "
        "so it sounds natural, casual, and clear. "
        "Return ONLY the corrected message without quotes, explanations, or extra text.\n\n"
        f"{text}"
    )
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ]
    }
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    logging.info("Mengirim permintaan ke Gemini API (%s karakter)", len(text))
    resp = requests.post(API_URL, headers=headers, json=payload, timeout=15)
    logging.info("Status respons Gemini API: %s", resp.status_code)
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def capture_text():
    old_clip = pyperclip.paste()
    pyperclip.copy("")
    time.sleep(0.05)

    release_modifiers()

    pyautogui.hotkey("ctrl", "c")
    time.sleep(0.18)
    text = pyperclip.paste().strip()
    selected_all = False

    if not text:
        logging.info("Tidak ada teks yang diblok, mencoba ctrl+a lalu ctrl+c")
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.08)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.18)
        text = pyperclip.paste().strip()
        selected_all = True

    if not text:
        pyperclip.copy(old_clip)

    return text, selected_all, old_clip


def show_popup(original, corrected, selected_all, old_clip):
    global active_popup, is_busy

    if active_popup is not None:
        try:
            active_popup.destroy()
        except Exception:
            pass

    popup = tk.Toplevel(root)
    active_popup = popup
    popup.title("Grammar Fix")
    popup.overrideredirect(True)
    popup.attributes("-topmost", True)
    popup.configure(bg="#18181b")

    mx, my = pyautogui.position()
    win_w, win_h = 380, 195
    screen_w = root.winfo_screenwidth()
    x = max(10, min(mx - win_w // 2, screen_w - win_w - 10))
    y = max(10, my - win_h - 18)
    popup.geometry(f"{win_w}x{win_h}+{x}+{y}")

    frame = tk.Frame(
        popup,
        bg="#18181b",
        padx=14,
        pady=12,
        highlightbackground="#3f3f46",
        highlightthickness=1,
    )
    frame.pack(fill="both", expand=True)

    header = tk.Label(
        frame,
        text="Koreksi Grammar (Gemini)",
        font=("Segoe UI", 9, "bold"),
        fg="#a1a1aa",
        bg="#18181b",
        anchor="w",
    )
    header.pack(fill="x")

    text_box = tk.Text(
        frame,
        height=4,
        wrap="word",
        font=("Segoe UI", 10),
        bg="#27272a",
        fg="#fafafa",
        insertbackground="#fafafa",
        relief="flat",
        padx=8,
        pady=6,
    )
    text_box.insert("1.0", corrected)
    text_box.pack(fill="both", expand=True, pady=(6, 10))
    popup.lift()
    popup.focus_force()
    text_box.focus_set()

    def close_popup(event=None):
        global active_popup, is_busy
        logging.info("Popup dibatalkan oleh pengguna")
        try:
            popup.destroy()
        except Exception:
            pass
        active_popup = None
        is_busy = False
        pyperclip.copy(old_clip)

    def paste_worker(final_text):
        time.sleep(0.2)
        pyperclip.copy(final_text)
        if selected_all:
            pyautogui.hotkey("ctrl", "a")
            time.sleep(0.06)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.2)
        pyperclip.copy(old_clip)
        logging.info("Teks koreksi berhasil ditempel")

    def apply_fix(event=None):
        global active_popup, is_busy
        final_text = text_box.get("1.0", "end").strip()
        try:
            popup.destroy()
        except Exception:
            pass
        active_popup = None
        is_busy = False
        threading.Thread(target=paste_worker, args=(final_text,), daemon=True).start()
        return "break"

    btn_row = tk.Frame(frame, bg="#18181b")
    btn_row.pack(fill="x")

    cancel_btn = tk.Button(
        btn_row,
        text="Batal (Esc)",
        font=("Segoe UI", 9),
        bg="#27272a",
        fg="#e4e4e7",
        activebackground="#3f3f46",
        activeforeground="#ffffff",
        relief="flat",
        padx=10,
        pady=4,
        command=close_popup,
    )
    cancel_btn.pack(side="left")

    apply_btn = tk.Button(
        btn_row,
        text="Terapkan (Enter)",
        font=("Segoe UI", 9, "bold"),
        bg="#2563eb",
        fg="#ffffff",
        activebackground="#1d4ed8",
        activeforeground="#ffffff",
        relief="flat",
        padx=12,
        pady=4,
        command=apply_fix,
    )
    apply_btn.pack(side="right")

    popup.bind("<Escape>", close_popup)
    text_box.bind("<Escape>", close_popup)
    popup.bind("<Return>", apply_fix)
    text_box.bind("<Return>", apply_fix)
    logging.info("Popup ditampilkan di posisi (%s, %s)", x, y)


def handle_hotkey_worker():
    global is_busy
    logging.info("Hotkey
try:
        keyboard.add_hotkey(HOTKEY, on_hotkey, suppress=False)
        logging.info("Hotkey %s berhasil didaftarkan", HOTKEY)
    except Exception as e:
        logging.exception("Gagal mendaftarkan hotkey")
        messagebox.showerror("Grammar Fix Error", f"Gagal mendaftarkan hotkey:\n{e}", parent=root)
        return

    root.after(50, process_queue)
    root.mainloop()


if __name__ == "__main__":
    main()
