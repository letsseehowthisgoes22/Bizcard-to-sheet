import os, threading, tkinter as tk
from tkinter import filedialog, messagebox

def process_folder(input_dir, output_dir, processed_dir):
    """Process business cards from input_dir, save to output_dir, move originals to processed_dir"""
    import csv
    from datetime import datetime
    from utils.image_preprocess import load_and_rectify
    from utils.ocr import ocr_with_vision_then_tesseract
    from utils.parser import parse_contact_fields
    from utils.sheets import SheetClient
    from utils.dedupe import DedupeCache
    import config
    
    # Ensure directories exist
    os.makedirs(input_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(processed_dir, exist_ok=True)
    
    # Initialize CSV
    csv_path = os.path.join(output_dir, "contacts.csv")
    if not os.path.exists(csv_path):
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Timestamp","Name","Title","Company","Emails","Phones","Address","Website","SourceFile","NeedsReview"])
    
    # Get image files
    files = [os.path.join(input_dir, f) for f in os.listdir(input_dir)
             if f.lower().endswith((".png",".jpg",".jpeg",".tif",".tiff",".heic"))]
    files.sort()
    
    if not files:
        raise Exception("No supported image files found in input directory")
    
    # Initialize Google Sheets client (optional)
    sheet_client = None
    try:
        if os.path.exists(config.GOOGLE_SERVICE_ACCOUNT_JSON):
            sheet_client = SheetClient(config.GOOGLE_SERVICE_ACCOUNT_JSON, config.SHEET_ID, config.SHEET_TAB_NAME)
    except:
        pass  # Continue without sheets
    
    # Initialize dedup cache
    cache = DedupeCache(sheet_client)
    
    # Process files
    for file_path in files:
        try:
            img = load_and_rectify(file_path)
            text, field_conf = ocr_with_vision_then_tesseract(img)
            fields = parse_contact_fields(text)
            needs_review = 0

            # Confidence/validation flags
            if (field_conf is not None and field_conf < config.CONF_THRESHOLD) or \
               (not fields.get("emails") and not fields.get("phones")):
                needs_review = 1

            # Dedup by email/phone
            if not cache.is_dup(fields.get("emails"), fields.get("phones")):
                # Prepare row data
                row = [
                    datetime.utcnow().isoformat(),
                    fields.get("name",""),
                    fields.get("title",""),
                    fields.get("company",""),
                    " ; ".join(fields.get("emails", [])),
                    " / ".join(fields.get("phones", [])),
                    fields.get("address",""),
                    fields.get("website",""),
                    os.path.basename(file_path),
                    needs_review
                ]
                
                # Append to sheet if available
                if sheet_client:
                    try:
                        sheet_client.append_row(row)
                    except:
                        pass  # Continue without sheets
                
                # Add to dedup cache
                cache.add(fields.get("emails"), fields.get("phones"))
                
                # CSV backup
                with open(csv_path, "a", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(row)

            # Move to processed
            dst = os.path.join(processed_dir, os.path.basename(file_path))
            counter = 1
            base_dst = dst
            while os.path.exists(dst):
                name, ext = os.path.splitext(base_dst)
                dst = f"{name}_{counter}{ext}"
                counter += 1
            os.replace(file_path, dst)
            
        except Exception as e:
            print(f"Error processing {file_path}: {e}")
            continue

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CardIngest")
        self.geometry("520x210")
        self.resizable(False, False)
        self.input_var = tk.StringVar(value=os.path.abspath("input"))
        self.output_var = tk.StringVar(value=os.path.abspath("output"))
        self.proc_var = tk.StringVar(value=os.path.abspath("processed"))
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

    def _pick_in(self):  self.input_var.set(filedialog.askdirectory(initialdir=self.input_var.get()) or self.input_var.get())
    def _pick_out(self): self.output_var.set(filedialog.askdirectory(initialdir=self.output_var.get()) or self.output_var.get())
    def _pick_proc(self): self.proc_var.set(filedialog.askdirectory(initialdir=self.proc_var.get()) or self.proc_var.get())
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

def main():
    app = App()
    app.mainloop()

def run_gui():
    app = App()
    app.mainloop()

if __name__ == "__main__":
    main()