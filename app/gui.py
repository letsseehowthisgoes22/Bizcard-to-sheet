import os, threading, tkinter as tk
from tkinter import filedialog, messagebox
from app.main import process_folder

DEFAULT_BASE = os.path.expanduser("~/Desktop/bizcard-to-sheet")

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CardIngest")
        self.geometry("520x210")
        self.resizable(False, False)
        self.input_var = tk.StringVar(value=os.path.join(DEFAULT_BASE, "input"))
        self.output_var = tk.StringVar(value=os.path.join(DEFAULT_BASE, "output"))
        self.proc_var = tk.StringVar(value=os.path.join(DEFAULT_BASE, "processed"))
        self.status = tk.StringVar(value="Select an input folder and click Process")
        self._build()

    def _build(self):
        pad = {"padx":10, "pady":6}
        tk.Label(self, text="Input folder:").grid(row=0, column=0, sticky="e", **pad)
        tk.Entry(self, textvariable=self.input_var, width=48).grid(row=0, column=1, **pad)
        tk.Button(self, text="Browse", command=self._pick_in).grid(row=0, column=2, **pad)

        tk.Label(self, text="Output folder:").grid(row=1, column=0, sticky="e", **pad)
        tk.Entry(self, textvariable=self.output_var, width=48).grid(row=1, column=1, **pad)
        tk.Button(self, text="Browse", command=self._pick_out).grid(row=1, column=2, **pad)

        tk.Label(self, text="Processed folder:").grid(row=2, column=0, sticky="e", **pad)
        tk.Entry(self, textvariable=self.proc_var, width=48).grid(row=2, column=1, **pad)
        tk.Button(self, text="Browse", command=self._pick_proc).grid(row=2, column=2, **pad)

        self.run_btn = tk.Button(self, text="Process Business Cards", command=self._run)
        self.run_btn.grid(row=3, column=1, **pad)

        tk.Label(self, textvariable=self.status, fg="#666").grid(row=4, column=0, columnspan=3, **pad)

        self.open_btn = tk.Button(self, text="Open Output", state="disabled", command=self._open_out)
        self.open_btn.grid(row=5, column=1, **pad)

    def _pick_in(self):  self.input_var.set(filedialog.askdirectory(initialdir=self.input_var.get() or DEFAULT_BASE) or self.input_var.get())
    def _pick_out(self): self.output_var.set(filedialog.askdirectory(initialdir=self.output_var.get() or DEFAULT_BASE) or self.output_var.get())
    def _pick_proc(self): self.proc_var.set(filedialog.askdirectory(initialdir=self.proc_var.get() or DEFAULT_BASE) or self.proc_var.get())
    def _open_out(self):
        p = self.output_var.get()
        if os.path.isdir(p):
            os.system(f'open "{p}"')

    def _run(self):
        self.run_btn.config(state="disabled")
        self.open_btn.config(state="disabled")
        self.status.set("Processing… please wait")
        def work():
            try:
                process_folder(self.input_var.get(), self.output_var.get(), self.proc_var.get())
                self.status.set("Done. Output written to contacts.csv")
                self.open_btn.config(state="normal")
                csv_path = os.path.join(self.output_var.get(), "contacts.csv")
                if os.path.exists(csv_path):
                    os.system(f'open "{csv_path}"')
                messagebox.showinfo("CardIngest", "Processing complete.")
            except Exception as e:
                self.status.set(f"Error: {e}")
                messagebox.showerror("CardIngest", str(e))
            finally:
                self.run_btn.config(state="normal")
        threading.Thread(target=work, daemon=True).start()

def run_gui():
    app = App()
    app.mainloop()
