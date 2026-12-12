"""Trivia Quiz App

Uses Tkinter for the interface and the Open Trivia Database (OpenTDB) API
for questions. Install dependencies with: python -m pip install requests pillow
"""

import html
import math
import random
import re
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from urllib.parse import unquote
from io import BytesIO

import requests

try:
    from PIL import Image, ImageTk
except ImportError:  # The quiz still works without Pillow; question pictures are skipped.
    Image = None
    ImageTk = None

API_BASE = "https://opentdb.com"
QUESTION_ENDPOINT = f"{API_BASE}/api.php"
CATEGORY_ENDPOINT = f"{API_BASE}/api_category.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

# Theme colours
BG = "#101522"
PANEL = "#1a2233"
PANEL_LIGHT = "#222d42"
ACCENT = "#7c6cff"
ACCENT_HOVER = "#9589ff"
TEXT = "#f4f6ff"
MUTED = "#aab3c5"
GREEN = "#27ae80"
RED = "#e15b64"
SKY = "#8fcdf2"
SKY_LIGHT = "#dff3ff"
SKY_MID = "#b9e3fa"
INK = "#18334a"


class RoundedPanel(tk.Frame):
    """A frame with a rounded Canvas background and a normal content frame."""
    def __init__(self, parent, *, fill=PANEL, radius=22, padding=16, **kwargs):
        super().__init__(parent, bg=parent.cget("bg"), bd=0, highlightthickness=0, **kwargs)
        self.fill = fill
        self.radius = radius
        self.padding = padding
        self.background_canvas = tk.Canvas(
            self, bg=parent.cget("bg"), highlightthickness=0, bd=0
        )
        self.background_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.content = tk.Frame(self, bg=fill, bd=0, highlightthickness=0)
        self.content.place(x=padding, y=padding, relwidth=1, relheight=1,
                           width=-2*padding, height=-2*padding)
        self.bind("<Configure>", self._draw_background)

    def _draw_background(self, _event=None):
        self.background_canvas.delete("panel")
        width = max(1, self.winfo_width())
        height = max(1, self.winfo_height())
        r = min(self.radius, width // 2, height // 2)
        points = [r, 0, width-r, 0, width, 0, width, r,
                  width, height-r, width, height, width-r, height,
                  r, height, 0, height, 0, height-r, 0, r, 0, 0]
        self.background_canvas.create_polygon(
            points, smooth=True, splinesteps=24, fill=self.fill,
            outline=self.fill, tags="panel"
        )


class TriviaApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Trivia Challenge")
        self.geometry("900x700")
        self.minsize(560, 560)
        self.configure(bg=BG)

        self.categories = {"Any Topic": None}
        self.questions = []
        self.question_index = 0
        self.score = 0
        self.selected_answer = None
        self.answer_buttons = []
        self.loading = False
        self.auto_advance_id = None
        self.auto_advance_remaining = 5.0
        self.auto_advance_duration = 5.0
        self.question_image_token = 0
        self.current_photo = None
        self.image_cache = {}
        self.animation_after_ids = []
        self.rain_labels = []

        self._configure_styles()
        self.option_add("*TCombobox*Listbox.background", SKY_LIGHT)
        self.option_add("*TCombobox*Listbox.foreground", INK)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT_HOVER)
        self.option_add("*TCombobox*Listbox.selectForeground", "white")
        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.show_home()
        self.load_categories()

    def _configure_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Trivia.TCombobox",
            fieldbackground=SKY_MID,
            background=SKY_MID,
            foreground=INK,
            arrowcolor=INK,
            bordercolor=SKY_MID,
            lightcolor=SKY_MID,
            darkcolor=SKY_MID,
            padding=10,
        )
        style.map(
            "Trivia.TCombobox",
            fieldbackground=[("readonly", SKY_MID)],
            foreground=[("readonly", INK)],
            selectbackground=[("readonly", SKY_MID)],
            selectforeground=[("readonly", INK)],
        )

    def clear_screen(self):
        self._cancel_auto_advance()
        for after_id in self.animation_after_ids:
            try:
                self.after_cancel(after_id)
            except tk.TclError:
                pass
        self.animation_after_ids.clear()
        for label in self.rain_labels:
            try:
                label.destroy()
            except tk.TclError:
                pass
        self.rain_labels.clear()
        for widget in self.container.winfo_children():
            widget.destroy()
        self.current_photo = None

    def _cancel_auto_advance(self):
        if self.auto_advance_id is not None:
            try:
                self.after_cancel(self.auto_advance_id)
            except tk.TclError:
                pass
            self.auto_advance_id = None

    def make_button(self, parent, text, command, *, bg=ACCENT, fg="white", state="normal"):
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=ACCENT_HOVER if bg == ACCENT else PANEL_LIGHT,
            activeforeground="white",
            disabledforeground="#778197",
            relief="flat",
            bd=0,
            font=("Segoe UI", 11, "bold"),
            padx=18,
            pady=12,
            cursor="hand2" if state == "normal" else "arrow",
            state=state,
        )
        return button

    def load_categories(self):
        """Load the available topic list in the background."""
        def worker():
            try:
                response = requests.get(CATEGORY_ENDPOINT, timeout=12)
                response.raise_for_status()
                category_data = response.json().get("trivia_categories", [])
                loaded = {"Any Topic": None}
                for category in category_data:
                    loaded[category["name"]] = category["id"]
                self.after(0, lambda: self._categories_loaded(loaded))
            except (requests.RequestException, ValueError, KeyError):
                # The app can still work with Any Topic if categories cannot load.
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _categories_loaded(self, loaded):
        self.categories = loaded
        if hasattr(self, "topic_combo") and self.topic_combo.winfo_exists():
            self.topic_combo["values"] = list(self.categories.keys())
            self.topic_var.set("Any Topic")

    def show_home(self):
        self.clear_screen()

        # Full-window sky background.
        sky = tk.Canvas(self.container, bg=SKY, highlightthickness=0, bd=0)
        sky.pack(fill="both", expand=True)

        # The decoration canvas is a foreground layer inside the sky frame.
        # Clouds and balloons therefore appear over the light-blue sky, while
        # the heading and dark settings card (created below) remain in front.
        outer = tk.Frame(self.container, bg=SKY)
        outer.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.88, relheight=0.94)

        balloon_layer = tk.Canvas(outer, bg=SKY, highlightthickness=0, bd=0)
        balloon_layer.place(x=0, y=0, relwidth=1, relheight=1)
        self.balloon_items = []
        self._home_sky_canvas = balloon_layer
        self._home_decor_size = None
        balloon_layer.bind("<Configure>", self._draw_home_decorations)
        balloon_layer.after_idle(lambda: self._draw_home_decorations())

        heading = tk.Frame(outer, bg=SKY)
        heading.pack(fill="x", pady=(8, 12))
        tk.Label(heading, text="TRIVIA CHALLENGE", bg=SKY, fg="#24577a",
                 font=("Segoe UI", 12, "bold")).pack(pady=(0, 3))
        tk.Label(heading, text="A little quiz in the clouds", bg=SKY, fg=INK,
                 font=("Segoe UI", 25, "bold")).pack()
        tk.Label(heading, text="Choose your settings, then see how high your score can fly.",
                 bg=SKY, fg="#315c78", font=("Segoe UI", 9)).pack(pady=(4, 0))

        # Restore the dark-blue rounded box as the main settings backdrop.
        card = RoundedPanel(outer, fill=PANEL, radius=28, padding=22)
        card.pack(fill="both", expand=True, padx=70, pady=(0, 8))
        form = card.content

        label_style = {"bg": PANEL, "fg": TEXT, "font": ("Segoe UI", 10, "bold")}
        tk.Label(form, text="Choose your topic", **label_style).pack(anchor="w")
        self.topic_var = tk.StringVar(value="Any Topic")
        self.topic_combo = ttk.Combobox(
            form, textvariable=self.topic_var, values=list(self.categories.keys()),
            state="readonly", style="Trivia.TCombobox", font=("Segoe UI", 10)
        )
        self.topic_combo.pack(fill="x", pady=(5, 10), ipady=1)

        tk.Label(form, text="Choose difficulty", **label_style).pack(anchor="w")
        self.difficulty_var = tk.StringVar(value="Any Difficulty")
        difficulty_combo = ttk.Combobox(
            form, textvariable=self.difficulty_var,
            values=["Any Difficulty", "Easy", "Medium", "Hard"],
            state="readonly", style="Trivia.TCombobox", font=("Segoe UI", 10)
        )
        difficulty_combo.pack(fill="x", pady=(5, 10), ipady=1)

        tk.Label(form, text="Number of questions", **label_style).pack(anchor="w")
        self.amount_var = tk.StringVar(value="10")
        amount_combo = ttk.Combobox(
            form, textvariable=self.amount_var,
            values=["5", "10", "15", "20", "25", "30", "40", "50"],
            state="readonly", style="Trivia.TCombobox", font=("Segoe UI", 10)
        )
        amount_combo.pack(fill="x", pady=(5, 13), ipady=1)

        self.start_button = tk.Button(
            form, text="START QUIZ", command=self.start_quiz,
            bg=ACCENT, fg="white", activebackground=ACCENT_HOVER,
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI", 11, "bold"), padx=18, pady=10, cursor="hand2"
        )
        self.start_button.pack(fill="x")
        self.status_label = tk.Label(
            form, text="Questions are loaded from Open Trivia Database.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 8)
        )
        self.status_label.pack(pady=(8, 0))

        tk.Label(outer, text="Question source: Open Trivia Database · CC BY-SA 4.0",
                 bg=SKY, fg="#315c78", font=("Segoe UI", 8)).pack(pady=(0, 2))

        # The heading and settings card were created after the balloon canvas,
        # so Tkinter naturally stacks them in front of the decorations.
        self.home_sky_canvas = balloon_layer
        self._animate_home_sky(balloon_layer, 0)

    def _draw_home_decorations(self, _event=None):
        """Draw clouds and twenty varied balloons in the side gutters."""
        canvas = getattr(self, "_home_sky_canvas", None)
        if canvas is None or not canvas.winfo_exists():
            return
        width = max(canvas.winfo_width(), 560)
        height = max(canvas.winfo_height(), 560)
        if self._home_decor_size == (width, height):
            return
        self._home_decor_size = (width, height)
        canvas.delete("all")
        self.balloon_items = []

        # Clouds share this foreground decoration layer, so they are no
        # longer hidden underneath the opaque light-blue background frame.
        cloud_groups = [
            (width * 0.18, 48, 0.72),
            (width * 0.82, 58, 0.82),
            (width * 0.50, 28, 0.52),
            (width * 0.12, height - 28, 0.55),
            (width * 0.88, height - 24, 0.60),
        ]
        for cx, cy, scale in cloud_groups:
            for ox, oy, rx, ry in [(-25, 7, 27, 14), (0, -5, 34, 20),
                                   (28, 7, 27, 14), (2, 13, 45, 12)]:
                canvas.create_oval(cx+(ox-rx)*scale, cy+(oy-ry)*scale,
                                   cx+(ox+rx)*scale, cy+(oy+ry)*scale,
                                   fill="#eaf8ff", outline="", tags="cloud")

        colours = ["#ff6878", "#ffd166", "#8b79ff", "#42c9a5",
                   "#ff9f5a", "#f47ac0", "#54a8ff", "#f4a7c8",
                   "#a4d65e", "#ff8c42"]
        # Ten balloons on each side. Their bodies sit close to the card edge,
        # so the card can cover only a small part of a balloon (never most of it).
        top_y = 132
        bottom_y = height - 115
        for side in ("left", "right"):
            for i in range(10):
                fraction = i / 9
                y = top_y + (bottom_y - top_y) * fraction
                size = [12, 17, 14, 21, 16, 23, 13, 19, 15, 22][i]
                # Card begins 70px from either edge. Keep balloon centres
                # outside that edge, with only a modest overlap at the largest size.
                if side == "left":
                    x = 38 + (i % 3) * 13
                else:
                    x = width - 38 - (i % 3) * 13
                colour = colours[(i + (0 if side == "left" else 4)) % len(colours)]
                tag = f"balloon_{side}_{i}"
                amplitude = random.uniform(7.0, 13.0)
                phase = random.uniform(0, math.tau)
                # A smooth, loose string curves gently before reaching the
                # bottom of the decoration area.
                string_start = y + size * 1.45
                mid_y = (string_start + height) / 2
                curve = random.choice([-1, 1]) * random.uniform(10, 22)
                canvas.create_line(
                    x, string_start,
                    x + curve, string_start + (mid_y-string_start)*0.42,
                    x - curve*0.65, mid_y,
                    x + curve*0.45, mid_y + (height-mid_y)*0.55,
                    x, height + 3,
                    smooth=True, splinesteps=18, fill="#527b98", width=1.2,
                    tags=(tag,)
                )
                canvas.create_oval(x-size, y-size*1.45, x+size, y+size*1.25,
                                   fill=colour, outline="#ffffff", width=1.5,
                                   tags=(tag,))
                canvas.create_polygon(x-size*0.28, y+size*1.18,
                                      x+size*0.28, y+size*1.18,
                                      x, y+size*1.55, fill=colour,
                                      outline=colour, tags=(tag,))
                canvas.create_oval(x-size*0.48, y-size*1.08,
                                   x-size*0.10, y-size*0.68,
                                   fill="#ffffff", outline="",
                                   stipple="gray50", tags=(tag,))
                self.balloon_items.append((tag, amplitude, phase, 0.0, 0.0))

    def _animate_home_sky(self, canvas, frame):
        if not canvas.winfo_exists():
            return
        try:
            # Use a sine wave rather than reversing direction abruptly. Each
            # balloon has its own phase and speed, giving a relaxed wind-sway.
            for index, (tag, amplitude, phase, old_dx, old_dy) in enumerate(self.balloon_items):
                angle = frame * 0.045 + phase
                target_dx = math.sin(angle) * amplitude
                target_dy = math.sin(angle * 0.55) * 1.4
                canvas.move(tag, target_dx - old_dx, target_dy - old_dy)
                self.balloon_items[index] = (tag, amplitude, phase, target_dx, target_dy)
            self.after(45, lambda: self._animate_home_sky(canvas, frame + 1))
        except tk.TclError:
            return

    def start_quiz(self):
        if self.loading:
            return
        topic = self.topic_var.get()
        difficulty = self.difficulty_var.get()
        amount = int(self.amount_var.get())
        category_id = self.categories.get(topic)

        params = {"amount": amount, "type": "multiple", "encode": "url3986"}
        if category_id is not None:
            params["category"] = category_id
        if difficulty != "Any Difficulty":
            params["difficulty"] = difficulty.lower()

        self.loading = True
        self.start_button.configure(state="disabled", text="LOADING QUESTIONS...")
        self.status_label.configure(text="Connecting to the trivia API...", fg=ACCENT_HOVER)

        def worker():
            try:
                response = requests.get(QUESTION_ENDPOINT, params=params, timeout=20)
                if response.status_code == 429:
                    raise RuntimeError("The trivia service is receiving requests too quickly. Please wait a few seconds and try again.")
                response.raise_for_status()
                payload = response.json()
                code = payload.get("response_code", -1)
                if code == 1:
                    raise RuntimeError("There aren't enough questions for that topic and difficulty. Try another combination or choose fewer questions.")
                if code == 2:
                    raise RuntimeError("The quiz settings were not accepted by the API. Please try again.")
                if code == 5:
                    raise RuntimeError("The API rate limit was reached. Please wait at least five seconds before trying again.")
                if code != 0 or not payload.get("results"):
                    raise RuntimeError("The API did not return any questions. Please try again.")
                results = []
                for item in payload["results"]:
                    question = unquote(item["question"])
                    correct = unquote(item["correct_answer"])
                    answers = [unquote(answer) for answer in item["incorrect_answers"]]
                    answers.append(correct)
                    random.shuffle(answers)
                    results.append({
                        "question": question,
                        "correct": correct,
                        "answers": answers,
                        "category": item.get("category", ""),
                        "difficulty": item.get("difficulty", ""),
                    })
                self.after(0, lambda: self._quiz_loaded(results))
            except (requests.RequestException, ValueError, KeyError, RuntimeError) as error:
                self.after(0, lambda message=str(error): self._quiz_failed(message))

        threading.Thread(target=worker, daemon=True).start()

    def _quiz_failed(self, message):
        self.loading = False
        if hasattr(self, "start_button") and self.start_button.winfo_exists():
            self.start_button.configure(state="normal", text="START QUIZ")
            self.status_label.configure(text="Could not load the quiz.", fg=RED)
        messagebox.showerror("Unable to start quiz", message)

    def _quiz_loaded(self, questions):
        self.loading = False
        # Every Easy question gets an image attempt. Exactly about half of the
        # Medium questions get one; Hard questions remain text-only.
        medium_indexes = [i for i, q in enumerate(questions) if q.get("difficulty") == "medium"]
        random.shuffle(medium_indexes)
        medium_image_indexes = set(medium_indexes[: (len(medium_indexes) + 1) // 2])
        for i, question in enumerate(questions):
            level = question.get("difficulty", "").lower()
            question["show_image"] = (level == "easy" or
                                      (level == "medium" and i in medium_image_indexes))
        self.questions = questions
        self.question_index = 0
        self.score = 0
        self.selected_answer = None
        self.show_quiz()

    def show_quiz(self):
        self.clear_screen()
        page = tk.Frame(self.container, bg=BG, padx=20, pady=12)
        page.pack(fill="both", expand=True)

        top = tk.Frame(page, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="TRIVIA CHALLENGE", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 10, "bold")).pack(side="left")
        self.progress_label = tk.Label(top, text="", bg=BG, fg=MUTED,
                                        font=("Segoe UI", 10, "bold"))
        self.progress_label.pack(side="right")

        self.progress_canvas = tk.Canvas(page, height=7, bg=PANEL_LIGHT,
                                         highlightthickness=0)
        self.progress_canvas.pack(fill="x", pady=(4, 10))

        # Keep the answer/next control dock fixed at the bottom. The question
        # card uses the remaining space, so the circular button stays visible
        # even when the window is made shorter or narrower.
        bottom = tk.Frame(page, bg=BG)
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        self.score_label = tk.Label(bottom, text="Score: 0", bg=BG, fg=MUTED,
                                    font=("Segoe UI", 10, "bold"))
        self.score_label.pack(side="left", anchor="center")

        self.next_control = tk.Frame(bottom, bg=BG)
        self.next_control.pack(side="right", padx=(8, 0))
        self.next_canvas = tk.Canvas(
            self.next_control, width=78, height=78, bg=BG,
            highlightthickness=0, cursor="arrow"
        )
        self.next_canvas.pack()
        self.next_canvas.bind("<Button-1>", lambda _event: self.next_question())
        self.next_caption = tk.Label(
            self.next_control, text="NEXT", bg=BG, fg=MUTED,
            font=("Segoe UI", 8, "bold")
        )
        self.next_caption.pack(pady=(0, 1))
        self._draw_next_timer(0.0, enabled=False)

        self.question_card = RoundedPanel(page, fill=PANEL, radius=24, padding=16)
        self.question_card.pack(fill="both", expand=True)
        card_content = self.question_card.content

        self.category_label = tk.Label(card_content, text="", bg=PANEL,
                                       fg=ACCENT_HOVER, font=("Segoe UI", 9, "bold"))
        self.category_label.pack(anchor="w")

        self.image_frame = tk.Frame(card_content, bg=PANEL, height=165)
        self.image_frame.pack_propagate(False)
        self.image_label = tk.Label(
            self.image_frame, text="", bg=PANEL, fg=MUTED,
            font=("Segoe UI", 9), compound="top"
        )
        self.image_label.pack(expand=True, fill="both")
        self.image_credit_label = tk.Label(
            self.image_frame, text="", bg=PANEL, fg=MUTED,
            font=("Segoe UI", 7), wraplength=650
        )
        self.image_credit_label.pack(side="bottom", pady=(1, 0))

        self.question_label = tk.Label(
            card_content, text="", bg=PANEL, fg=TEXT,
            font=("Segoe UI", 16, "bold"), wraplength=760,
            justify="left", anchor="w"
        )
        self.question_label.pack(fill="x", pady=(10, 12))
        card_content.bind(
            "<Configure>",
            lambda event: self.question_label.configure(wraplength=max(260, event.width - 42))
        )

        self.answers_frame = tk.Frame(card_content, bg=PANEL)
        self.answers_frame.pack(fill="x")
        feedback_row = tk.Frame(card_content, bg=PANEL)
        feedback_row.pack(anchor="w", fill="x", pady=(8, 0))
        self.feedback_icon = tk.Label(
            feedback_row, text="", bg=PANEL, fg=MUTED,
            font=("Segoe UI Symbol", 21, "bold")
        )
        self.feedback_icon.pack(side="left", padx=(0, 8))
        self.feedback_label = tk.Label(
            feedback_row, text="", bg=PANEL, fg=MUTED,
            font=("Segoe UI", 9, "bold"), justify="left", wraplength=650
        )
        self.feedback_label.pack(side="left", fill="x", expand=True)
        self.display_question()

    def _draw_next_timer(self, fraction, enabled=True, seconds=None):
        """Draw a round next button with a countdown ring."""
        if not hasattr(self, "next_canvas") or not self.next_canvas.winfo_exists():
            return
        canvas = self.next_canvas
        canvas.delete("all")
        cx = cy = 39
        radius = 31
        canvas.create_oval(
            cx-radius, cy-radius, cx+radius, cy+radius,
            fill=PANEL_LIGHT if enabled else PANEL,
            outline="#39445c", width=2
        )
        if enabled:
            canvas.create_arc(
                cx-radius, cy-radius, cx+radius, cy+radius,
                start=90, extent=-360 * max(0.0, min(1.0, fraction)),
                style="arc", outline=ACCENT_HOVER, width=5
            )
            label = str(max(0, int(seconds + 0.999))) if seconds is not None else "➜"
            canvas.create_text(cx, cy, text=label, fill=TEXT,
                               font=("Segoe UI", 16, "bold"))
            canvas.configure(cursor="hand2")
            self.next_caption.configure(fg=TEXT)
        else:
            canvas.create_text(cx, cy, text="➜", fill="#68738a",
                               font=("Segoe UI", 18, "bold"))
            canvas.configure(cursor="arrow")
            self.next_caption.configure(fg=MUTED)

    def display_question(self):
        self._cancel_auto_advance()
        self.question_image_token += 1
        image_token = self.question_image_token
        item = self.questions[self.question_index]
        total = len(self.questions)
        self.progress_label.configure(text=f"QUESTION {self.question_index + 1} OF {total}")
        self.progress_canvas.delete("all")
        self.update_idletasks()
        width = max(self.progress_canvas.winfo_width(), 200)
        self.progress_canvas.create_rectangle(0, 0, width, 7, fill=PANEL_LIGHT, outline="")
        self.progress_canvas.create_rectangle(
            0, 0, width * (self.question_index / total), 7,
            fill=ACCENT, outline=""
        )
        self.category_label.configure(
            text=f"{html.unescape(item['category'])}  ·  {item['difficulty'].upper()}"
        )
        self.question_label.configure(text=html.unescape(item["question"]))
        self.image_frame.pack_forget()
        self.image_label.configure(image="", text="")
        self.image_credit_label.configure(text="")
        self.current_photo = None
        self.feedback_icon.configure(text="", fg=MUTED)
        self.feedback_label.configure(text="Choose an answer.", fg=MUTED)
        self.score_label.configure(text=f"Score: {self.score}")
        self._draw_next_timer(0.0, enabled=False)
        self.next_caption.configure(text="NEXT")

        for child in self.answers_frame.winfo_children():
            child.destroy()
        self.answer_buttons = []
        for index, answer in enumerate(item["answers"]):
            button = tk.Button(
                self.answers_frame,
                text=f"{chr(65 + index)}.  {html.unescape(answer)}",
                command=lambda choice=answer: self.choose_answer(choice),
                bg=PANEL_LIGHT, fg=TEXT, activebackground=ACCENT,
                activeforeground="white", relief="flat", bd=0,
                font=("Segoe UI", 10), anchor="w", justify="left",
                padx=14, pady=9, wraplength=760, cursor="hand2"
            )
            button.pack(fill="x", pady=3)
            self.answer_buttons.append(button)

        if item.get("show_image", False):
            if Image is None or ImageTk is None:
                self.image_label.configure(
                    image="", text="Install Pillow to display question images."
                )
                self.image_frame.pack(fill="x", pady=(8, 6), before=self.question_label)
            else:
                self.image_label.configure(image="", text="Loading question image...")
                self.image_frame.pack(fill="x", pady=(8, 6), before=self.question_label)
                self._load_question_image(item, image_token)

    def _load_question_image(self, item, image_token):
        """Find a relevant image through Commons, then Openverse as a fallback."""
        if Image is None or ImageTk is None:
            return

        cache_key = f"{item['correct']}|{item['category']}"
        if cache_key in self.image_cache:
            data, credit = self.image_cache[cache_key]
            self._show_question_image(image_token, data, credit)
            return

        def worker():
            image_bytes = None
            image_credit = ""
            # Use both the answer and question context to improve image relevance.
            question_words = re.sub(r"[^\w ]", " ", item["question"])
            question_words = " ".join(question_words.split()[:9])
            query = f"{item['correct']} {item['category']} {question_words}".strip()
            headers = {"User-Agent": "TriviaChallengeApp/1.1 (educational quiz application)"}

            # First choice: Wikimedia Commons, with attribution/licence metadata.
            try:
                response = requests.get(
                    COMMONS_API,
                    params={
                        "action": "query", "format": "json", "generator": "search",
                        "gsrsearch": f'{item["correct"]} {item["category"]}',
                        "gsrnamespace": 6, "gsrlimit": 12,
                        "prop": "imageinfo", "iiprop": "url|mime|extmetadata",
                        "iiurlwidth": 760,
                    },
                    headers=headers, timeout=12,
                )
                response.raise_for_status()
                pages = response.json().get("query", {}).get("pages", {})
                for page_data in pages.values():
                    info = page_data.get("imageinfo", [{}])[0]
                    if info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
                        continue
                    image_url = info.get("thumburl") or info.get("url")
                    if not image_url:
                        continue
                    image_response = requests.get(image_url, headers=headers, timeout=12)
                    image_response.raise_for_status()
                    if image_response.headers.get("content-type", "").startswith("image/"):
                        image_bytes = image_response.content
                        metadata = info.get("extmetadata", {})
                        artist = metadata.get("Artist", {}).get("value", "")
                        licence = metadata.get("LicenseShortName", {}).get("value", "")
                        artist = html.unescape(re.sub(r"<[^>]+>", "", artist)).strip()
                        licence = html.unescape(re.sub(r"<[^>]+>", "", licence)).strip()
                        image_credit = "Wikimedia Commons"
                        if artist:
                            image_credit += f" · {artist[:65]}"
                        if licence:
                            image_credit += f" · {licence[:35]}"
                        break
            except (requests.RequestException, ValueError, KeyError, IndexError):
                pass

            # Fallback: Openverse provides openly-licensed images from many sources.
            if not image_bytes:
                try:
                    response = requests.get(
                        "https://api.openverse.org/v1/images/",
                        params={"q": query, "page_size": 8},
                        headers=headers, timeout=12,
                    )
                    response.raise_for_status()
                    for result in response.json().get("results", []):
                        image_url = result.get("thumbnail") or result.get("url")
                        if not image_url:
                            continue
                        image_response = requests.get(image_url, headers=headers, timeout=12)
                        image_response.raise_for_status()
                        if image_response.headers.get("content-type", "").startswith("image/"):
                            image_bytes = image_response.content
                            creator = result.get("creator") or "Unknown creator"
                            licence = result.get("license") or "Licence details unavailable"
                            image_credit = f"Openverse · {creator[:55]} · {licence[:25]}"
                            break
                except (requests.RequestException, ValueError, KeyError):
                    pass

            if image_bytes:
                self.image_cache[cache_key] = (image_bytes, image_credit)
            try:
                self.after(0, lambda data=image_bytes, credit=image_credit:
                           self._show_question_image(image_token, data, credit))
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _show_question_image(self, image_token, image_bytes, image_credit=""):
        # Ignore an image result if the player has already moved to another question.
        if image_token != self.question_image_token or not self.winfo_exists():
            return
        if not image_bytes:
            self.image_label.configure(image="", text="No suitable image was found for this question.")
            self.image_credit_label.configure(text="")
            self.image_frame.pack(fill="x", pady=(8, 6), before=self.question_label)
            return
        try:
            image = Image.open(BytesIO(image_bytes)).convert("RGB")
            available_width = max(260, min(700, self.question_card.winfo_width() - 42))
            image.thumbnail((available_width, 145))
            self.current_photo = ImageTk.PhotoImage(image)
            self.image_label.configure(image=self.current_photo, text="")
            self.image_credit_label.configure(text=image_credit)
            self.image_frame.pack(fill="x", pady=(14, 8), before=self.question_label)
        except Exception:
            self.image_frame.pack_forget()

    def choose_answer(self, answer):
        if self.selected_answer is not None:
            return
        self.selected_answer = answer
        item = self.questions[self.question_index]
        correct = item["correct"]
        is_correct = answer == correct
        for button, choice in zip(self.answer_buttons, item["answers"]):
            button.configure(state="disabled", cursor="arrow")
            label = button.cget("text")
            if choice == correct:
                button.configure(text=f"{label}   ✓", bg=GREEN, fg="white")
            elif choice == answer and not is_correct:
                button.configure(text=f"{label}   ✗", bg=RED, fg="white")
        if is_correct:
            self.score += 1
            self.feedback_icon.configure(text="✓", fg=GREEN)
            self.feedback_label.configure(text="Correct! Well done.", fg=GREEN)
        else:
            self.feedback_icon.configure(text="✗", fg=RED)
            self.feedback_label.configure(
                text=f"Incorrect. The correct answer is: {html.unescape(correct)}",
                fg=RED
            )

        # Rain only the symbol that matches this answer's result.
        self._rain_feedback(is_correct)
        self.score_label.configure(text=f"Score: {self.score}")
        self.auto_advance_remaining = self.auto_advance_duration
        self._draw_next_timer(1.0, enabled=True, seconds=self.auto_advance_remaining)
        self.next_caption.configure(text="NEXT QUESTION" if self.question_index < len(self.questions)-1 else "RESULTS")
        self._schedule_auto_advance()

    def _rain_feedback(self, is_correct):
        """Show falling symbols in a click-through, colour-keyed overlay."""
        if not hasattr(self, "question_card") or not self.question_card.winfo_exists():
            return
        parent = self.question_card.content
        parent.update_idletasks()
        width = max(parent.winfo_width(), 320)
        height = max(parent.winfo_height(), 320)
        symbol = "✓" if is_correct else "✗"
        colour = GREEN if is_correct else RED

        # Remove any previous shower and its pending callbacks.
        for after_id in self.animation_after_ids:
            try:
                self.after_cancel(after_id)
            except tk.TclError:
                pass
        self.animation_after_ids.clear()
        for overlay in list(self.rain_labels):
            try:
                overlay.destroy()
            except tk.TclError:
                pass
        self.rain_labels.clear()

        # A normal Tk Canvas is opaque. On Windows, use Tk's native
        # colour-key transparency for a borderless overlay. Do not manually
        # force the WS_EX_LAYERED style: doing so can make Windows render the
        # transparent area as a solid black rectangle on some Tk builds.
        # The canvas and Toplevel use exactly the same key colour.
        overlay = None
        try:
            import sys
            if sys.platform != "win32":
                raise RuntimeError("Native colour-key overlay is Windows-only")
            overlay = tk.Toplevel(self)
            overlay.overrideredirect(True)
            overlay.configure(bg=PANEL)
            overlay.wm_attributes("-topmost", True)
            x = parent.winfo_rootx()
            y = parent.winfo_rooty()
            overlay.geometry(f"{width}x{height}+{x}+{y}")
            rain_canvas = tk.Canvas(
                overlay, bg=PANEL, bd=0, highlightthickness=0,
                width=width, height=height
            )
            rain_canvas.pack(fill="both", expand=True)
            overlay.update_idletasks()
            # Apply the colour key after the child canvas has been created.
            overlay.wm_attributes("-transparentcolor", PANEL)
        except Exception:
            if overlay is not None:
                try:
                    overlay.destroy()
                except tk.TclError:
                    pass
            overlay = None
            rain_canvas = tk.Canvas(parent, bg=PANEL, bd=0, highlightthickness=0)
            rain_canvas.place(x=0, y=0, relwidth=1, relheight=1)
            rain_canvas.tk.call("lower", rain_canvas._w)

        self.rain_labels.append(overlay if overlay is not None else rain_canvas)
        count = 20
        for index in range(count):
            x = random.randint(18, max(22, width - 25))
            y = random.randint(-190, -35)
            size = random.randint(20, 30)
            item_id = rain_canvas.create_text(
                x, y, text=symbol, fill=colour,
                font=("Segoe UI Symbol", size, "bold")
            )
            speed = random.randint(7, 12)
            drift = random.choice((-1, 0, 0, 1))
            self._schedule_canvas_rain_step(
                rain_canvas, item_id, x, y, speed, drift, height,
                delay=index * 55, overlay=overlay
            )

    def _schedule_canvas_rain_step(self, canvas, item_id, x, y, speed, drift,
                                   parent_height, delay=0, overlay=None):
        def begin():
            def step(current_x=x, current_y=y):
                try:
                    if not canvas.winfo_exists():
                        return
                    next_x = current_x + drift
                    next_y = current_y + speed
                    if next_y > parent_height + 35:
                        canvas.delete(item_id)
                        if not canvas.find_all():
                            target = overlay if overlay is not None else canvas
                            try:
                                target.destroy()
                            except tk.TclError:
                                pass
                            if target in self.rain_labels:
                                self.rain_labels.remove(target)
                        return
                    canvas.coords(item_id, next_x, next_y)
                    after_id = self.after(
                        28, lambda: step(next_x, next_y)
                    )
                    self.animation_after_ids.append(after_id)
                except tk.TclError:
                    target = overlay if overlay is not None else canvas
                    if target in self.rain_labels:
                        self.rain_labels.remove(target)
            step()
        after_id = self.after(delay, begin)
        self.animation_after_ids.append(after_id)

    def _schedule_auto_advance(self):
        self._cancel_auto_advance()
        if self.selected_answer is None:
            return
        self.auto_advance_id = self.after(100, self._auto_advance_tick)

    def _auto_advance_tick(self):
        self.auto_advance_id = None
        if self.selected_answer is None:
            return
        self.auto_advance_remaining = max(0.0, self.auto_advance_remaining - 0.1)
        fraction = self.auto_advance_remaining / self.auto_advance_duration
        self._draw_next_timer(fraction, enabled=True, seconds=self.auto_advance_remaining)
        if self.auto_advance_remaining <= 0:
            self.next_question()
        else:
            self.auto_advance_id = self.after(100, self._auto_advance_tick)

    def next_question(self):
        if self.selected_answer is None:
            return
        self._cancel_auto_advance()
        if self.question_index < len(self.questions) - 1:
            self.question_index += 1
            self.selected_answer = None
            self.display_question()
        else:
            self.show_results()

    def show_results(self):
        self.clear_screen()
        page = tk.Frame(self.container, bg=BG, padx=40, pady=35)
        page.pack(fill="both", expand=True)
        card = RoundedPanel(page, fill=PANEL, radius=26, padding=24)
        card.place(relx=0.5, rely=0.48, anchor="center", relwidth=0.78, relheight=0.72)
        card_content = card.content

        total = len(self.questions)
        percentage = round((self.score / total) * 100) if total else 0
        tk.Label(card_content, text="QUIZ COMPLETE", bg=PANEL, fg=ACCENT_HOVER,
                 font=("Segoe UI", 11, "bold")).pack(pady=(0, 12))
        tk.Label(card_content, text="Your results", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 27, "bold")).pack()
        tk.Label(card_content, text=f"{self.score} / {total}", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 38, "bold")).pack(pady=(18, 0))
        tk.Label(card_content, text=f"{percentage}% correct", bg=PANEL, fg=GREEN,
                 font=("Segoe UI", 16, "bold")).pack(pady=(0, 18))
        tk.Label(card_content, text=self.result_message(percentage), bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 11), wraplength=500).pack(pady=(0, 25))
        self.make_button(card_content, "PLAY AGAIN", self.show_home).pack(fill="x")

    @staticmethod
    def result_message(percentage):
        if percentage == 100:
            return "Perfect score! You got every question right."
        if percentage >= 80:
            return "Excellent work! You know your stuff."
        if percentage >= 60:
            return "Good effort! You're building your knowledge."
        if percentage >= 40:
            return "Nice try! Have another round and see if you can improve."
        return "Keep practising. Every quiz is a chance to learn something new."


if __name__ == "__main__":
    app = TriviaApp()
    app.mainloop()
