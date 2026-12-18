"""MIDI QC GUI - lightweight Tkinter front-end for midi_qc.py + midi_compare.py."""
from __future__ import annotations
import os, sys, threading, queue, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    DND_AVAILABLE = True
except ImportError:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    TkinterDnD = tk
    DND_AVAILABLE = False


class App:
    def __init__(self, root):
        self.root = root
        root.title('MIDI Quality Control — v0.3 GUI')
        root.geometry('850x650')
        root.minsize(720, 560)
        self.q = queue.Queue()
        self.running = False

        self.audio = tk.StringVar()
        self.midi_a = tk.StringVar()
        self.midi_b = tk.StringVar()
        self.outdir = tk.StringVar(value=str(Path.home() / 'MIDI_QC_Results'))
        self.tolerance = tk.StringVar(value='50')
        self.velocity = tk.StringVar(value='confidence')
        self.status = tk.StringVar(value='Select one audio file and two MIDI transcriptions.')

        main = ttk.Frame(root, padding=14)
        main.pack(fill='both', expand=True)
        ttk.Label(main, text='MIDI transcription analysis', font=('Segoe UI', 17, 'bold')).pack(anchor='w')
        ttk.Label(main, text='Analyse both MIDI files against the same WAV, then compare their note content.', foreground='#555').pack(anchor='w', pady=(2, 14))

        files = ttk.LabelFrame(main, text='Input files', padding=10)
        files.pack(fill='x')
        self.file_row(files, 'Audio stem (WAV / AIFF / FLAC)', self.audio, self.pick_audio)
        self.file_row(files, 'MIDI transcription A', self.midi_a, self.pick_midi_a)
        self.file_row(files, 'MIDI transcription B', self.midi_b, self.pick_midi_b)
        self.file_row(files, 'Output folder', self.outdir, self.pick_out, folder=True)

        opts = ttk.LabelFrame(main, text='Options', padding=10)
        opts.pack(fill='x', pady=(12, 0))
        ttk.Label(opts, text='MIDI match tolerance:').grid(row=0, column=0, sticky='w')
        ttk.Entry(opts, textvariable=self.tolerance, width=8).grid(row=0, column=1, padx=(8, 4), sticky='w')
        ttk.Label(opts, text='milliseconds').grid(row=0, column=2, sticky='w')
        ttk.Label(opts, text='QC MIDI velocity:').grid(row=0, column=3, padx=(24, 4), sticky='w')
        ttk.Combobox(opts, textvariable=self.velocity, values=('confidence', 'preserve'), state='readonly', width=13).grid(row=0, column=4, sticky='w')

        actions = ttk.Frame(main)
        actions.pack(fill='x', pady=12)
        self.run_btn = ttk.Button(actions, text='Run analysis + comparison', command=self.run)
        self.run_btn.pack(side='left')
        ttk.Button(actions, text='Open output folder', command=self.open_output).pack(side='left', padx=8)
        ttk.Label(actions, text='Drag & drop supported.' if DND_AVAILABLE else 'Drag & drop: install tkinterdnd2 (optional).', foreground='#555').pack(side='right')

        ttk.Label(main, textvariable=self.status).pack(anchor='w', pady=(0, 5))
        logframe = ttk.LabelFrame(main, text='Progress log', padding=8)
        logframe.pack(fill='both', expand=True)
        self.log = tk.Text(logframe, height=16, wrap='word', state='disabled', font=('Consolas', 9))
        scroll = ttk.Scrollbar(logframe, orient='vertical', command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        ttk.Label(main, text='Original WAV and MIDI files are never modified. QC scores are heuristic evidence rankings, not probabilities or automatic keep/delete decisions.', wraplength=800, foreground='#555').pack(anchor='w', pady=(9, 0))

        if DND_AVAILABLE:
            for widget, var in [(self.audio_entry, self.audio), (self.a_entry, self.midi_a), (self.b_entry, self.midi_b), (self.out_entry, self.outdir)]:
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind('<<Drop>>', lambda e, v=var: self.drop_file(e, v))
        root.after(100, self.poll_queue)

    def file_row(self, parent, label, var, command, folder=False):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=4)
        ttk.Label(row, text=label, width=28).pack(side='left')
        entry = ttk.Entry(row, textvariable=var)
        entry.pack(side='left', fill='x', expand=True, padx=7)
        ttk.Button(row, text='Browse…', command=command).pack(side='left')
        if 'Audio stem' in label: self.audio_entry = entry
        elif 'transcription A' in label: self.a_entry = entry
        elif 'transcription B' in label: self.b_entry = entry
        else: self.out_entry = entry

    def pick_audio(self):
        p = filedialog.askopenfilename(filetypes=[('Audio files', '*.wav *.aiff *.aif *.flac'), ('All files', '*.*')])
        if p: self.audio.set(p)
    def pick_midi_a(self): self.pick_midi(self.midi_a)
    def pick_midi_b(self): self.pick_midi(self.midi_b)
    def pick_midi(self, var):
        p = filedialog.askopenfilename(filetypes=[('MIDI files', '*.mid *.midi'), ('All files', '*.*')])
        if p: var.set(p)
    def pick_out(self):
        p = filedialog.askdirectory()
        if p: self.outdir.set(p)
    def drop_file(self, event, var):
        try:
            paths = self.root.tk.splitlist(event.data)
            if paths: var.set(str(Path(paths[0])))
        except Exception as exc: self.log_line(f'Drop error: {exc}')

    def log_line(self, text):
        self.log.configure(state='normal'); self.log.insert('end', text + '\n'); self.log.see('end'); self.log.configure(state='disabled')

    def run(self):
        if self.running: return
        audio, a, b = map(lambda v: Path(v.get().strip().strip('"')) if v.get().strip() else None, (self.audio, self.midi_a, self.midi_b))
        out = Path(self.outdir.get().strip().strip('"'))
        for label, p in [('Audio', audio), ('MIDI A', a), ('MIDI B', b)]:
            if p is None or not p.is_file():
                messagebox.showerror('Missing input', f'Please select a valid {label} file.'); return
        try: tol = float(self.tolerance.get())
        except ValueError:
            messagebox.showerror('Invalid tolerance', 'Enter a number of milliseconds.'); return
        if tol < 0:
            messagebox.showerror('Invalid tolerance', 'Tolerance cannot be negative.'); return
        if a.resolve() == b.resolve():
            messagebox.showerror('Duplicate input', 'Select two different MIDI files to compare.'); return
        self.running = True; self.run_btn.configure(state='disabled'); self.status.set('Running… this may take a few minutes.')
        self.log_line('\n=== New run ===')
        threading.Thread(target=self.worker, args=(audio, a, b, out, tol), daemon=True).start()

    def worker(self, audio, a, b, out, tol):
        try:
            out.mkdir(parents=True, exist_ok=True)
            qc_a = out / 'transcription_A_QC'; qc_b = out / 'transcription_B_QC'; comp = out / 'comparison'
            commands = [
                [sys.executable, str(HERE/'midi_qc.py'), str(audio), str(a), '--out', str(qc_a), '--velocity-mode', self.velocity.get()],
                [sys.executable, str(HERE/'midi_qc.py'), str(audio), str(b), '--out', str(qc_b), '--velocity-mode', self.velocity.get()],
                [sys.executable, str(HERE/'midi_compare.py'), str(a), str(b), '--reference-csv', str(qc_a/f'{a.stem}_analysis.csv'), '--new-csv', str(qc_b/f'{b.stem}_analysis.csv'), '--tolerance-ms', str(tol), '--out', str(comp)],
            ]
            for i, cmd in enumerate(commands, 1):
                self.q.put(('log', f'[{i}/3] ' + ' '.join(cmd)))
                proc = subprocess.Popen(cmd, cwd=str(HERE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
                for line in proc.stdout:
                    self.q.put(('log', line.rstrip()))
                code = proc.wait()
                if code != 0: raise RuntimeError(f'Step {i} failed with exit code {code}. See log above.')
            self.q.put(('done', str(out)))
        except Exception as exc: self.q.put(('error', str(exc)))

    def poll_queue(self):
        try:
            while True:
                kind, value = self.q.get_nowait()
                if kind == 'log': self.log_line(value)
                elif kind == 'done':
                    self.running = False; self.run_btn.configure(state='normal'); self.status.set('Completed successfully.')
                    self.log_line(f'Finished. Results saved in: {value}')
                    messagebox.showinfo('Analysis complete', f'QC analysis and MIDI comparison completed.\n\nResults:\n{value}')
                elif kind == 'error':
                    self.running = False; self.run_btn.configure(state='normal'); self.status.set('Run failed.')
                    self.log_line('ERROR: ' + value); messagebox.showerror('Analysis failed', value)
        except queue.Empty: pass
        self.root.after(100, self.poll_queue)

    def open_output(self):
        p = Path(self.outdir.get())
        if p.exists(): os.startfile(str(p))
        else: messagebox.showinfo('Output folder', 'The output folder will be created when you run an analysis.')


if __name__ == '__main__':
    root = TkinterDnD.Tk() if DND_AVAILABLE else tk.Tk()
    App(root)
    root.mainloop()
