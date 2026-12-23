import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from matplotlib.figure import Figure
from cycler import cycler
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.ticker import MaxNLocator, FuncFormatter

ENTRY = re.compile(r'^\s*(\d+)\s+(\d+:[0-5]\d(?:\.\d+)?)\s+([MP])(\d+)\s*$')

def read_log(path):
    entries = []
    events = set()
    for line in path.read_text(encoding='utf-8-sig', errors='replace').splitlines():
        if line.strip() in ('COMPLETEGAME', 'PLAYERLEAVE'):
            events.add(line.strip())
        match = ENTRY.fullmatch(line)
        if not match:
            continue
        level, timestamp, sign, magnitude = match.groups()
        minutes, seconds = timestamp.split(':')
        difficulty = int(magnitude) * (-1 if sign == 'M' else 1)
        entries.append((int(level), int(minutes)*60 + float(seconds), difficulty))
    return entries, events

def matches_filter(events, complete, leave, quit_game):
    return bool((complete and 'COMPLETEGAME' in events) or
                (leave and 'PLAYERLEAVE' in events) or
                (quit_game and not events.intersection({'COMPLETEGAME', 'PLAYERLEAVE'})))

def level_positions(data):
    counts = {}
    seen = {}
    for level, _, _ in data:
        counts[level] = counts.get(level, 0) + 1
    result = []
    for level, _, _ in data:
        seen[level] = seen.get(level, 0) + 1
        result.append(level - 0.5 + seen[level] / (counts[level] + 1))
    return result

def level_time_positions(data):
    """Normalize observed timestamps independently within each level."""
    bounds = {}
    for level, timestamp, _ in data:
        lo, hi = bounds.get(level, (timestamp, timestamp))
        bounds[level] = (min(lo, timestamp), max(hi, timestamp))
    result = []
    for level, timestamp, _ in data:
        lo, hi = bounds[level]
        fraction = (timestamp - lo) / (hi - lo) if hi > lo else 0.5
        result.append(level - 0.5 + fraction)
    return result

def total_time_positions(data):
    """Normalize each playthrough to its last recorded elapsed time."""
    total = max((e[1] for e in data), default=0)
    return [100 * e[1] / total if total > 0 else 0 for e in data]

def entry_percent_positions(data):
    n = len(data)
    return [100 * i / (n - 1) for i in range(n)] if n > 1 else [100] * n

def relative_difficulty(data, baseline):
    return [e[2] - baseline for e in data]

def time_label(value, _):
    return f'{value:g}%'

def elapsed_label(value, _):
    seconds = max(0, int(round(value)))
    return f'{seconds // 60}:{seconds % 60:02d}' 

class App:
    def __init__(self, root):
        self.root = root
        self.folder = None
        self.logs = {}
        root.title('Game Difficulty Analyzer')
        root.geometry('1100x700')
        root.minsize(720, 450)
        top = ttk.Frame(root, padding=10)
        top.pack(fill='x')
        ttk.Button(top, text='Choose folder', command=self.choose).pack(side='left')
        ttk.Button(top, text='Reload', command=self.load).pack(side='left', padx=6)
        ttk.Label(top, text='X-axis:').pack(side='left', padx=(16, 4))
        self.mode = tk.StringVar(value='Number of entries')
        combo = ttk.Combobox(top, textvariable=self.mode, values=['Number of entries', 'Total time', 'Level-Entries', 'Level-Time'], state='readonly', width=20)
        combo.pack(side='left')
        combo.bind('<<ComboboxSelected>>', lambda _: self.draw())
        self.align_percent = tk.BooleanVar(value=True)
        self.align_checkbox = ttk.Checkbutton(top, text='Align to 100%', variable=self.align_percent, command=self.draw)
        self.align_checkbox.pack(side='left', padx=8)
        self.dark = tk.BooleanVar(value=False)
        self.style = ttk.Style(root)
        self.original_theme = self.style.theme_use()
        ttk.Checkbutton(top, text='Dark mode', variable=self.dark, command=self.apply_theme).pack(side='right')
        self.path_label = ttk.Label(root, text='No folder selected', padding=(10, 0))
        self.path_label.pack(fill='x')
        body = ttk.Panedwindow(root, orient='horizontal')
        body.pack(fill='both', expand=True, padx=10, pady=10)
        side = ttk.Frame(body, padding=5)
        chart = ttk.Frame(body)
        body.add(side, weight=1)
        body.add(chart, weight=5)
        ttk.Label(side, text='Log files (select to display)').pack(anchor='w')
        listing = ttk.Frame(side)
        listing.pack(fill='both', expand=True, pady=6)
        self.files = tk.Listbox(listing, selectmode='extended', exportselection=False, width=30)
        scroll = ttk.Scrollbar(listing, orient='vertical', command=self.files.yview)
        self.files.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.files.pack(side='left', fill='both', expand=True)
        self.files.bind('<<ListboxSelect>>', lambda _: self.draw())
        ttk.Button(side, text='Select all', command=self.select_all).pack(fill='x')
        ttk.Button(side, text='Clear selection', command=self.clear).pack(fill='x', pady=4)
        self.legend = tk.BooleanVar(value=True)
        ttk.Checkbutton(side, text='Show legend', variable=self.legend, command=self.draw).pack(anchor='w')
        self.show_complete = tk.BooleanVar(value=True)
        self.show_leave = tk.BooleanVar(value=True)
        self.show_quit = tk.BooleanVar(value=True)
        ttk.Label(side, text='Filters').pack(anchor='w', pady=(10, 2))
        ttk.Checkbutton(side, text='COMPLETEGAME', variable=self.show_complete, command=self.draw).pack(anchor='w')
        ttk.Checkbutton(side, text='PLAYERLEAVE', variable=self.show_leave, command=self.draw).pack(anchor='w')
        ttk.Checkbutton(side, text='QUIT', variable=self.show_quit, command=self.draw).pack(anchor='w')
        self.figure = Figure(figsize=(7, 5), dpi=100, layout='tight')
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, master=chart)
        self.toolbar = toolbar = NavigationToolbar2Tk(self.canvas, chart, pack_toolbar=False)
        toolbar.update()
        toolbar.pack(side='bottom', fill='x')
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        self.status = ttk.Label(root, padding=(10, 5))
        self.status.pack(fill='x')
        self.apply_theme()

    def apply_theme(self):
        dark = self.dark.get()
        bg, panel, fg, border, accent = ('#202124', '#292b30', '#e8eaed', '#50545c', '#385c89') if dark else ('#f0f0f0', '#ffffff', '#202124', '#a0a0a0', '#3478c4')
        self.root.configure(bg=bg)
        self.style.theme_use('clam' if dark else self.original_theme)
        if dark:
            self.style.configure('.', background=bg, foreground=fg, fieldbackground=panel, bordercolor=border, lightcolor=border, darkcolor=border, troughcolor=panel, arrowcolor=fg)
            self.style.configure('TButton', background=panel, foreground=fg)
            self.style.configure('TCombobox', fieldbackground=panel, background=panel, foreground=fg, arrowcolor=fg)
            self.style.map('TCombobox', fieldbackground=[('readonly', panel)], foreground=[('readonly', fg)], selectbackground=[('readonly', panel)], selectforeground=[('readonly', fg)])
            self.style.map('TButton', background=[('pressed', accent), ('active', border)])
            self.style.map('TCheckbutton', background=[('active', panel)], indicatorcolor=[('selected', accent), ('!selected', panel)])
            self.style.configure('TCheckbutton', indicatorbackground=panel, indicatorforeground=fg)
            self.style.configure('Vertical.TScrollbar', background=border, troughcolor=panel, arrowcolor=fg)
        self.root.option_add('*TCombobox*Listbox.background', panel)
        self.root.option_add('*TCombobox*Listbox.foreground', fg)
        self.root.option_add('*TCombobox*Listbox.selectBackground', accent)
        self.root.option_add('*TCombobox*Listbox.selectForeground', '#ffffff')
        self.files.configure(bg=panel, fg=fg, selectbackground=accent, selectforeground='#ffffff', highlightbackground=border, highlightcolor=accent)
        self.canvas.get_tk_widget().configure(bg=panel, highlightthickness=0)
        self.toolbar.configure(bg=bg)
        for widget in self.toolbar.winfo_children():
            try:
                widget.configure(bg=bg, fg=fg)
            except tk.TclError:
                widget.configure(bg=bg)
            if isinstance(widget, (tk.Button, tk.Checkbutton)):
                widget.configure(activebackground=border, activeforeground=fg)
        # Matplotlib chooses contrasting toolbar icons from the button foreground.
        for name, button in self.toolbar._buttons.items():
            if hasattr(button, '_image_file'):
                self.toolbar._set_image_for_button(button)
        self.draw()

    def choose(self):
        folder = filedialog.askdirectory(parent=self.root)
        if folder:
            self.folder = Path(folder)
            self.load()

    def load(self):
        if self.folder is None:
            return
        try:
            paths = sorted((p for p in self.folder.iterdir() if p.is_file() and p.suffix.lower() == '.txt'), key=lambda p: p.name.lower())
        except OSError as exc:
            messagebox.showerror('Folder error', str(exc))
            return
        self.logs = {}
        skipped = []
        for path in paths:
            try:
                data = read_log(path)
                if data[0]:
                    self.logs[path.name] = data
                else:
                    skipped.append(path.name)
            except OSError:
                skipped.append(path.name)
        self.path_label.config(text=str(self.folder))
        self.files.delete(0, tk.END)
        for name in self.logs:
            self.files.insert(tk.END, name)
        self.select_all()
        if skipped:
            messagebox.showwarning('Skipped files', f'{len(skipped)} file(s) could not be read or contained no valid entries:\n' + '\n'.join(skipped[:20]))

    def select_all(self):
        self.files.selection_set(0, tk.END)
        self.draw()

    def clear(self):
        self.files.selection_clear(0, tk.END)
        self.draw()

    def draw(self):
        self.ax.clear()
        dark = self.dark.get()
        bg, panel, fg, grid = ('#202124', '#292b30', '#e8eaed', '#777b84') if dark else ('#ffffff', '#ffffff', '#202124', '#b0b0b0')
        self.figure.set_facecolor(bg)
        self.ax.set_facecolor(panel)
        self.ax.tick_params(colors=fg)
        for spine in self.ax.spines.values():
            spine.set_color(grid)
        if dark:
            self.ax.set_prop_cycle(cycler(color=['#64b5f6', '#ffb74d', '#81c784', '#ef9a9a', '#ce93d8', '#80cbc4', '#fff176', '#f48fb1', '#b0bec5', '#b39ddb']))
        by_time = self.mode.get() == 'Total time'
        by_level_time = self.mode.get() == 'Level-Time'
        by_level = self.mode.get() in ('Level-Entries', 'Level-Time')
        normalized = self.align_percent.get() and not by_level
        self.align_checkbox.configure(state='disabled' if by_level else 'normal')
        names = [self.files.get(i) for i in self.files.curselection()]
        selected_count = len(names)
        names = [name for name in names if matches_filter(
            self.logs[name][1], self.show_complete.get(),
            self.show_leave.get(), self.show_quit.get())]
        count = 0
        for name in names:
            data, _ = self.logs[name]
            if not data:
                continue
            baseline = data[0][2]
            if by_level:
                data = [e for e in data if 1 <= e[0] <= 5]
                data = sorted(data, key=lambda e: (e[0], e[1]))
                x = level_time_positions(data) if by_level_time else level_positions(data)
            else:
                if by_time:
                    x = total_time_positions(data) if normalized else [e[1] for e in data]
                else:
                    x = entry_percent_positions(data) if normalized else list(range(1, len(data)+1))
            if not data:
                continue
            y = relative_difficulty(data, baseline)
            self.ax.plot(x, y, marker='o', markersize=3, linewidth=1.5, label=name)
            count += len(data)
        self.ax.set_title('Difficulty by level (time)' if by_level_time else 'Difficulty by level (entries)' if by_level else 'Difficulty over time' if by_time else 'Difficulty by entry')
        self.ax.set_xlabel('Level (normalized elapsed time)' if by_level_time else 'Level (evenly spaced entries)' if by_level else ('Total elapsed time (%)' if normalized else 'Total elapsed time (mm:ss)') if by_time else ('Entry progression (%)' if normalized else 'Entry number'))
        self.ax.set_ylabel('Difficulty change from first entry')
        self.ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        if by_level:
            self.ax.set_xlim(0.5, 5.5)
            self.ax.set_xticks(range(1, 6), [f'Level {i}' for i in range(1, 6)])
            for boundary in (1.5, 2.5, 3.5, 4.5):
                self.ax.axvline(boundary, color='gray', linestyle='--', linewidth=0.8)
        elif normalized:
            self.ax.set_xlim(0, 100)
            self.ax.set_xticks(range(0, 101, 10))
            self.ax.xaxis.set_major_formatter(FuncFormatter(time_label))
        elif by_time:
            self.ax.set_xlim(left=0)
            self.ax.xaxis.set_major_locator(MaxNLocator(integer=True))
            self.ax.xaxis.set_major_formatter(FuncFormatter(elapsed_label))
        else:
            self.ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        self.ax.title.set_color(fg)
        self.ax.xaxis.label.set_color(fg)
        self.ax.yaxis.label.set_color(fg)
        self.ax.grid(True, color=grid, alpha=.25)
        self.ax.axhline(0, color='gray', linewidth=.8)
        if count and self.legend.get():
            self.ax.legend(fontsize=8, loc='best', facecolor=panel, edgecolor=grid, labelcolor=fg)
        if not count:
            self.ax.text(.5, .5, 'No matching entries' if selected_count else 'Choose a folder and select log files', transform=self.ax.transAxes, ha='center', va='center', color=fg)
        self.status.config(text=f'{len(self.logs)} files loaded | {len(names)} matching | {selected_count-len(names)} filtered | {count} entries displayed')
        self.canvas.draw_idle()

if __name__ == '__main__':
    root = tk.Tk()
    App(root)
    root.mainloop()
