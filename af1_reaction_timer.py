import tkinter as tk
import random
import time
import threading

class F1ReactionTimer:
    def __init__(self, root):
        self.root = root
        self.root.title("F1 Reaction Time Tester")
        self.root.configure(bg="#1a1a1a")
        self.root.resizable(False, False)

        self.state = "idle"  # idle, lighting_up, waiting, go, jumped, result
        self.light_on_time = None
        self.reaction_time = None
        self.best_time = None
        self.abort_timer = None
        self.countdown_timer = None
        self.results_history = []

        self.build_ui()
        self.root.bind("<space>", self.handle_space)
        self.root.bind("<Button-1>", self.handle_click)

    def build_ui(self):
        # Title
        title = tk.Label(self.root, text="F1 START REACTION TEST", font=("Arial Black", 18, "bold"),
                         bg="#1a1a1a", fg="#e10600")
        title.pack(pady=(20, 5))

        subtitle = tk.Label(self.root, text="React when the lights go OUT",
                            font=("Arial", 10), bg="#1a1a1a", fg="#888888")
        subtitle.pack(pady=(0, 20))

        # Lights panel (dark carbon-look frame)
        lights_frame = tk.Frame(self.root, bg="#2a2a2a", bd=0, relief="flat",
                                highlightbackground="#333", highlightthickness=2)
        lights_frame.pack(padx=30, pady=10)

        lights_inner = tk.Frame(lights_frame, bg="#2a2a2a")
        lights_inner.pack(padx=20, pady=20)

        self.light_canvases = []
        for i in range(5):
            col_frame = tk.Frame(lights_inner, bg="#2a2a2a")
            col_frame.pack(side="left", padx=10)

            # Light housing (black bezel)
            bezel = tk.Canvas(col_frame, width=70, height=70, bg="#111111",
                              highlightbackground="#444", highlightthickness=2)
            bezel.pack()
            # Draw the light circle (off by default)
            circle = bezel.create_oval(8, 8, 62, 62, fill="#3a0000", outline="#550000", width=2)
            self.light_canvases.append((bezel, circle))

            # Light number label
            num_label = tk.Label(col_frame, text=str(i + 1), font=("Arial", 8),
                                 bg="#2a2a2a", fg="#555555")
            num_label.pack(pady=(3, 0))

        # Status message
        self.status_var = tk.StringVar(value="Press SPACE or click to begin")
        self.status_label = tk.Label(self.root, textvariable=self.status_var,
                                     font=("Arial", 13, "bold"), bg="#1a1a1a", fg="#cccccc",
                                     wraplength=400)
        self.status_label.pack(pady=(25, 5))

        # Reaction time display
        self.time_var = tk.StringVar(value="")
        self.time_label = tk.Label(self.root, textvariable=self.time_var,
                                   font=("Arial Black", 36, "bold"), bg="#1a1a1a", fg="#ffffff")
        self.time_label.pack(pady=5)

        # Rating label
        self.rating_var = tk.StringVar(value="")
        self.rating_label = tk.Label(self.root, textvariable=self.rating_var,
                                     font=("Arial", 12, "italic"), bg="#1a1a1a", fg="#888888")
        self.rating_label.pack(pady=(0, 5))

        # Best time
        self.best_var = tk.StringVar(value="")
        self.best_label = tk.Label(self.root, textvariable=self.best_var,
                                   font=("Arial", 10), bg="#1a1a1a", fg="#888888")
        self.best_label.pack(pady=(0, 10))

        # History frame
        history_outer = tk.Frame(self.root, bg="#1a1a1a")
        history_outer.pack(pady=(0, 10))
        tk.Label(history_outer, text="LAST 5 ATTEMPTS", font=("Arial", 8, "bold"),
                 bg="#1a1a1a", fg="#555555").pack()
        self.history_var = tk.StringVar(value="—")
        tk.Label(history_outer, textvariable=self.history_var, font=("Arial", 9),
                 bg="#1a1a1a", fg="#666666").pack()

        # Instructions
        tk.Label(self.root, text="SPACE or click anywhere to start / react",
                 font=("Arial", 8), bg="#1a1a1a", fg="#444444").pack(pady=(5, 15))

    def set_light(self, index, on):
        canvas, circle = self.light_canvases[index]
        if on:
            canvas.itemconfig(circle, fill="#cc0000", outline="#ff2200")
            # Glow effect
            canvas.configure(bg="#220000")
        else:
            canvas.itemconfig(circle, fill="#3a0000", outline="#550000")
            canvas.configure(bg="#111111")

    def all_lights_off(self):
        for i in range(5):
            self.set_light(i, False)

    def all_lights_on(self):
        for i in range(5):
            self.set_light(i, True)

    def handle_space(self, event=None):
        self.trigger_action()

    def handle_click(self, event=None):
        self.trigger_action()

    def trigger_action(self):
        if self.state == "idle" or self.state == "result":
            self.start_sequence()
        elif self.state == "waiting":
            # Jump start!
            self.jump_start()
        elif self.state == "go":
            self.record_reaction()
        # Ignore clicks during lighting_up phase (or treat as jump start)
        elif self.state == "lighting_up":
            self.jump_start()

    def start_sequence(self):
        self.state = "lighting_up"
        self.all_lights_off()
        self.time_var.set("")
        self.rating_var.set("")
        self.status_var.set("Lights coming on...")
        self.status_label.config(fg="#cccccc")

        # Light up each light with a delay
        for i in range(5):
            self.root.after(i * 800, lambda idx=i: self._light_up(idx))

        # After all 5 are lit, wait a random delay then go
        total_lighting_time = 5 * 800
        random_hold = random.randint(800, 3000)

        self.root.after(total_lighting_time, lambda: self._enter_waiting())
        self.root.after(total_lighting_time + random_hold, self._lights_out)

    def _light_up(self, index):
        if self.state in ("lighting_up", "waiting"):
            self.set_light(index, True)

    def _enter_waiting(self):
        if self.state == "lighting_up":
            self.state = "waiting"
            self.status_var.set("All lights on — get ready...")
            self.status_label.config(fg="#ffcc00")

    def _lights_out(self):
        if self.state not in ("waiting", "lighting_up"):
            return  # Was jumped or aborted
        self.state = "go"
        self.all_lights_off()
        self.light_on_time = time.perf_counter()
        self.status_var.set("GO! GO! GO!")
        self.status_label.config(fg="#00cc44")

        # Auto-expire after 3 seconds (too slow)
        self.root.after(3000, self._too_slow)

    def jump_start(self):
        if self.state not in ("lighting_up", "waiting"):
            return
        self.state = "result"
        self._cancel_pending()
        self.all_lights_off()
        self.status_var.set("⚠ JUMP START! Penalty!")
        self.status_label.config(fg="#ff6600")
        self.time_var.set("DNF")
        self.time_label.config(fg="#ff6600")
        self.rating_var.set("You moved before the lights went out!")
        self.rating_label.config(fg="#ff6600")
        self._add_history("JUMP")

    def record_reaction(self):
        if self.state != "go":
            return
        elapsed = (time.perf_counter() - self.light_on_time) * 1000
        self.state = "result"
        self.reaction_time = elapsed

        # Update best
        if self.best_time is None or elapsed < self.best_time:
            self.best_time = elapsed
            self.best_var.set(f"🏆  Best: {elapsed:.1f} ms")
        else:
            self.best_var.set(f"🏆  Best: {self.best_time:.1f} ms")

        self.time_var.set(f"{elapsed:.1f} ms")

        rating, color = self.get_rating(elapsed)
        self.rating_var.set(rating)
        self.rating_label.config(fg=color)
        self.time_label.config(fg=color)

        self.status_var.set("Space or click to go again")
        self.status_label.config(fg="#888888")

        self._add_history(f"{elapsed:.0f}ms")

    def _too_slow(self):
        if self.state != "go":
            return
        self.state = "result"
        self.status_var.set("Too slow! Space or click to retry")
        self.status_label.config(fg="#888888")
        self.time_var.set("—")
        self.time_label.config(fg="#888888")
        self.rating_var.set("You missed the lights going out")
        self.rating_label.config(fg="#888888")
        self._add_history("SLOW")

    def _cancel_pending(self):
        # No timers to cancel since we use root.after — lights_out won't fire if state changed
        pass

    def get_rating(self, ms):
        if ms < 150:
            return "🚀 Superhuman — are you cheating?", "#ff00ff"
        elif ms < 200:
            return "⚡ Elite — F1 driver level!", "#00cc44"
        elif ms < 250:
            return "✅ Excellent — better than most!", "#44dd88"
        elif ms < 300:
            return "👍 Good — solid reaction", "#aaffaa"
        elif ms < 400:
            return "Average — keep practicing", "#ffcc00"
        elif ms < 600:
            return "Slow — maybe lay off the DRS button", "#ff9900"
        else:
            return "Very slow — are you on the pit wall?", "#ff4444"

    def _add_history(self, value):
        self.results_history.append(value)
        if len(self.results_history) > 5:
            self.results_history.pop(0)
        self.history_var.set("  |  ".join(self.results_history))


if __name__ == "__main__":
    root = tk.Tk()
    app = F1ReactionTimer(root)
    root.mainloop()
