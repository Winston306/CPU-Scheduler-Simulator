import math
import tkinter as tk
from tkinter import ttk, messagebox
from authentication import Authentication
from authorization import JobActionDenied, add_job, eligible_jobs, remove_jobs, set_held


DISPLAY = {
    "FIFO (first in, first out)": "FIFO",
    "SJF (shortest job first)": "SJF",
    "STCF (shortest time-to-completion first)": "STCF",
    "RR (round robin)": "RR",
}

DESCRIPTIONS = {
    "FIFO": "Jobs run to completion in the order they arrive. Simple, but one long "
            "job at the front makes everything behind it wait (the convoy effect).",
    "SJF": "Whenever the CPU is free, run the shortest job that has arrived, all the "
           "way to completion. No preemption: a short job that arrives while a long "
           "one is running must wait for it.",
    "STCF": "Preemptive SJF. Whenever a job arrives, compare it with what is running: "
            "whoever has the least time remaining gets the CPU.",
    "RR": "Each job runs for at most one time slice (the quantum), then goes to the "
          "back of the queue. Great response time, but turnaround gets worse.",
}


def build_slices(jobs, policy, quantum):
    n = len(jobs)
    arrival = {j: a for j, a, _ in jobs}
    rem = {j: l for j, _, l in jobs}
    order = sorted(jobs, key=lambda x: (x[1], x[0]))
    slices = []
    t = 0

    if policy == "FIFO":
        for jid, a, l in order:
            t = max(t, a)
            slices.append([t, t + l, jid, True])
            t += l

    elif policy == "SJF":
        left = list(order)
        while left:
            avail = [x for x in left if x[1] <= t]
            if not avail:
                t = min(x[1] for x in left)
                continue
            pick = min(avail, key=lambda x: (x[2], x[1], x[0]))
            left.remove(pick)
            jid, a, l = pick
            slices.append([t, t + l, jid, True])
            t += l

    elif policy == "STCF":
        unfinished = set(rem)
        while unfinished:
            avail = [j for j in unfinished if arrival[j] <= t]
            if not avail:
                t = min(arrival[j] for j in unfinished)
                continue
            j = min(avail, key=lambda k: (rem[k], arrival[k], k))
            future = [arrival[k] for k in unfinished if arrival[k] > t]
            run = rem[j] if not future else min(rem[j], min(future) - t)
            if slices and slices[-1][2] == j and slices[-1][1] == t and not slices[-1][3]:
                slices[-1][1] = t + run
            else:
                slices.append([t, t + run, j, False])
            rem[j] -= run
            t += run
            if rem[j] == 0:
                slices[-1][3] = True
                unfinished.discard(j)

    elif policy == "RR":
        queue, idx, done = [], 0, 0

        def admit(upto):
            nonlocal idx
            while idx < n and order[idx][1] <= upto:
                queue.append(order[idx][0])
                idx += 1

        admit(0)
        while done < n:
            if not queue:
                t = order[idx][1]
                admit(t)
                continue
            j = queue.pop(0)
            run = min(quantum, rem[j])
            rem[j] -= run
            slices.append([t, t + run, j, rem[j] == 0])
            t += run
            admit(t)
            if rem[j] > 0:
                queue.append(j)
            else:
                done += 1
    return slices


def simulate(jobs, policy, quantum=1):
    if not jobs:
        return None
    jobs = sorted(jobs)
    slices = build_slices(jobs, policy, quantum)
    makespan = slices[-1][1]
    ids = [j for j, _, _ in jobs]
    arrival = {j: a for j, a, _ in jobs}
    length = {j: l for j, _, l in jobs}

    first, finish = {}, {}
    for s, e, j, done in slices:
        first.setdefault(j, s)
        if done:
            finish[j] = e

    stats = []
    for j in ids:
        turnaround = finish[j] - arrival[j]
        stats.append({"jid": j, "arrival": arrival[j], "length": length[j],
                      "response": first[j] - arrival[j],
                      "turnaround": turnaround,
                      "wait": turnaround - length[j]})
    n = len(stats)
    avg = {k: sum(s[k] for s in stats) / n for k in ("response", "turnaround", "wait")}

    running_at = [None] * makespan
    for s, e, j, _ in slices:
        for t in range(s, e):
            running_at[t] = j
    ran = {j: 0 for j in ids}
    last_end = {}
    snaps = []
    for t in range(makespan):
        cur = running_at[t]
        waiting = [j for j in ids if arrival[j] <= t and j != cur and length[j] - ran[j] > 0]
        if policy == "FIFO":
            key = lambda j: (arrival[j], j)
        elif policy == "SJF":
            key = lambda j: (length[j], arrival[j], j)
        elif policy == "STCF":
            key = lambda j: (length[j] - ran[j], arrival[j], j)
        else:
            key = lambda j: (last_end[j], 1, j) if j in last_end else (arrival[j], 0, j)
        waiting.sort(key=key)
        snaps.append({
            "t": t,
            "running": cur,
            "rem": (length[cur] - ran[cur]) if cur is not None else None,
            "ready": [(j, length[j] - ran[j]) for j in waiting],
            "not_arrived": [j for j in ids if arrival[j] > t],
            "finished": [j for j in ids if finish[j] <= t],
        })
        if cur is not None:
            ran[cur] += 1
            last_end[cur] = t + 1

    return {"slices": slices, "stats": stats, "avg": avg, "snaps": snaps,
            "makespan": makespan, "arrival": arrival, "length": length, "ids": ids}



class App:
    PALETTE = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#E45756",
               "#2A9D8F", "#9D755D", "#6C6F7F"]

    def __init__(self, root):
        self.root = root
        self.auth = Authentication()
        root.title("Scheduling Visualizer: FIFO, SJF, STCF, RR")
        root.geometry("1220x840")
        root.minsize(1050, 720)

        self.f_bold = ("Helvetica", 11, "bold")
        self.f_small = ("Helvetica", 9)
        self.f_mid = ("Helvetica", 10)
        self.f_mono = ("Courier", 10)

        self.jobs = {}
        self.next_id = 0
        self.result = None
        self.t = 0
        self.playing = False
        self.after_id = None
        self._ready = False

        self._build_ui()
        self._ready = True
        self.reset()
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.show_login()
        
    def logout(self):
        self.pause()

        for widget in self.root.winfo_children():
            if isinstance(widget, tk.Toplevel):
                widget.destroy()

        self.auth.logout()
        self.user_label.config(text="Not logged in")
        self.job_feedback.set("")
        self.show_login()

    def show_login(self):
        self.root.withdraw()

        login_window = tk.Toplevel(self.root)
        login_window.title("Login")
        login_window.geometry("350x230")
        login_window.resizable(False, False)

        login_window.deiconify()
        login_window.lift()
        login_window.attributes("-topmost", True)
        login_window.focus_force()

        ttk.Label(login_window, text="Username").pack(pady=5)

        username_entry = ttk.Entry(login_window)
        username_entry.pack()

        ttk.Label(login_window, text="Password").pack(pady=5)

        password_entry = ttk.Entry(login_window, show="*")
        password_entry.pack()

        def attempt_login():
            username = username_entry.get()
            password = password_entry.get()

            if self.auth.login(username, password):
                self.user_label.config(
                    text=f"Logged in as: {self.auth.current_user}"
                )
                login_window.destroy()
                self.root.deiconify()
            else:
                messagebox.showerror(
                    "Login Failed",
                    "Invalid username or password",
                    parent=login_window
                )

        ttk.Button(
            login_window,
            text="Login",
            command=attempt_login
        ).pack(pady=15)

        login_window.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        user_bar = ttk.Frame(self.root, padding=10)
        user_bar.pack(fill="x")

        self.user_label = ttk.Label(user_bar, text="Not logged in")
        self.user_label.pack(side="left")

        ttk.Button(
            user_bar,
            text="Logout",
            command=self.logout
        ).pack(side="right")

        top = ttk.Frame(self.root, padding=(10, 8, 10, 2))
        top.pack(fill="x")
        ttk.Label(top, text="Algorithm:").grid(row=0, column=0, sticky="w")
        self.policy_var = tk.StringVar(value=list(DISPLAY)[0])
        cb = ttk.Combobox(top, textvariable=self.policy_var, values=list(DISPLAY),
                          state="readonly", width=40)
        cb.grid(row=0, column=1, padx=(4, 16))
        cb.bind("<<ComboboxSelected>>", lambda e: self.reset())

        ttk.Label(top, text="Quantum (RR only):").grid(row=0, column=2, sticky="e")
        self.quantum_var = tk.StringVar(value="1")
        self.quantum_spin = ttk.Spinbox(top, from_=1, to=50, width=4,
                                        textvariable=self.quantum_var)
        self.quantum_spin.grid(row=0, column=3, padx=(4, 0))
        self.quantum_var.trace_add("write", lambda *a: self.reset())

        self.desc_var = tk.StringVar()
        ttk.Label(top, textvariable=self.desc_var, wraplength=1150, foreground="#444",
                  justify="left").grid(row=1, column=0, columnspan=5, sticky="w", pady=(6, 2))

        bar = ttk.Frame(self.root, padding=(10, 2, 10, 6))
        bar.pack(fill="x")
        self.play_btn = ttk.Button(bar, text="▶ Play", width=9, command=self.toggle_play)
        self.play_btn.pack(side="left")
        ttk.Button(bar, text="◀ Step", width=8, command=lambda: self.step(-1)).pack(side="left", padx=3)
        ttk.Button(bar, text="Step ▶", width=8, command=lambda: self.step(1)).pack(side="left", padx=3)
        ttk.Button(bar, text="⏭ Skip to end", command=self.skip_end).pack(side="left", padx=3)
        ttk.Button(bar, text="⟲ Reset", command=self.reset).pack(side="left", padx=3)
        ttk.Label(bar, text="   Speed (ticks/sec):").pack(side="left")
        self.speed = tk.IntVar(value=3)
        tk.Scale(bar, from_=1, to=30, orient="horizontal", variable=self.speed,
                 length=150, showvalue=True).pack(side="left", padx=4)
        ttk.Button(bar, text="Compare all 4 ▸", command=self.open_compare).pack(side="right")

        body = ttk.PanedWindow(self.root, orient="horizontal")
        body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        left = ttk.Frame(body, padding=6)
        right = ttk.Frame(body, padding=6)
        body.add(left, weight=0)
        body.add(right, weight=1)
        self._build_left(left)

        ttk.Label(right, text="CPU and ready queue", font=self.f_bold).pack(anchor="w")
        self.state_canvas = tk.Canvas(right, height=178, bg="white",
                                      highlightthickness=1, highlightbackground="#ccc")
        self.state_canvas.pack(fill="x", pady=(2, 8))
        self.state_canvas.bind("<Configure>", lambda e: self.draw_state())

        ttk.Label(right, text="Timeline", font=self.f_bold).pack(anchor="w")
        self.gantt = tk.Canvas(right, height=150, bg="white",
                               highlightthickness=1, highlightbackground="#ccc")
        self.gantt.pack(fill="x", pady=(2, 8))
        self.gantt.bind("<Configure>", lambda e: self.draw_gantt())

        lower = ttk.Frame(right)
        lower.pack(fill="both", expand=True)
        lower.columnconfigure(0, weight=1)
        lower.columnconfigure(1, weight=1)
        lower.rowconfigure(1, weight=1)

        ttk.Label(lower, text="Execution trace", font=self.f_bold).grid(row=0, column=0, sticky="w")
        ttk.Label(lower, text="Final statistics", font=self.f_bold).grid(row=0, column=1, sticky="w", padx=(10, 0))

        tf = ttk.Frame(lower)
        tf.grid(row=1, column=0, sticky="nsew", pady=(2, 0))
        self.trace = tk.Text(tf, height=9, width=48, font=self.f_mono, wrap="none",
                             state="disabled", bg="#fafafa")
        sb = ttk.Scrollbar(tf, command=self.trace.yview)
        self.trace.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.trace.pack(side="left", fill="both", expand=True)

        sf = ttk.Frame(lower)
        sf.grid(row=1, column=1, sticky="nsew", padx=(10, 0), pady=(2, 0))
        cols = ("job", "arrival", "length", "response", "turnaround", "wait")
        heads = ("Job", "Arrival", "Length", "Response", "Turnaround", "Wait")
        self.tree_res = ttk.Treeview(sf, columns=cols, show="headings", height=7)
        for c, h in zip(cols, heads):
            self.tree_res.heading(c, text=h)
            self.tree_res.column(c, width=70, anchor="center")
        self.tree_res.tag_configure("avg", font=self.f_bold, background="#e8f0fa")
        self.tree_res.pack(fill="both", expand=True)
        self.note_var = tk.StringVar()
        ttk.Label(sf, textvariable=self.note_var, foreground="#666",
                  font=self.f_small, wraplength=420).pack(anchor="w", pady=(4, 0))

    def _build_left(self, parent):
        ttk.Label(parent, text="Jobs", font=self.f_bold).pack(anchor="w")

        cols = ("job", "arrival", "length", "owner", "status")
        heads = ("Job", "Arrival", "Length", "Owner", "Status")
        widths = (55, 55, 55, 105, 65)
        self.tree_jobs = ttk.Treeview(parent, columns=cols, show="headings", height=10)
        for c, h, width in zip(cols, heads, widths):
            self.tree_jobs.heading(c, text=h)
            self.tree_jobs.column(c, width=width, anchor="center")
        self.tree_jobs.pack(fill="both", expand=True, pady=(6, 0))

        af = ttk.LabelFrame(parent, text="Add one job", padding=6)
        af.pack(fill="x", pady=(8, 4))
        self.f_arr = tk.StringVar(value="0")
        self.f_len = tk.StringVar(value="5")
        ttk.Label(af, text="Arrival").grid(row=0, column=0)
        ttk.Spinbox(af, from_=0, to=200, width=6, textvariable=self.f_arr).grid(row=1, column=0, padx=3)
        ttk.Label(af, text="Length").grid(row=0, column=1)
        ttk.Spinbox(af, from_=1, to=200, width=6, textvariable=self.f_len).grid(row=1, column=1, padx=3)
        ttk.Button(af, text="Add", command=self.on_add).grid(row=1, column=2, padx=6)

        btns = ttk.Frame(parent)
        btns.pack(fill="x")
        ttk.Button(btns, text="Remove selected", command=self.on_remove).pack(side="left")
        ttk.Button(btns, text="Hold",
                   command=lambda: self.on_set_held(True)).pack(side="left", padx=4)
        ttk.Button(btns, text="Release",
                   command=lambda: self.on_set_held(False)).pack(side="left")
        self.job_feedback = tk.StringVar()
        ttk.Label(parent, textvariable=self.job_feedback, wraplength=310,
                  foreground="#a12b25").pack(anchor="w", pady=(4, 0))

    def color(self, jid):
        return self.PALETTE[jid % len(self.PALETTE)]

    @staticmethod
    def _int(var, lo, hi, default):
        try:
            v = int(float(var.get()))
        except (ValueError, tk.TclError):
            return default
        return max(lo, min(hi, v))

    def policy(self):
        return DISPLAY[self.policy_var.get()]

    def quantum(self):
        return self._int(self.quantum_var, 1, 50, 1)

    def refresh_job_table(self):
        selection = self.tree_jobs.selection()
        self.tree_jobs.delete(*self.tree_jobs.get_children())
        for job in self.jobs.values():
            self.tree_jobs.insert("", "end", iid=str(job.jid), values=(
                f"Job {job.jid}", job.arrival, job.length, job.owner,
                "Held" if job.held else "Eligible"))
        self.tree_jobs.selection_set([iid for iid in selection if self.tree_jobs.exists(iid)])

    def on_add(self):
        arrival = self._int(self.f_arr, 0, 200, 0)
        length = self._int(self.f_len, 1, 200, 1)
        if self.apply_job_action(add_job, self.next_id, arrival, length):
            self.next_id += 1

    def on_remove(self):
        ids = [int(iid) for iid in self.tree_jobs.selection()]
        self.apply_job_action(remove_jobs, ids)

    def on_set_held(self, held):
        ids = [int(iid) for iid in self.tree_jobs.selection()]
        self.apply_job_action(set_held, ids, held)

    def apply_job_action(self, action, *args):
        try:
            action(self.jobs, self.auth.current_user, *args)
        except JobActionDenied as error:
            self.job_feedback.set(str(error))
            return False
        self.job_feedback.set("")
        self.refresh_job_table()
        self.reset()
        return True

    def reset(self):
        if not self._ready:
            return
        self.pause()
        pol = self.policy()
        self.desc_var.set(DESCRIPTIONS[pol])
        self.quantum_spin.config(state="normal" if pol == "RR" else "disabled")
        self.result = simulate(eligible_jobs(self.jobs), pol, self.quantum())
        self.t = 0
        self.refresh()

    def last_index(self):
        return len(self.result["snaps"]) - 1 if self.result else 0

    def toggle_play(self):
        if not self.result:
            return
        if self.playing:
            self.pause()
            return
        if self.t >= self.last_index():
            self.t = 0
            self.refresh()
        self.playing = True
        self.play_btn.config(text="⏸ Pause")
        self._loop()

    def _loop(self):
        if not self.playing:
            return
        if self.t < self.last_index():
            self.t += 1
            self.refresh()
            self.after_id = self.root.after(int(1000 / max(1, self.speed.get())), self._loop)
        else:
            self.pause()

    def pause(self):
        self.playing = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.play_btn.config(text="▶ Play")

    def step(self, d):
        if not self.result:
            return
        self.pause()
        self.t = max(0, min(self.last_index(), self.t + d))
        self.refresh()

    def skip_end(self):
        if not self.result:
            return
        self.pause()
        self.t = self.last_index()
        self.refresh()

    def _on_close(self):
        self.pause()
        self.root.destroy()

    def refresh(self):
        self.draw_state()
        self.draw_gantt()
        self.draw_trace()
        self.draw_stats()

    def _box(self, c, x, y, w, h, jid, line1, line2=None):
        if jid is None:
            fill, fg, outline = "#ececec", "#888", "#bbb"
        else:
            fill, fg, outline = self.color(jid), "white", "#333"
        c.create_rectangle(x, y, x + w, y + h, fill=fill, outline=outline)
        if line2 is None:
            c.create_text(x + w / 2, y + h / 2, text=line1, fill=fg, font=self.f_bold)
        else:
            c.create_text(x + w / 2, y + h / 2 - 9, text=line1, fill=fg, font=self.f_bold)
            c.create_text(x + w / 2, y + h / 2 + 9, text=line2, fill=fg, font=self.f_small)

    def draw_state(self):
        c = self.state_canvas
        c.delete("all")
        res = self.result
        W = max(c.winfo_width(), 500)
        if not res:
            message = "All jobs are held." if self.jobs else "Add some jobs on the left to begin."
            c.create_text(W / 2, 80, text=message, fill="#888")
            return
        snap = res["snaps"][self.t]
        title = f"Time = {snap['t']}"
        if self.t >= self.last_index():
            title += f"      ✔ all jobs finished at t = {res['makespan']}"
        c.create_text(10, 14, anchor="w", text=title, font=self.f_bold)

        c.create_text(10, 38, anchor="w", text="CPU", font=self.f_small, fill="#555")
        if snap["running"] is None:
            self._box(c, 10, 48, 130, 46, None, "idle")
        else:
            j = snap["running"]
            self._box(c, 10, 48, 130, 46, j, f"Job {j}", f"{snap['rem']} left")

        names = lambda ids: " ".join(f"J{j}" for j in ids) if ids else "none"
        c.create_text(170, 62, anchor="w", font=self.f_mid, fill="#333",
                      text=f"Not arrived yet:  {names(snap['not_arrived'])}")
        c.create_text(170, 82, anchor="w", font=self.f_mid, fill="#333",
                      text=f"Finished:  {names(snap['finished'])}")

        c.create_text(10, 112, anchor="w", font=self.f_small, fill="#555",
                      text="Ready queue (next to run on the left)")
        queue = snap["ready"]
        bw, gap = 74, 6
        cap = max(1, int((W - 20) // (bw + gap)))
        shown = queue if len(queue) <= cap else queue[:cap - 1]
        x = 10
        for j, rem in shown:
            self._box(c, x, 124, bw, 44, j, f"J{j}", f"{rem} left")
            x += bw + gap
        if len(queue) > len(shown):
            c.create_text(x + 6, 146, anchor="w", font=self.f_bold,
                          text=f"+{len(queue) - len(shown)} more")
        if not queue:
            c.create_text(10, 146, anchor="w", text="(empty)", fill="#999")

    def draw_gantt(self):
        c = self.gantt
        c.delete("all")
        res = self.result
        W = max(c.winfo_width(), 500)
        if not res:
            return
        N = res["makespan"]
        left, right, top, bh = 20, 24, 62, 40
        px = (W - left - right) / max(N, 1)

        def x(tt):
            return left + tt * px

        c.create_rectangle(left, top, x(N), top + bh, fill="#f6f6f6", outline="#ddd")
        axis_y = top + bh + 14
        step = max(1, math.ceil(30 / px))
        for tt in range(0, N + 1, step):
            c.create_line(x(tt), top + bh, x(tt), top + bh + 5, fill="#888")
            c.create_text(x(tt), axis_y, text=str(tt), font=self.f_small, fill="#555")

        groups = {}
        for j in res["ids"]:
            groups.setdefault(res["arrival"][j], []).append(j)
        for idx, (arr, js) in enumerate(sorted(groups.items())):
            ly = top - 12 - (idx % 3) * 14
            c.create_line(x(arr), ly, x(arr), top, fill="#999", dash=(3, 3))
            label = " ".join(f"J{j}" for j in js) if len(js) <= 4 else f"J{js[0]}..J{js[-1]}"
            c.create_text(x(arr) + 2, ly, anchor="w", text=f"▼ {label}",
                          font=self.f_small, fill="#333")

        for s, e, j, done in res["slices"]:
            if s > self.t:
                continue
            e2 = min(e, self.t + 1)
            c.create_rectangle(x(s), top, x(e2), top + bh, fill=self.color(j),
                               outline="white", width=2)
            if (e2 - s) * px >= 22:
                c.create_text((x(s) + x(e2)) / 2, top + bh / 2, text=f"J{j}",
                              fill="white", font=self.f_bold)

        cx = x(self.t + 1)
        c.create_line(cx, top - 4, cx, top + bh + 4, fill="#d62728", width=2)

    def draw_trace(self):
        res = self.result
        self.trace.config(state="normal")
        self.trace.delete("1.0", "end")
        if res:
            prev_end = 0
            for s, e, j, done in res["slices"]:
                if s > self.t:
                    break
                if s > prev_end:
                    self.trace.insert("end", "[ time %3d ] CPU idle for %.2f secs\n"
                                      % (prev_end, s - prev_end))
                line = "[ time %3d ] Run job %d for %.2f secs" % (s, j, e - s)
                if done:
                    line += " ( DONE at %.2f )" % e
                self.trace.insert("end", line + "\n")
                prev_end = e
            self.trace.see("end")
        self.trace.config(state="disabled")

    def draw_stats(self):
        self.tree_res.delete(*self.tree_res.get_children())
        res = self.result
        if not res:
            self.note_var.set("")
            return
        if self.t < self.last_index():
            self.note_var.set("Try working out response, turnaround, and wait yourself first. "
                              "The answers appear when the run reaches the end "
                              "(or press ⏭ Skip to end).")
            return
        for s in res["stats"]:
            self.tree_res.insert("", "end", values=(
                f"Job {s['jid']}", s["arrival"], s["length"],
                "%.2f" % s["response"], "%.2f" % s["turnaround"], "%.2f" % s["wait"]))
        a = res["avg"]
        self.tree_res.insert("", "end", tags=("avg",), values=(
            "Average", "", "", "%.2f" % a["response"], "%.2f" % a["turnaround"],
            "%.2f" % a["wait"]))
        self.note_var.set("Response = first run - arrival.   Turnaround = finish - arrival.   "
                          "Wait = turnaround - length.")

    def open_compare(self):
        jobs = eligible_jobs(self.jobs)
        if not jobs:
            message = "Release a held job to compare schedules." if self.jobs else "Add some jobs first."
            messagebox.showinfo("Compare", message, parent=self.root)
            return
        q = self.quantum()
        metrics = ["Avg response", "Avg turnaround", "Avg wait"]
        keys = ["response", "turnaround", "wait"]
        names = list(DISPLAY.values())
        data = {}
        for pol in names:
            r = simulate(jobs, pol, q)
            data[pol] = [r["avg"][k] for k in keys]

        win = tk.Toplevel(self.root)
        win.title("Compare all four algorithms")
        win.geometry("760x520")
        ttk.Label(win, font=self.f_bold, padding=8,
                  text=f"Same jobs, every algorithm   (RR quantum = {q})").pack(anchor="w")

        tree = ttk.Treeview(win, columns=["Algorithm"] + metrics, show="headings", height=4)
        for c in ["Algorithm"] + metrics:
            tree.heading(c, text=c)
            tree.column(c, width=150, anchor="center")
        for pol in names:
            tree.insert("", "end", values=[pol] + ["%.2f" % v for v in data[pol]])
        tree.pack(fill="x", padx=8)

        pick = ttk.Frame(win, padding=(8, 10, 8, 2))
        pick.pack(fill="x")
        ttk.Label(pick, text="Bar chart of:").pack(side="left")
        mvar = tk.StringVar(value=metrics[0])
        mcb = ttk.Combobox(pick, textvariable=mvar, values=metrics, state="readonly", width=18)
        mcb.pack(side="left", padx=6)
        ttk.Label(pick, text="(green = lowest, which is best)", foreground="#666").pack(side="left")

        cv = tk.Canvas(win, bg="white", highlightthickness=1, highlightbackground="#ccc")
        cv.pack(fill="both", expand=True, padx=8, pady=8)

        def draw_bars(*_):
            cv.delete("all")
            idx = metrics.index(mvar.get())
            vals = [(p, data[p][idx]) for p in names]
            best = min(v for _, v in vals)
            vmax = max(v for _, v in vals) or 1
            Wc = max(cv.winfo_width(), 500)
            lft, rgt, top, rowh = 80, 70, 20, 50
            for i, (p, v) in enumerate(vals):
                y = top + i * rowh
                cv.create_text(lft - 10, y + 15, anchor="e", text=p, font=self.f_bold)
                bw = (Wc - lft - rgt) * v / vmax
                col = "#2A9D8F" if abs(v - best) < 1e-9 else "#4C78A8"
                cv.create_rectangle(lft, y, lft + max(bw, 1), y + 30, fill=col, outline="")
                cv.create_text(lft + bw + 6, y + 15, anchor="w", text="%.2f" % v, font=self.f_mid)

        mcb.bind("<<ComboboxSelected>>", draw_bars)
        cv.bind("<Configure>", draw_bars)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
