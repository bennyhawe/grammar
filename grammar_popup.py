import os
import sys
import time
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

is_popup_open = False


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
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    key = simpledialog.askstring(
        "Gemini API Key",
        "Masukkan Gemini API Key kamu dari Google AI Studio:",
        parent=root,
    )
    root.destroy()
    if key and key.strip():
        save_api_key(key)
        return key.strip()
    return None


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
    resp = requests.post(API_URL, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def capture_text():
    old_clip = pyperclip.paste()
    pyperclip.copy("")
    time.sleep(0.05)

    pyautogui.hotkey("ctrl", "c")
    time.sleep(0.12)
    text = pyperclip.paste().strip()
    selected_all = False

    if not text:
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.06)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.12)
        text = pyperclip.paste().strip()
        selected_all = True

    if not text:
        pyperclip.copy(old_clip)

    return text, selected_all, old_clip


def show_popup(original, corrected, selected_all, old_clip):
    global is_popup_open
    if is_popup_open:
        return
    is_popup_open = True

    root = tk.Tk()
    root.title("Grammar Fix")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg="#18181b")

    mx, my = pyautogui.position()
    win_w, win_h = 380, 190
    screen_w = root.winfo_screenwidth()
    x = max(10, min(mx - win_w // 2, screen_w - win_w - 10))
    y = max(10, my - win_h - 18)
    root.geometry(f"{win_w}x{win_h}+{x}+{y}")

    frame = tk.Frame(root, bg="#18181b", padx=14, pady=12, highlightbackground="#3f3f46", highlightthickness=1)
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
    text_box.focus_set()

    def close_popup():
        global is_popup_open
        is_popup_open = False
        pyperclip.copy(old_clip)
        root.destroy()

    def apply_fix(event=None):
        global is_popup_open
        final_text = text_box.get("1.0", "end").strip()
        is_popup_open = False
        root.destroy()
        time.sleep(0.15)
        pyperclip.copy(final_text)
        if selected_all:
            pyautogui.hotkey("ctrl", "a")
            time.sleep(0.05)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.15)
        pyperclip.copy(old_clip)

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

    root.bind("<Escape>", lambda e: close_popup())
    root.bind("<Return>", apply_fix)
    root.mainloop()


def show_error(msg):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    messagebox.showerror("Grammar Fix Error", msg, parent=root)
    root.destroy()


def handle_hotkey():
    if is_popup_open:
        return
    api_key = get_api_key()
    if not api_key:
        api_key = prompt_api_key()
        if not api_key:
            return

    text, selected_all, old_clip = capture_text()
    if not text:
        return

    try:
        corrected = fix_grammar(text, api_key)
    except Exception as e:
        show_error(f"Gagal memanggil Gemini API:\n{e}")
        pyperclip.copy(old_clip)
        return

    show_popup(text, corrected, selected_all, old_clip)


def trigger_thread():
    threading.Thread(target=handle_hotkey, daemon=True).start()


def main():
    api_key = get_api_key()
    if not api_key:
        api_key = prompt_api_key()
        if not api_key:
            return

    keyboard.add_hotkey(HOTKEY, trigger_thread, suppress=False)
    keyboard.wait()


if __name__ == "__main__":
    main()
