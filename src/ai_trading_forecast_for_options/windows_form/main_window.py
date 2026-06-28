from __future__ import annotations

import os
import shutil
import sys
import threading
import traceback
from pathlib import Path
import tkinter as tk

from ai_trading_forecast_for_options.config.notices import DATA_SOURCE_NOTICE_BODY, DATA_SOURCE_NOTICE_TITLE
from ai_trading_forecast_for_options.config.symbols import OPTIONABLE_SYMBOLS


APP_TITLE = "AI Trading Forecast for Options"
APP_SUBTITLE = "Forecasts, option-chain filters, strategy scenarios, and paper-trading reports for options traders"
ttk = None


class TradingForecastApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__(useTk=False)
        tk_dir = Path(sys.prefix) / "tcl" / "tk8.6"
        if tk_dir.exists():
            self.tk.call("lappend", "auto_path", str(tk_dir))
        self.loadtk()
        global ttk
        from tkinter import ttk as ttk_module

        ttk = ttk_module
        self.title(APP_TITLE)
        self.geometry("1120x760")
        self.minsize(960, 640)
        self.configure(bg="#f5f7fb")
        self.last_result = None
        self._text_tabs: dict[str, tk.Text] = {}
        self._build_style()
        self._build_menu()
        self._build_layout()

    def _build_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f5f7fb")
        style.configure("Header.TLabel", background="#f5f7fb", foreground="#0b2545", font=("Segoe UI", 18, "bold"))
        style.configure("Subheader.TLabel", background="#f5f7fb", foreground="#475569", font=("Segoe UI", 10))
        style.configure("TLabel", background="#f5f7fb", foreground="#172033", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 8))
        style.configure("Accent.TButton", background="#0b5cad", foreground="white")
        style.map("Accent.TButton", background=[("active", "#084b8e")])
        style.configure("TNotebook", background="#f5f7fb", borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10), padding=(12, 6))

    def _build_menu(self) -> None:
        menu = tk.Menu(self)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="About", command=self._show_about)
        menu.add_cascade(label="Help", menu=help_menu)
        self.config(menu=menu)

    def _build_layout(self) -> None:
        container = ttk.Frame(self, padding=18)
        container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(container, text=APP_TITLE, style="Header.TLabel").pack(anchor=tk.W)
        ttk.Label(container, text=APP_SUBTITLE, style="Subheader.TLabel").pack(anchor=tk.W, pady=(2, 14))

        controls = ttk.Frame(container)
        controls.pack(fill=tk.X, pady=(0, 12))

        ttk.Label(controls, text="Underlying").pack(side=tk.LEFT, padx=(0, 6))
        self.symbol_var = tk.StringVar(value=OPTIONABLE_SYMBOLS[0])
        self.symbol_combo = ttk.Combobox(controls, textvariable=self.symbol_var, values=OPTIONABLE_SYMBOLS, width=16, state="readonly")
        self.symbol_combo.pack(side=tk.LEFT, padx=(0, 14))

        ttk.Label(controls, text="Custom symbol").pack(side=tk.LEFT, padx=(0, 6))
        self.custom_symbol_var = tk.StringVar()
        custom_entry = ttk.Entry(controls, textvariable=self.custom_symbol_var, width=22)
        custom_entry.pack(side=tk.LEFT, padx=(0, 14))

        self.run_button = ttk.Button(controls, text="Run Full Analysis", style="Accent.TButton", command=self._run_analysis)
        self.run_button.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(controls, text="Open Output Folder", command=self._open_output_folder).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(controls, text="Export Report", command=self._export_report).pack(side=tk.LEFT)

        status_frame = ttk.Frame(container)
        status_frame.pack(fill=tk.X, pady=(0, 12))
        self.progress = ttk.Progressbar(status_frame, mode="indeterminate")
        self.progress.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.status_var = tk.StringVar(value="Ready. Choose a symbol and run analysis.")
        ttk.Label(status_frame, textvariable=self.status_var).pack(side=tk.RIGHT)

        self.notebook = ttk.Notebook(container)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        for tab_name in [
            "Structure Profile",
            "Setup Profile",
            "Execution Profile",
            "Indicators",
            "Setup Score",
            "Option Chain",
            "Paper Strategy",
            "Risk / Guardrails",
            "Forecast Summary",
            "Generated Files",
        ]:
            self._add_text_tab(tab_name)

        footer = ttk.Label(
            container,
            text="Educational and paper-trading tool only. No broker connection, live order placement, or guaranteed outcome claims.",
            style="Subheader.TLabel",
        )
        footer.pack(anchor=tk.W, pady=(10, 0))

    def _add_text_tab(self, name: str) -> None:
        frame = ttk.Frame(self.notebook, padding=8)
        scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL)
        text = tk.Text(frame, wrap="word", font=("Consolas", 10), relief="flat", bg="#ffffff", fg="#111827", yscrollcommand=scrollbar.set)
        scrollbar.configure(command=text.yview)
        text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text.insert(tk.END, "Run an analysis to populate this panel.")
        text.configure(state="disabled")
        self._text_tabs[name] = text
        self.notebook.add(frame, text=name)

    def _selected_symbol(self) -> str:
        custom = self.custom_symbol_var.get().strip()
        return custom if custom else self.symbol_var.get().strip()

    def _run_analysis(self) -> None:
        symbol = self._selected_symbol()
        if not symbol:
            from tkinter import messagebox

            messagebox.showwarning(APP_TITLE, "Please choose or type a symbol.")
            return
        self.run_button.configure(state="disabled")
        self.progress.start(10)
        self.status_var.set(f"Running analysis for {symbol}...")
        self._set_all_tabs("Analysis is running. This may take a moment while underlying and option-chain data are loaded.")
        thread = threading.Thread(target=self._run_worker, args=(symbol,), daemon=True)
        thread.start()

    def _run_worker(self, symbol: str) -> None:
        try:
            self._prepare_analysis_runtime()
            from ai_trading_forecast_for_options.analysis.engine import run_full_analysis

            result = run_full_analysis(symbol)
            self.after(0, self._analysis_complete, result)
        except Exception as exc:
            error_text = f"{exc}\n\n{traceback.format_exc()}"
            self.after(0, self._analysis_failed, error_text)

    def _prepare_analysis_runtime(self) -> None:
        cache_dir = Path("outputs") / "_matplotlib_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("MPLCONFIGDIR", str(cache_dir))

    def _analysis_complete(self, result) -> None:
        self.last_result = result
        self.progress.stop()
        self.run_button.configure(state="normal")
        self.status_var.set(f"Completed {result.symbol}. Output: {result.output_dir}")
        self._populate_tabs(result)

    def _analysis_failed(self, error_text: str) -> None:
        from tkinter import messagebox

        self.progress.stop()
        self.run_button.configure(state="normal")
        self.status_var.set("Analysis failed. See details in the active tab.")
        self._set_tab("Structure Profile", error_text)
        messagebox.showerror(APP_TITLE, "Analysis failed. Check the Structure Profile tab for details.")

    def _populate_tabs(self, result) -> None:
        profile_sections = {row["profile"]: row for row in result.profile_rows}
        self._set_tab("Structure Profile", self._format_profile(profile_sections.get("Structure Profile"), result))
        self._set_tab("Setup Profile", self._format_profile(profile_sections.get("Setup Profile"), result))
        self._set_tab("Execution Profile", self._format_profile(profile_sections.get("Execution Profile"), result))
        self._set_tab("Indicators", self._format_rows(result.indicator_rows))
        self._set_tab("Setup Score", self._format_rows(result.setup_risk_rows))
        self._set_tab("Option Chain", self._format_option_chain(result))
        self._set_tab("Paper Strategy", self._format_dict(result.decision_summary.get("option_plan", {})))
        self._set_tab("Risk / Guardrails", self._format_guardrails(result))
        self._set_tab("Forecast Summary", self._format_rows(result.module_rows))
        self._set_tab("Generated Files", "\n".join(result.generated_files))

    def _format_profile(self, row, result) -> str:
        if not row:
            return "Profile was not generated."
        lines = [f"Symbol: {result.symbol}", f"Asset class: {result.asset_class}"]
        lines.extend(f"{key}: {value}" for key, value in row.items())
        if result.warnings:
            lines.append("\nWarnings:")
            lines.extend(f"- {warning}" for warning in result.warnings)
        return "\n".join(lines)

    def _format_rows(self, rows) -> str:
        if not rows:
            return "No rows generated."
        blocks = []
        for idx, row in enumerate(rows, 1):
            blocks.append(f"Row {idx}")
            blocks.extend(f"  {key}: {value}" for key, value in row.items())
        return "\n".join(blocks)

    def _format_dict(self, payload) -> str:
        if not payload:
            return "No data generated."
        return "\n".join(f"{key}: {value}" for key, value in payload.items())

    def _format_option_chain(self, result) -> str:
        quality = result.decision_summary.get("chain_quality", {})
        rows = result.decision_summary.get("option_plan", {})
        blocks = ["Option Chain Quality", self._format_dict(quality), "", "Selected Strategy Snapshot", self._format_dict(rows)]
        if result.warnings:
            blocks.extend(["", "Warnings:"])
            blocks.extend(f"- {warning}" for warning in result.warnings)
        return "\n".join(blocks)

    def _format_guardrails(self, result) -> str:
        guardrails = result.decision_summary.get("guardrails", [])
        if not guardrails:
            return "No guardrails generated."
        return self._format_rows(guardrails)

    def _set_all_tabs(self, content: str) -> None:
        for tab in self._text_tabs:
            self._set_tab(tab, content)

    def _set_tab(self, tab: str, content: str) -> None:
        text = self._text_tabs[tab]
        text.configure(state="normal")
        text.delete("1.0", tk.END)
        text.insert(tk.END, content)
        text.configure(state="disabled")

    def _open_output_folder(self) -> None:
        folder = Path(self.last_result.output_dir) if self.last_result else Path("outputs")
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(folder)

    def _export_report(self) -> None:
        from tkinter import filedialog, messagebox

        if not self.last_result:
            messagebox.showinfo(APP_TITLE, "Run an analysis before exporting a report.")
            return
        source = Path(self.last_result.docx_report_path or self.last_result.report_path)
        default_extension = ".docx" if source.suffix.lower() == ".docx" else ".md"
        filetypes = [("Word documents", "*.docx"), ("Markdown files", "*.md"), ("All files", "*.*")]
        target = filedialog.asksaveasfilename(
            title="Export Report",
            defaultextension=default_extension,
            filetypes=filetypes,
            initialfile=source.name,
        )
        if not target:
            return
        shutil.copy2(source, target)
        messagebox.showinfo(APP_TITLE, f"Report exported to:\n{target}")

    def _show_about(self) -> None:
        from tkinter import messagebox

        messagebox.showinfo(
            APP_TITLE,
            f"{APP_TITLE}\n\n{APP_SUBTITLE}\n\n"
            "This app generates analysis, scenarios, charts, CSV files, and JSON summaries for learning and practice. "
            "It does not include broker login, live order submission, or automated live trading. "
            "Options examples are for education, research, simulation, and paper trading only.\n\n"
            f"{DATA_SOURCE_NOTICE_TITLE}\n\n{DATA_SOURCE_NOTICE_BODY}",
        )
