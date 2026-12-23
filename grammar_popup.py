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
        "Masukkan Gemini API Key dari Google AI Studio:",
        parent=root,
    )
    if key and key.strip():
        save_api_key(key)
        logging.info("API key tersimpan")
        return key.strip()
    return None


def release_modifiers():
    keys = ("alt", "left alt", "right alt", "ctrl", "left ctrl", "right ctrl", "shift")
    for k in keys:
        try:
            keyboard.release(k)
        except Exception:
            pass
    time.sleep(0.2)


def fix_grammar(text, api_key):
    prompt = (
        "If the following chat message is in Indonesian, translate it into natural, semi-formal English "
        "appropriate for chatting with coworkers (polite, clear, and professional yet friendly, not overly stiff). "
        "If it is already in English, fix the grammar and phrasing to sound natural, polite, and semi-formal for a workplace chat. "
        "Return ONLY the final English message without quotes or explanations.\n\n"
        + text
    )
    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    resp = requests.post(API_URL, headers=headers, json=payload, timeout=15)
    logging.info("Status Gemini API: %s", resp.status_code)
    resp.raise_for_status()
    return resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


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
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.08)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.18)
        text = pyperclip.paste().strip()
        selected_all = True

    if not text:
        pyperclip.copy(old_clip)

    return text, selected_all, old_clip


def show_popup(corrected, selected_all, old_clip):
    global active_popup, is_busy
    if active_popup is not None:
        try:
            active_popup.destroy()
        except Exception:
            pass

    popup = tk.Toplevel(root)
    active_popup = popup
    popup.overrideredirect(True)
    popup.attributes("-topmost", True)
    popup.configure(bg="#18181b")

    mx, my = pyautogui.position()
    w, h = 380, 190
    sw = root.winfo_screenwidth()
    x = max(10, min(mx - w // 2, sw - w - 10))
    y = max(10, my - h - 18)
    popup.geometry(f"{w}x{h}+{x}+{y}")

    frame = tk.Frame(
        popup,
        bg="#18181b",
        padx=12,
        pady=10,
        highlightbackground="#3f3f46",
        highlightthickness=1,
    )
    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="Koreksi Grammar (Gemini)",
        font=("Segoe UI", 9, "bold"),
        fg="#a1a1aa",
        bg="#18181b",
        anchor="w",
    ).pack(fill="x")

    box = tk.Text(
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
    box.insert("1.0", corrected)
    box.pack(fill="both", expand=True, pady=(6, 10))
    popup.lift()
    popup.focus_force()
    box.focus_set()

    def close_popup(event=None):
        global active_popup, is_busy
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
        logging.info("Teks ditempel")

    def apply_fix(event=None):
        global active_popup, is_busy
        final_text = box.get("1.0", "end").strip()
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

    tk.Button(
        btn_row,
        text="Batal (Esc)",
        font=("Segoe UI", 9),
        bg="#27272a",
        fg="#e4e4e7",
        relief="flat",
        padx=10,
        pady=4,
        command=close_popup,
    ).pack(side="left")

    tk.Button(
        btn_row,
        text="Terapkan (Enter)",
        font=("Segoe UI", 9, "bold"),
        bg="#2563eb",
        fg="#ffffff",
        relief="flat",
        padx=12,
        pady=4,
        command=apply_fix,
    ).pack(side="right")

    popup.bind("<Escape>", close_popup)
    box.bind("<Escape>", close_popup)
    popup.bind("<Return>", apply_fix)
    box.bind("<Return>", apply_fix)


def worker():
    global is_busy
    logging.info("Hotkey ditekan")
    api_key = get_api_key()
    if not api_key:
        is_busy = False
        ui_queue.put(("error", "API Key Gemini belum ada di config.txt"))
        return

    try:
        text, selected_all, old_clip = capture_text()
        logging.info("Teks tersalin: %s karakter", len(text))
    except Exception as e:
        logging.exception("Error copy teks")
        is_busy = False
        ui_queue.put(("error", str(e)))
        return

    if not text:
        logging.warning("Teks kosong")
        is_busy = False
        return

    try:
        corrected = fix_grammar(text, api_key)
    except Exception as e:
        logging.exception("Error Gemini API")
        pyperclip.copy(old_clip)
        is_busy = False
        ui_queue.put(("error", f"Gagal panggil Gemini API:\n{e}"))
        return

    ui_queue.put(("popup", (corrected, selected_all, old_clip)))


def on_hotkey():
    global is_busy
    if is_busy:
        return
    is_busy = True
    threading.Thread(target=worker, daemon=True).start()


def process_queue():
    try:
        while True:
            kind, data = ui_queue.get_nowait()
            if kind == "popup":
                show_popup(data[0], data[1], data[2])
            elif kind == "error":
                messagebox.showerror("Grammar Fix Error", data, parent=root)
    except queue.Empty:
        pass
    root.after(50, process_queue)


def main():
    global root
    logging.info("Mulai di %s", BASE_DIR)
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    if not get_api_key():
        if not prompt_api_key():
            return

    try:
        keyboard.add_hotkey(HOTKEY, on_hotkey, suppress=False)
        logging.info("Hotkey siap: %s", HOTKEY)
    except Exception as e:
        logging.exception("Error daftar hotkey")
        messagebox.showerror("Grammar Fix Error", str(e), parent=root)
        return

    root.after(50, process_queue)
    root.mainloop()


if __name__ == "__main__":
    main()
