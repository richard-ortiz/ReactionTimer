import tkinter as tk
import random
import time
import io
import threading
import numpy as np
import wave

# ── Synthesized F1 light beep ──────────────────────────────────────────────
def _gen_beep_wav():
    SR = 44100
    duration = 0.32
    t = np.linspace(0, duration, int(SR * duration), endpoint=False)
    signal = (np.sin(2 * np.pi * 491 * t) +
              np.sin(2 * np.pi * 496 * t) * 0.6 +
              np.sin(2 * np.pi * 100 * t) * 0.3 +
              np.sin(2 * np.pi * 982 * t) * 0.15)
    env = np.ones(len(t))
    env[:int(0.020 * SR)] = np.linspace(0, 1, int(0.020 * SR))
    env[-int(0.040 * SR):] = np.linspace(1, 0, int(0.040 * SR))
    signal *= env
    signal = signal / np.max(np.abs(signal)) * 0.85
    buf = io.BytesIO()
    with wave.open(buf, 'w') as wf:
        wf.setnchannels(1); wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((signal * 32767).astype(np.int16).tobytes())
    buf.seek(0)
    return buf

_pygame_ok = False
_beep_sound = None
try:
    import pygame
    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.mixer.init()
    _beep_sound = pygame.mixer.Sound(_gen_beep_wav())
    _beep_sound.set_volume(0.7)
    _pygame_ok = True
except Exception:
    pass

def play_beep():
    if _pygame_ok and _beep_sound:
        threading.Thread(target=_beep_sound.play, daemon=True).start()


RUNS        = 5
JUMP_MULT   = 3
FALLBACK_MS = 1500

BG    = "#1a1a1a"
BG2   = "#222222"
BG3   = "#2a2a2a"
RED   = "#e10600"
GREY  = "#888888"
DGREY = "#555555"
WHITE = "#ffffff"


class F1ReactionTimer:
    def __init__(self, root):
        self.root = root
        self.root.title("F1 Reaction Time Tester")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self.root.minsize(480, 560)

        self.player_name    = ""
        self.session_results = []
        self.current_run    = 0
        self.state          = "name_entry"
        self.light_on_time  = None
        self._after_ids     = []

        # light state: which of the 5 are currently ON
        self._lights_on = [False] * 5

        # single container; all screens stacked in cell (0,0)
        self.container = tk.Frame(self.root, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self._build_name_screen()
        self._build_game_screen()
        self._build_summary_screen()

        self.root.bind("<space>",    self.handle_space)
        self.root.bind("<Button-1>", self.handle_click)

        self._show(self.name_frame)

    # ─── SCREEN SWITCHER ──────────────────────────────────────────────────────

    def _show(self, frame):
        frame.tkraise()

    # ─── TIMER HELPERS ────────────────────────────────────────────────────────

    def _after(self, ms, fn):
        aid = self.root.after(ms, fn)
        self._after_ids.append(aid)
        return aid

    def _cancel_all(self):
        for aid in self._after_ids:
            try: self.root.after_cancel(aid)
            except Exception: pass
        self._after_ids.clear()

    # ─── NAME ENTRY SCREEN ────────────────────────────────────────────────────

    def _build_name_screen(self):
        f = tk.Frame(self.container, bg=BG)
        f.grid(row=0, column=0, sticky="nsew")
        self.name_frame = f

        inner = tk.Frame(f, bg=BG)
        inner.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(inner, text="F1 REACTION TEST", font=("Arial Black", 52, "bold"),
                 bg=BG, fg=RED).pack(pady=(0, 10))
        tk.Label(inner, text="5-run session  •  react when lights go OUT",
                 font=("Arial", 20), bg=BG, fg="#666666").pack(pady=(0, 44))

        tk.Label(inner, text="DRIVER NAME", font=("Arial", 16, "bold"),
                 bg=BG, fg=GREY).pack()
        self.name_entry = tk.Entry(inner, font=("Arial Black", 28),
                                   bg=BG3, fg=WHITE, insertbackground=WHITE,
                                   relief="flat", bd=0, width=18, justify="center")
        self.name_entry.pack(ipady=14, pady=(8, 24))
        self.name_entry.focus_set()
        self.name_entry.bind("<Return>", lambda e: self._start_session())

        self.name_error = tk.Label(inner, text="", font=("Arial", 14), bg=BG, fg="#ff4444")
        self.name_error.pack()

        sound_txt = "🔊 Sound ON" if _pygame_ok else "🔇 Sound unavailable (pip install pygame)"
        sound_col = "#4a8a4a" if _pygame_ok else "#664444"
        tk.Label(inner, text=sound_txt, font=("Arial", 14), bg=BG, fg=sound_col).pack(pady=(10, 0))

        tk.Button(inner, text="START SESSION", font=("Arial Black", 22),
                  bg=RED, fg=WHITE, activebackground="#b00000", activeforeground=WHITE,
                  relief="flat", bd=0, padx=40, pady=16, cursor="hand2",
                  command=self._start_session).pack(pady=(22, 0))

    # ─── GAME SCREEN ──────────────────────────────────────────────────────────

    def _build_game_screen(self):
        f = tk.Frame(self.container, bg=BG)
        f.grid(row=0, column=0, sticky="nsew")
        self.game_frame = f

        # ── top strip: player name + run counter + reset ──
        hdr = tk.Frame(f, bg=BG)
        hdr.pack(fill="x", padx=20, pady=(12, 0))
        self.player_label = tk.Label(hdr, text="", font=("Arial Black", 13), bg=BG, fg=WHITE)
        self.player_label.pack(side="left")
        tk.Button(hdr, text="↺  Reset", font=("Arial", 9, "bold"),
                  bg=BG3, fg=GREY, activebackground="#3a3a3a", activeforeground=WHITE,
                  relief="flat", bd=0, padx=10, pady=4, cursor="hand2",
                  command=self._hard_reset).pack(side="right", padx=(6, 0))
        self.run_label = tk.Label(hdr, text="", font=("Arial", 11, "bold"), bg=BG, fg=GREY)
        self.run_label.pack(side="right")

        # ── run dots ──
        dots_f = tk.Frame(f, bg=BG)
        dots_f.pack(pady=(4, 0))
        self.dot_canvases = []
        for i in range(RUNS):
            c = tk.Canvas(dots_f, width=18, height=18, bg=BG, highlightthickness=0)
            c.pack(side="left", padx=4)
            dot = c.create_oval(2, 2, 16, 16, fill="#333333", outline=DGREY)
            self.dot_canvases.append((c, dot))

        # ── scalable lights canvas ──
        # Fills all remaining horizontal space; height = 30% of window height
        self.lights_canvas = tk.Canvas(f, bg=BG3, highlightthickness=0)
        self.lights_canvas.pack(fill="x", padx=20, pady=10)
        # Bind resize so we redraw whenever the window changes
        self.lights_canvas.bind("<Configure>", self._on_lights_resize)

        # ── status / time / rating ──
        self.status_var = tk.StringVar(value="")
        self.status_label = tk.Label(f, textvariable=self.status_var,
                                     font=("Arial", 26, "bold"), bg=BG, fg="#cccccc", wraplength=900)
        self.status_label.pack(pady=(10, 2))

        self.time_var = tk.StringVar(value="")
        self.time_label = tk.Label(f, textvariable=self.time_var,
                                   font=("Arial Black", 68, "bold"), bg=BG, fg=WHITE)
        self.time_label.pack(pady=2)

        self.rating_var = tk.StringVar(value="")
        self.rating_label = tk.Label(f, textvariable=self.rating_var,
                                     font=("Arial", 22, "italic"), bg=BG, fg=GREY, wraplength=900)
        self.rating_label.pack(pady=(0, 2))

        self.penalty_var = tk.StringVar(value="")
        tk.Label(f, textvariable=self.penalty_var,
                 font=("Arial", 18), bg=BG, fg="#ff9900", wraplength=900).pack(pady=(0, 4))

        # ── bottom stats: run table + live average side by side ──
        bottom = tk.Frame(f, bg=BG)
        bottom.pack(padx=20, pady=(2, 4), fill="x")
        bottom.columnconfigure(0, weight=3)
        bottom.columnconfigure(1, weight=2)

        # run table (left)
        tbl_outer = tk.Frame(bottom, bg=BG2, highlightbackground="#333", highlightthickness=1)
        tbl_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tk.Label(tbl_outer, text="THIS SESSION", font=("Arial", 20, "bold"),
                 bg=BG2, fg=DGREY).pack(pady=(6, 2))
        tbl = tk.Frame(tbl_outer, bg=BG2)
        tbl.pack(padx=10, pady=(0, 8))
        self.run_rows = []
        for i in range(RUNS):
            row = tk.Frame(tbl, bg=BG2)
            row.pack(fill="x")
            n  = tk.Label(row, text=f"Run {i+1}:", width=6, anchor="e",
                          font=("Arial", 22), bg=BG2, fg=DGREY)
            n.pack(side="left")
            v  = tk.Label(row, text="—", width=10, anchor="w",
                          font=("Arial", 22, "bold"), bg=BG2, fg=DGREY)
            v.pack(side="left")
            nt = tk.Label(row, text="", width=18, anchor="w",
                          font=("Arial", 18, "italic"), bg=BG2, fg=GREY)
            nt.pack(side="left")
            self.run_rows.append((n, v, nt))

        # live average box (right)
        avg_outer = tk.Frame(bottom, bg=BG2, highlightbackground="#333", highlightthickness=1)
        avg_outer.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        tk.Label(avg_outer, text="RUNNING AVG", font=("Arial", 20, "bold"),
                 bg=BG2, fg=DGREY).pack(pady=(6, 2))
        self.live_avg_var = tk.StringVar(value="—")
        self.live_avg_label = tk.Label(avg_outer, textvariable=self.live_avg_var,
                                       font=("Arial Black", 68, "bold"), bg=BG2, fg=WHITE)
        self.live_avg_label.pack(pady=(4, 2))
        self.live_avg_sub = tk.Label(avg_outer, text="", font=("Arial", 19, "italic"),
                                     bg=BG2, fg=GREY, wraplength=260)
        self.live_avg_sub.pack(pady=(0, 8))

        tk.Label(f, text="SPACE or click to start / react",
                 font=("Arial", 15), bg=BG, fg="#3a3a3a").pack(pady=(4, 8))

    # ── scalable lights drawing ────────────────────────────────────────────

    def _on_lights_resize(self, event):
        w = event.width
        # Canvas height = 28% of current window height, min 100px, max 340px
        win_h = self.root.winfo_height()
        h = max(100, min(340, int(win_h * 0.28)))
        self.lights_canvas.config(height=h)
        self._draw_lights(w, h)

    def _draw_lights(self, w=None, h=None):
        c = self.lights_canvas
        if w is None: w = c.winfo_width()
        if h is None: h = c.winfo_height()
        if w < 2 or h < 2:
            return
        c.delete("all")

        # Dark panel background with subtle border
        pad = 8
        c.create_rectangle(pad, pad, w - pad, h - pad,
                            fill="#1e1e1e", outline="#333333", width=2)

        n = 5
        # Light diameter: fit 5 lights with gaps across width
        available_w = w - pad * 2 - 20  # inner width minus side margins
        diam = min(int(available_w / n * 0.72), int(h * 0.72))
        gap  = (available_w - diam * n) / (n + 1)
        cy   = h // 2

        self._light_items = []
        for i in range(n):
            cx = int(pad + 10 + gap + i * (diam + gap) + diam / 2)
            # Bezel (dark housing circle)
            bezel_r = int(diam / 2 + diam * 0.08)
            c.create_oval(cx - bezel_r, cy - bezel_r, cx + bezel_r, cy + bezel_r,
                          fill="#111111", outline="#444444", width=2)
            # Light circle
            r = diam // 2
            on = self._lights_on[i]
            fill    = "#cc0000" if on else "#3a0000"
            outline = "#ff2200" if on else "#550000"
            oval = c.create_oval(cx - r, cy - r, cx + r, cy + r,
                                 fill=fill, outline=outline, width=max(2, diam // 30))
            # Number label
            font_size = max(8, diam // 7)
            c.create_text(cx, cy + bezel_r + font_size,
                          text=str(i + 1), fill=DGREY,
                          font=("Arial", font_size))
            self._light_items.append(oval)

    def set_light(self, i, on):
        self._lights_on[i] = on
        c = self.lights_canvas
        w = c.winfo_width()
        h = c.winfo_height()
        self._draw_lights(w, h)

    def all_lights_off(self):
        self._lights_on = [False] * 5
        self._draw_lights()

    # ─── SUMMARY SCREEN ───────────────────────────────────────────────────────

    def _build_summary_screen(self):
        f = tk.Frame(self.container, bg=BG)
        f.grid(row=0, column=0, sticky="nsew")
        f.grid_rowconfigure(1, weight=1)
        f.grid_columnconfigure(0, weight=1)
        self.summary_frame = f

        # ── header ──
        hdr = tk.Frame(f, bg=BG)
        hdr.grid(row=0, column=0, sticky="ew", padx=40, pady=(30, 0))
        tk.Label(hdr, text="SESSION COMPLETE", font=("Arial Black", 38, "bold"),
                 bg=BG, fg=RED).pack(side="left")
        self.sum_name = tk.Label(hdr, text="", font=("Arial Black", 38), bg=BG, fg=WHITE)
        self.sum_name.pack(side="left", padx=(16, 0))

        # ── main body — fills all remaining space ──
        body = tk.Frame(f, bg=BG)
        body.grid(row=1, column=0, sticky="nsew", padx=30, pady=12)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)

        # run table (left column)
        tbl_outer = tk.Frame(body, bg=BG2, highlightbackground="#333", highlightthickness=1)
        tbl_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(tbl_outer, text="RUN BREAKDOWN", font=("Arial", 20, "bold"),
                 bg=BG2, fg=DGREY).pack(pady=(16, 8))

        # header row
        hrow = tk.Frame(tbl_outer, bg=BG2)
        hrow.pack(fill="x", padx=24, pady=(0, 6))
        for txt, w, anchor in [("RUN", 5, "w"), ("TIME", 10, "w"), ("NOTE", 20, "w")]:
            tk.Label(hrow, text=txt, width=w, anchor=anchor,
                     font=("Arial", 18, "bold"), bg=BG2, fg=DGREY).pack(side="left")

        tk.Frame(tbl_outer, bg="#333333", height=1).pack(fill="x", padx=24, pady=(0, 6))

        self.sum_table = tk.Frame(tbl_outer, bg=BG2)
        self.sum_table.pack(fill="both", expand=True, padx=24, pady=(0, 16))

        # average box (right column) — fills full height, number centered
        avg_outer = tk.Frame(body, bg=BG2, highlightbackground="#333", highlightthickness=1)
        avg_outer.grid(row=0, column=1, sticky="nsew")
        avg_outer.rowconfigure(1, weight=1)
        tk.Label(avg_outer, text="FINAL AVERAGE", font=("Arial", 20, "bold"),
                 bg=BG2, fg=DGREY).pack(pady=(16, 8))
        tk.Frame(avg_outer, bg="#333333", height=1).pack(fill="x", padx=16)

        avg_center = tk.Frame(avg_outer, bg=BG2)
        avg_center.pack(fill="both", expand=True)
        self.sum_avg = tk.Label(avg_center, text="", font=("Arial Black", 80, "bold"),
                                bg=BG2, fg=WHITE)
        self.sum_avg.place(relx=0.5, rely=0.40, anchor="center")
        self.sum_rating = tk.Label(avg_center, text="", font=("Arial", 22, "italic"),
                                   bg=BG2, fg=GREY, wraplength=400)
        self.sum_rating.place(relx=0.5, rely=0.70, anchor="center")

        # ── buttons ──
        btn_row = tk.Frame(f, bg=BG)
        btn_row.grid(row=2, column=0, pady=(0, 30))
        tk.Button(btn_row, text="NEW PLAYER", font=("Arial Black", 20),
                  bg=RED, fg=WHITE, activebackground="#b00000", activeforeground=WHITE,
                  relief="flat", bd=0, padx=40, pady=16, cursor="hand2",
                  command=self._go_name_entry).pack(side="left", padx=(0, 16))
        tk.Button(btn_row, text="↺  Same Player", font=("Arial", 18, "bold"),
                  bg=BG3, fg="#aaaaaa", activebackground="#3a3a3a", activeforeground=WHITE,
                  relief="flat", bd=0, padx=32, pady=16, cursor="hand2",
                  command=self._replay_same).pack(side="left")

    # ─── SESSION CONTROL ──────────────────────────────────────────────────────

    def _start_session(self):
        name = self.name_entry.get().strip()
        if not name:
            self.name_error.config(text="Please enter a driver name.")
            return
        self.player_name = name
        self.name_error.config(text="")
        self._init_game()
        self._show(self.game_frame)

    def _init_game(self):
        self._cancel_all()
        self.session_results = []
        self.current_run = 0
        self.state = "idle"
        self._lights_on = [False] * 5
        for _, v, nt in self.run_rows:
            v.config(text="—", fg=DGREY)
            nt.config(text="")
        self._reset_dots()
        self._draw_lights()
        self.player_label.config(text=f"🏎  {self.player_name.upper()}")
        self._update_run_label()
        self.status_var.set("Press SPACE or click to start Run 1")
        self.status_label.config(fg="#cccccc")
        self.time_var.set("")
        self.rating_var.set("")
        self.penalty_var.set("")
        self.live_avg_var.set("—")
        self.live_avg_label.config(fg=WHITE)
        self.live_avg_sub.config(text="", fg=GREY)

    def _hard_reset(self):
        self._cancel_all()
        self.state = "idle"
        self.all_lights_off()
        self.name_entry.delete(0, tk.END)
        self._show(self.name_frame)
        self.state = "name_entry"

    def _go_name_entry(self):
        self.name_entry.delete(0, tk.END)
        self._show(self.name_frame)
        self.state = "name_entry"

    def _replay_same(self):
        self._init_game()
        self._show(self.game_frame)

    def _update_run_label(self):
        self.run_label.config(text=f"Run {self.current_run + 1} / {RUNS}")

    def _reset_dots(self):
        for c, dot in self.dot_canvases:
            c.itemconfig(dot, fill="#333333", outline=DGREY)

    def _set_dot(self, i, kind):
        c, dot = self.dot_canvases[i]
        col = {"valid": "#00cc44", "jump": "#ff6600", "slow": "#ff4444"}.get(kind, "#333333")
        c.itemconfig(dot, fill=col, outline=col)

    # ─── INPUT ────────────────────────────────────────────────────────────────

    def handle_space(self, event=None):
        if self.state not in ("name_entry", "summary"):
            self._trigger()

    def handle_click(self, event=None):
        if self.state not in ("name_entry", "summary"):
            self._trigger()

    def _trigger(self):
        if self.state in ("idle", "result"):
            self._start_run()
        elif self.state in ("lighting_up", "waiting"):
            self._jump_start()
        elif self.state == "go":
            self._record()

    # ─── RUN SEQUENCE ─────────────────────────────────────────────────────────

    def _start_run(self):
        self.state = "lighting_up"
        self.all_lights_off()
        self.time_var.set("")
        self.rating_var.set("")
        self.penalty_var.set("")
        self.status_var.set("Lights coming on…")
        self.status_label.config(fg="#cccccc")
        self._update_run_label()

        for i in range(5):
            self._after(i * 1000, lambda idx=i: self._light_up(idx))

        hold = random.randint(800, 3000)
        self._after(5000, self._enter_waiting)
        self._after(5000 + hold, self._lights_out)

    def _light_up(self, i):
        if self.state in ("lighting_up", "waiting"):
            self.set_light(i, True)
            play_beep()

    def _enter_waiting(self):
        if self.state == "lighting_up":
            self.state = "waiting"
            self.status_var.set("All lights on — GET READY…")
            self.status_label.config(fg="#ffcc00")

    def _lights_out(self):
        if self.state not in ("waiting", "lighting_up"):
            return
        self.state = "go"
        self.all_lights_off()
        self.light_on_time = time.perf_counter()
        self.status_var.set("GO!  GO!  GO!")
        self.status_label.config(fg="#00cc44")
        self._after(3000, self._too_slow)

    # ─── OUTCOMES ─────────────────────────────────────────────────────────────

    def _jump_start(self):
        if self.state not in ("lighting_up", "waiting"):
            return
        self._cancel_all()
        self.state = "result"
        self.all_lights_off()
        penalty = self._jump_penalty()
        self.session_results.append({"type": "jump", "raw_ms": None, "penalized_ms": penalty})
        self._set_dot(self.current_run, "jump")
        self._update_row(self.current_run, penalty, "jump")

        valid = [r["raw_ms"] for r in self.session_results if r["type"] == "valid"]
        note = (f"Penalty: slowest ({max(valid):.0f}ms) × {JUMP_MULT}" if valid
                else f"Penalty: flat {FALLBACK_MS}ms")

        self.status_var.set("⚠  JUMP START — PENALTY APPLIED")
        self.status_label.config(fg="#ff6600")
        self.time_var.set(f"{penalty:.0f} ms")
        self.time_label.config(fg="#ff6600")
        self.rating_var.set("You moved before the lights went out!")
        self.rating_label.config(fg="#ff6600")
        self.penalty_var.set(note)
        self._update_live_avg()
        self._advance()

    def _record(self):
        if self.state != "go":
            return
        elapsed = (time.perf_counter() - self.light_on_time) * 1000
        self.state = "result"
        self.session_results.append({"type": "valid", "raw_ms": elapsed, "penalized_ms": elapsed})
        self._set_dot(self.current_run, "valid")
        self._update_row(self.current_run, elapsed, "valid")

        self.time_var.set(f"{elapsed:.1f} ms")
        rating, color = self._rating(elapsed)
        self.rating_var.set(rating)
        self.rating_label.config(fg=color)
        self.time_label.config(fg=color)
        self.penalty_var.set("")

        left = RUNS - (self.current_run + 1)
        self.status_var.set(
            f"Nice! {left} run{'s' if left != 1 else ''} to go — Space/click to continue"
            if left > 0 else "Last run done!")
        self.status_label.config(fg=GREY)
        self._update_live_avg()
        self._advance()

    def _too_slow(self):
        if self.state != "go":
            return
        self.state = "result"
        self.session_results.append({"type": "slow", "raw_ms": None, "penalized_ms": FALLBACK_MS})
        self._set_dot(self.current_run, "slow")
        self._update_row(self.current_run, FALLBACK_MS, "slow")
        self.status_var.set("Too slow! Scored as no-reaction.")
        self.status_label.config(fg=GREY)
        self.time_var.set("—")
        self.time_label.config(fg=GREY)
        self.rating_var.set("No reaction detected (> 3 seconds)")
        self.rating_label.config(fg=GREY)
        self.penalty_var.set(f"Scored as {FALLBACK_MS}ms")
        self._update_live_avg()
        self._advance()

    def _advance(self):
        self.current_run += 1
        if self.current_run >= RUNS:
            self._after(1800, self._show_summary)
        else:
            self._update_run_label()

    def _jump_penalty(self):
        valid = [r["raw_ms"] for r in self.session_results if r["type"] == "valid"]
        return max(valid) * JUMP_MULT if valid else float(FALLBACK_MS)

    def _update_row(self, i, ms, kind):
        _, v, nt = self.run_rows[i]
        colors = {"valid": WHITE, "jump": "#ff6600", "slow": "#ff4444"}
        notes  = {"valid": "", "jump": "⚠ JUMP START", "slow": "NO REACTION"}
        v.config(text=f"{ms:.0f} ms", fg=colors.get(kind, WHITE))
        nt.config(text=notes.get(kind, ""))

    # ─── LIVE AVERAGE ────────────────────────────────────────────────────────

    def _update_live_avg(self):
        if not self.session_results:
            self.live_avg_var.set("—")
            self.live_avg_sub.config(text="", fg=GREY)
            return
        vals = [r["penalized_ms"] for r in self.session_results]
        avg = sum(vals) / len(vals)
        rating, color = self._rating(avg)
        completed = len(vals)
        remaining = RUNS - completed
        self.live_avg_var.set(f"{avg:.0f} ms")
        self.live_avg_label.config(fg=color)
        sub = rating.split("—")[-1].strip() if "—" in rating else rating
        sub = rating.split("\u2014")[-1].strip() if "\u2014" in rating else rating
        done_txt = str(completed) + "/" + str(RUNS) + " runs done"
        self.live_avg_sub.config(text=sub + "\n" + done_txt, fg=color)

    # ─── SUMMARY ──────────────────────────────────────────────────────────────

    def _show_summary(self):
        self.state = "summary"
        for w in self.sum_table.winfo_children():
            w.destroy()

        colors = {"valid": WHITE, "jump": "#ff6600", "slow": "#ff4444"}
        notes  = {"valid": "Clean",
                  "jump": f"⚠ Jump Start (×{JUMP_MULT} penalty)",
                  "slow": "No Reaction"}

        for i, res in enumerate(self.session_results):
            row = tk.Frame(self.sum_table, bg=BG2)
            row.pack(fill="x", pady=10)
            tk.Label(row, text=f"Run {i+1}", font=("Arial", 26),
                     bg=BG2, fg=GREY, width=5, anchor="w").pack(side="left")
            tk.Label(row, text=f"{res['penalized_ms']:.0f} ms",
                     font=("Arial", 26, "bold"), bg=BG2, fg=colors[res["type"]],
                     width=10, anchor="w").pack(side="left")
            tk.Label(row, text=notes[res["type"]], font=("Arial", 20, "italic"),
                     bg=BG2, fg="#666666", width=22, anchor="w").pack(side="left")

        avg = sum(r["penalized_ms"] for r in self.session_results) / len(self.session_results)
        rating, color = self._rating(avg)
        self.sum_name.config(text=self.player_name.upper())
        self.sum_avg.config(text=f"{avg:.1f} ms", fg=color)
        self.sum_rating.config(text=rating, fg=color)
        self._show(self.summary_frame)

    # ─── RATINGS ──────────────────────────────────────────────────────────────

    def _rating(self, ms):
        if ms < 150:  return "🚀 Superhuman — are you cheating?",       "#ff00ff"
        if ms < 200:  return "⚡ Elite — F1 driver level!",              "#00cc44"
        if ms < 250:  return "✅ Excellent — better than most!",         "#44dd88"
        if ms < 300:  return "👍 Good — solid reaction",                 "#aaffaa"
        if ms < 400:  return "Average — keep practicing",                "#ffcc00"
        if ms < 600:  return "Slow — maybe lay off the DRS button",      "#ff9900"
        return             "Very slow — are you on the pit wall?",        "#ff4444"


if __name__ == "__main__":
    root = tk.Tk()
    app = F1ReactionTimer(root)
    root.mainloop()