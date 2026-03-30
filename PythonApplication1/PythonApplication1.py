"""
WIKI  —  Offline Knowledge Engine
Version 3.2  ·  Phosphor Edition  ·  Launch Release
"""

from datetime import datetime
from typing import Dict, List, Tuple

# split modules
from . import ui
from . import db

import os
import sys
import re
import time
import textwrap
import difflib
import random
import json
import shutil
import logging
try:
    import readline  # optional; may not be available on Windows
except Exception:
    readline = None

# ══════════════════════════════════════════════════════════════════════
# Reuse UI and DB helpers from modules
from ui import *
from db import load_db, save_db, backup_db, DEFAULT_DB

# ══════════════════════════════════════════════════════════════════════
#  WIKI ENGINE
# ══════════════════════════════════════════════════════════════════════
class OfflineWiki:

    def __init__(self, db_file: str = None):
        # Allow DB file override via environment variable
        self.db_file = db_file or os.environ.get("WIKI_DB_FILE", "wiki_database.json")
        self.articles = self._load_db()
        self.history: List[str] = []
        self.read_count: Dict[str, int] = {}
        self.t0 = datetime.now()
        try:
            self.W = min(shutil.get_terminal_size().columns, 96)
        except Exception:
            self.W = 80
        # Setup logging
        logging.basicConfig(
            filename=os.environ.get("WIKI_LOG_FILE", "wiki.log"),
            level=logging.INFO,
            format="%(asctime)s %(levelname)s: %(message)s",
        )
        self.logger = logging.getLogger("wiki")

        # Colors: disable if requested or if not a TTY
        self._setup_colors()

        # Optional readline support for tab completion & history
        self._setup_readline()

    # ─── DATABASE ────────────────────────────────────────────────────
    def _load_db(self) -> dict:
        if os.path.exists(self.db_file):
            try:
                with open(self.db_file, encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                # Backup corrupted file
                backup = self.db_file + ".corrupt_" + datetime.now().strftime("%Y%m%d%H%M%S")
                try:
                    shutil.copy2(self.db_file, backup)
                    print(f"\n  {C.RED}{C.BOLD}[ ERR  ]{C.END}  {C.RED}Database corrupted. Backup saved as {backup}{C.END}\n")
                    self.logger.exception("Database corrupted on load; backup saved: %s", backup)
                except Exception:
                    print(f"\n  {C.RED}{C.BOLD}[ ERR  ]{C.END}  {C.RED}Database corrupted and could not be backed up.{C.END}\n")
                    self.logger.exception("Database corrupted and backup failed: %s", self.db_file)
        data = dict(DEFAULT_DB)
        self._save_db(data)
        return data

    def _save_db(self, data: dict = None):
        # Atomic write: write to temp file then move
        temp_file = self.db_file + ".tmp"
        try:
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(data if data is not None else self.articles, f, indent=4)
            os.replace(temp_file, self.db_file)
        except Exception as e:
            print(f"\n  {C.RED}{C.BOLD}[ ERR  ]{C.END}  {C.RED}Failed to save database: {e}{C.END}\n")
            try:
                self.logger.exception("Failed to save database: %s", e)
            except Exception:
                pass

    # ─── TERMINAL ────────────────────────────────────────────────────
    @staticmethod
    def cls():
        os.system("cls" if os.name == "nt" else "clear")

    def _tw(self, text: str, delay: float = 0.008):
        """Typewriter — prints one character at a time. Can be disabled with env var WIKI_NO_TW."""
        if os.environ.get("WIKI_NO_TW", "0") == "1":
            print(text)
            return
        for ch in text:
            sys.stdout.write(ch)
            sys.stdout.flush()
            time.sleep(delay)
        print()

    def _setup_colors(self):
        # Disable ANSI color if requested or if stdout is not a TTY
        no_color = os.environ.get("WIKI_NO_COLOR", "0") == "1" or not sys.stdout.isatty()
        if no_color:
            for attr in ("A1", "A2", "A3", "GRN", "RED", "WHT", "BOLD", "DIM", "END"):
                setattr(C, attr, "")

    def _setup_readline(self):
        if readline is None:
            return
        histfile = os.path.join(os.path.expanduser("~"), ".wiki_history")
        try:
            readline.read_history_file(histfile)
        except Exception:
            pass

        def completer(text, state):
            options = ["list", "add", "delete", "random", "history", "help", "clear", "exit", "quit", "backup", "restore", "export", "import"]
            # include keys and categories
            options += list(self.articles.keys())
            options += list({d["category"] for d in self.articles.values()})
            matches = [s for s in options if s.startswith(text)]
            try:
                return matches[state]
            except IndexError:
                return None

        readline.set_completer(completer)
        readline.parse_and_bind("tab: complete")

        # Save history on exit
        import atexit
        try:
            atexit.register(lambda: readline.write_history_file(histfile))
        except Exception:
            pass

    def _wrap(self, text: str, pad: int) -> List[str]:
        """Wrap content text to fit inside a box_row of the given pad."""
        w       = self.W - 2 - pad * 2 - 1        # -1 safety margin
        wrapper = textwrap.TextWrapper(width=w)
        lines   = []
        for para in text.split("\n"):
            if para.strip() == "":
                lines.append("")
            else:
                lines.extend(wrapper.wrap(para) or [""])
        return lines

    def _snippet(self, key: str, length: int = 72) -> str:
        """First non-empty line of an article, trimmed to length."""
        content = self.articles.get(key, {}).get("content", "")
        for line in content.split("\n"):
            stripped = line.strip()
            if stripped:
                return stripped[:length] + ("…" if len(stripped) > length else "")
        return ""

    # ─── STATUS TAGS  (each prints exactly one blank line before & after)
    def _ok  (self, m: str): print(f"\n  {C.GRN}{C.BOLD}[  OK  ]{C.END}  {C.A1}{m}{C.END}\n")
    def _err (self, m: str): print(f"\n  {C.RED}{C.BOLD}[ ERR  ]{C.END}  {C.RED}{m}{C.END}\n")
    def _info(self, m: str): print(f"\n  {C.A3}{C.BOLD}[ INFO ]{C.END}  {C.A3}{m}{C.END}\n")

    # ─── LAUNCH SPLASH ───────────────────────────────────────────────
    def _splash(self):
        """Full-screen version stamp shown once on first launch."""
        W = self.W
        self.cls()
        print("\n")
        print(heavy_line(W))
        print()

        # Centred WIKI block letters
        bw  = max(vlen(l) for l in _BANNER)
        pad = max(0, (W - bw) // 2)
        for line in _BANNER:
            print(" " * pad + C.A1 + C.BOLD + line + C.END)

        print()
        print(C.A1 + centre(_VERSION, W) + C.END)
        print()
        print(C.A3 + centre("Offline Knowledge Engine  ·  Open Source Terminal Project", W) + C.END)
        print(C.A3 + centre(f"Session date: {datetime.now().strftime('%d %B %Y')}", W) + C.END)
        print()
        print(heavy_line(W))
        print()

        # Typewrite a brief initialising line
        init_msg = centre(f"{C.A2}Initialising WIKI engine …{C.END}", W)
        self._tw(init_msg, delay=0.025)
        time.sleep(0.3)

        # Press any key prompt
        pak = centre(
            f"{C.A3}[ {C.END}{C.A1}{C.BOLD} PRESS ANY KEY TO CONTINUE {C.END}{C.A3}]{C.END}",
            W,
        )
        print(pak)
        print()
        _any_key()

    # ─── BOOT SEQUENCE ───────────────────────────────────────────────
    def _boot(self):
        W    = self.W
        rows = [
            ("BIOS", f"Phosphor CRT Interface v3.2 {'.' * 20} PASS"),
            ("MEM",  f"Memory check {random.randint(512, 640)}K {'.' * 26} OK"),
            ("FS",   f"Loading  [{self.db_file}] {'.' * max(2, 32 - len(self.db_file))} READY"),
            ("IDX",  f"Indexed  {len(self.articles)} article(s) {'.' * 24} DONE"),
            ("SYS",  f"WIKI engine {'.' * 29} ONLINE"),
        ]
        print()
        for tag, msg in rows:
            self._tw(
                f"  {C.A3}[{C.END}{C.A1}{C.BOLD}{tag:>4}{C.END}{C.A3}]{C.END}"
                f"  {C.A2}{msg}{C.END}",
                delay=0.007,
            )
            time.sleep(0.03)

        # Progress bar
        print()
        bar_w = min(W - 4, 52)
        sys.stdout.write(f"  {C.A3}  Loading ")
        sys.stdout.flush()
        sys.stdout.write(C.A1)
        for _ in range(bar_w):
            sys.stdout.write("█")
            sys.stdout.flush()
            time.sleep(0.016)
        sys.stdout.write(C.END)
        print(f"  {C.GRN}{C.BOLD}DONE{C.END}")
        print()
        time.sleep(0.15)

    # ─── BANNER ──────────────────────────────────────────────────────
    def _banner(self):
        W  = self.W
        bw = max(vlen(l) for l in _BANNER)
        self.cls()
        print()
        pad = max(0, (W - bw) // 2)
        for line in _BANNER:
            print(" " * pad + C.A1 + C.BOLD + line + C.END)
        print()
        print(scan_line(W))
        print(C.A3 + centre(_TAGLINE,  W) + C.END)
        print(C.A3 + centre(_SUBTITLE, W) + C.END)
        print(scan_line(W))
        print()

    # ─── STATS PANEL ─────────────────────────────────────────────────
    def _stats(self):
        W    = self.W
        cats: Dict[str, int] = {}
        wds  = 0
        for d in self.articles.values():
            cats[d["category"]] = cats.get(d["category"], 0) + 1
            wds += len(d["content"].split())
        avg_rt  = max(1, (wds // max(len(self.articles), 1)) // 200)
        now_str = datetime.now().strftime("%d %b %Y   ·   %H:%M:%S")

        # ── System info ──────────────────────────────────────────────
        print(box_top(W, "SYSTEM  STATUS"))
        print(box_row2(W,
            left  = f"  {C.A3}SESSION STARTED{C.END}",
            right = f"{C.A1}{now_str}{C.END}",
        ))
        print(box_row2(W,
            left  = f"  {C.A3}DATABASE{C.END}",
            right = f"{C.A1}{self.db_file}{C.END}",
        ))
        print(box_div(W))

        # ── Four-column stat row ──────────────────────────────────────
        col_w = (W - 2) // 4
        def stat_col(val: str, lbl: str) -> str:
            block    = val + "  " + lbl
            lpad     = max(0, (col_w - len(block)) // 2)
            rpad     = max(0, col_w - lpad - len(block))
            return (
                " " * lpad
                + C.A1 + C.BOLD + val + C.END
                + "  "
                + C.A3 + lbl + C.END
                + " " * rpad
            )
        row = (
            stat_col(str(len(self.articles)), "ARTICLES")
            + stat_col(str(len(cats)),        "CATEGORIES")
            + stat_col(f"{wds:,}",            "WORDS")
            + stat_col(f"~{avg_rt}m",         "AVG READ")
        )
        print(C.A2 + "║" + C.END + row + C.A2 + "║" + C.END)
        print(box_div(W))

        # ── Category breakdown ────────────────────────────────────────
        print(box_row(W, f"  {C.A1}{C.BOLD}CATEGORY BREAKDOWN{C.END}"))
        print(box_thin(W))
        max_c = max(cats.values(), default=1)
        BAR_W = 20
        for cat in sorted(cats.keys()):
            count  = cats[cat]
            filled = round((count / max_c) * BAR_W)
            bar    = C.A1 + "█" * filled + C.A3 + "░" * (BAR_W - filled) + C.END
            col    = CAT_COL.get(cat, C.A2)
            entry  = (
                f"  {col}{C.BOLD}{cat:<16}{C.END}"
                f"  {bar}"
                f"  {C.A3}{count} article{'s' if count != 1 else ' '}{C.END}"
            )
            print(box_row(W, entry, pad=2))
        print(box_div(W))

        # ── Tip ──────────────────────────────────────────────────────
        tips = [
            "Type any topic to search — fuzzy matching handles typos.",
            "Use  'random'   to discover a surprise article.",
            "Use  'add'      to write your own article into the knowledge base.",
            "Use  'list'     to browse everything organised by category.",
            "Use  'history'  to revisit articles opened this session.",
            "Use  'delete <key>'  to permanently remove an article.",
            "Use  'help'     to view the full command reference.",
        ]
        print(box_row(W, f"  {C.A3}TIP  »  {random.choice(tips)}{C.END}"))
        print(box_bot(W))
        print()

        # ── Command strip ─────────────────────────────────────────────
        strip = "search  ·  list  ·  add  ·  delete  ·  random  ·  history  ·  help  ·  exit"
        print(C.A3 + centre(strip, W) + C.END)
        print()

    # ─── ARTICLE DISPLAY ─────────────────────────────────────────────
    def read_article(self, key: str):
        if key not in self.articles:
            self._err(f"Key '{key}' not found.")
            return

        if not self.history or self.history[-1] != key:
            self.history.append(key)
        self.read_count[key] = self.read_count.get(key, 0) + 1

        art   = self.articles[key]
        words = len(art["content"].split())
        rt    = max(1, words // 200)
        reads = self.read_count[key]
        W     = self.W
        PAD   = 3

        print()
        print(box_top(W, art["title"].upper()))
        print(box_row2(
            W,
            left  = f"  {cat_tag(art['category'])}",
            right = f"{C.A3}{words} words   ·   ~{rt} min read   ·   opened ×{reads}{C.END}",
        ))
        print(box_div(W))
        print(box_empty(W))

        for line in self._wrap(art["content"], pad=PAD):
            if line == "":
                print(box_empty(W))
            else:
                print(box_row(W, C.WHT + line + C.END, pad=PAD))

        print(box_empty(W))
        print(box_bot(W))
        print()

    # ─── SEARCH ──────────────────────────────────────────────────────
    def _search(self, query: str) -> Tuple[List[Tuple[str, str, str]], bool]:
        """Returns (results, fuzzy_flag). Fuzzy matches on key, title, and category."""
        q = query.lower().strip()
        seen: set = set()
        res: List[Tuple[str, str, str]] = []

        for key, d in self.articles.items():
            if (
                q in key.lower()
                or q in d["title"].lower()
                or q in d["category"].lower()
                or q in d["content"].lower()
            ):
                if key not in seen:
                    res.append((key, d["title"], d["category"]))
                    seen.add(key)

        if res:
            return res, False

        # Fuzzy match on keys, titles, and categories
        keys = list(self.articles.keys())
        titles = [d["title"] for d in self.articles.values()]
        cats = [d["category"] for d in self.articles.values()]
        matches = set()
        for m in difflib.get_close_matches(q, keys, n=3, cutoff=0.5):
            matches.add(m)
        for i, t in enumerate(titles):
            if difflib.get_close_matches(q, [t], n=1, cutoff=0.5):
                matches.add(keys[i])
        for i, c in enumerate(cats):
            if difflib.get_close_matches(q, [c], n=1, cutoff=0.5):
                matches.add(keys[i])
        for m in matches:
            if m not in seen:
                d = self.articles[m]
                res.append((m, d["title"], d["category"]))
                seen.add(m)
        return res, bool(res)

    def _show_results(self, query: str, results: List[Tuple[str, str, str]], fuzzy: bool):
        W = self.W
        notice = (
            f"  {C.A3}Fuzzy match — did you mean one of these?{C.END}"
            if fuzzy else
            f"  {C.A3}{len(results)} result{'s' if len(results) != 1 else ''} found{C.END}"
        )
        print()
        print(box_top(W, f"SEARCH  ·  {query.upper()}"))
        print(box_row(W, notice))
        print(box_div(W))

        for i, (key, title, cat) in enumerate(results[:5], 1):
            # Title row
            print(box_row2(
                W,
                left  = f"  {C.A1}{C.BOLD}{i}.{C.END}  {C.WHT}{C.BOLD}{title}{C.END}   {cat_tag(cat)}",
                right = f"{C.A3}{key}{C.END}",
                pad   = 2,
            ))
            # Preview snippet row
            snip = self._snippet(key)
            if snip:
                print(box_row(W, f"     {C.A3}{snip}{C.END}", pad=2))
            # Thin divider between results (not after the last one)
            if i < len(results[:5]):
                print(box_thin(W))

        print(box_bot(W))
        print()

    # ─── CATEGORY LIST ───────────────────────────────────────────────
    def show_list(self):
        W    = self.W
        cats: Dict[str, List] = {}
        for key, d in self.articles.items():
            cats.setdefault(d["category"], []).append((key, d["title"]))

        print()
        print(box_top(W, "ARTICLE  INDEX   ·   BY  CATEGORY"))
        for cat in sorted(cats.keys()):
            print(box_div(W))
            print(box_row(W, f"  {cat_tag(cat)}"))
            print(box_thin(W))
            for key, title in sorted(cats[cat], key=lambda x: x[1]):
                print(box_row2(
                    W,
                    left  = f"    {C.A1}►{C.END}  {C.WHT}{title}{C.END}",
                    right = f"{C.A3}{key}{C.END}",
                    pad   = 2,
                ))
        print(box_bot(W))
        print()

    # ─── HISTORY ─────────────────────────────────────────────────────
    def show_history(self):
        W = self.W
        print()
        print(box_top(W, "READING  HISTORY   ·   THIS  SESSION"))
        if not self.history:
            print(box_empty(W))
            print(box_row(W, f"  {C.A3}No articles have been opened yet.{C.END}"))
            print(box_empty(W))
        else:
            print(box_thin(W))
            for i, h in enumerate(self.history[-10:], 1):
                d     = self.articles.get(h, {})
                title = d.get("title", h)
                cat   = d.get("category", "")
                reads = self.read_count.get(h, 1)
                print(box_row2(
                    W,
                    left  = f"  {C.A1}{C.BOLD}{i:>2}.{C.END}  {C.WHT}{title}{C.END}   {cat_tag(cat)}",
                    right = f"{C.A3}×{reads}{C.END}",
                    pad   = 2,
                ))
        print(box_bot(W))
        print()

    # ─── HELP ────────────────────────────────────────────────────────
    def show_help(self):
        W    = self.W
        cmds = [
            ("<topic>",        "Search by title, category, or article content"),
            ("list",           "Browse all articles grouped by category"),
            ("add",            "Write and save a new article"),
            ("delete  <key>",  "Permanently remove an article by its key"),
            ("random",         "Open a randomly selected article"),
            ("history",        "Show articles opened this session"),
            ("clear",          "Redraw the banner and stats panel"),
            ("help",           "Display this command reference"),
            ("exit  ·  quit",  "Shut down WIKI"),
        ]
        print()
        print(box_top(W, "COMMAND  REFERENCE"))
        print(box_row(W, f"  {C.A3}All commands are case-insensitive.{C.END}"))
        print(box_div(W))
        for cmd, desc in cmds:
            print(box_row2(
                W,
                left  = f"  {C.A1}{C.BOLD}{cmd}{C.END}",
                right = f"{C.A2}{desc}{C.END}",
                pad   = 2,
            ))
        print(box_bot(W))
        print()

    # ─── ADD ARTICLE ─────────────────────────────────────────────────
    def add_article(self):
        W = self.W
        print()
        print(box_top(W, "ADD  ARTICLE"))
        print(box_row(W, f"  {C.A3}Fill in every field. Type  END  alone on a line to finish content. (Ctrl+C to cancel at any time){C.END}"))
        print(box_bot(W))
        print()

        def field(label: str, hint: str = "") -> str:
            h = f"  {C.A3}{hint}{C.END}" if hint else ""
            try:
                return input(f"  {C.A2}{C.BOLD}{label:<10}{C.END}{h}  {C.A1}▶{C.END} ").strip()
            except (EOFError, KeyboardInterrupt):
                self._info("Input cancelled.")
                raise

        # Suggest categories
        existing_cats = sorted(set(d["category"] for d in self.articles.values()))
        cat_hint = f"(e.g. Science) Existing: {', '.join(existing_cats)}"

        try:
            key_raw = field("KEY", "(e.g. solar system)")
        except Exception:
            return
        key = self._normalize_key(key_raw)
        if not key:
            self._info("Cancelled — no key entered.")
            return
        if key in self.articles:
            self._err(f"Key '{key}' already exists. Choose a unique key.")
            return

        try:
            title = field("TITLE")
            cat   = field("CATEGORY", cat_hint)
        except Exception:
            return
        if cat and cat not in existing_cats:
            self._info(f"Category '{cat}' is new. Existing: {', '.join(existing_cats)}")
        print(f"  {C.A2}{C.BOLD}{'CONTENT':<10}{C.END}  {C.A3}(type END on its own line to finish){C.END}")
        lines: List[str] = []
        while True:
            try:
                line = input(f"  {C.A3}│{C.END} ")
            except (EOFError, KeyboardInterrupt):
                self._info("Input cancelled.")
                return
            if line.strip().upper() == "END":
                break
            lines.append(line)

        if not title or not lines:
            self._err("A title and content are both required.")
            return

        self.articles[key] = {
            "category": cat if cat else "General",
            "title":    title,
            "content":  "\n".join(lines),
        }
        self._save_db()
        self._ok(f"'{title}'  saved to  {self.db_file}")

    @staticmethod
    def _normalize_key(key: str) -> str:
        # Lowercase, strip, replace spaces with underscores, remove special chars
        key = key.strip().lower().replace(" ", "_")
        key = re.sub(r'[^a-z0-9_\-]', '', key)
        return key

    # ─── DELETE ARTICLE ──────────────────────────────────────────────
    def delete_article(self, key: str):
        key = self._normalize_key(key)
        if not key:
            self._err("No key provided for deletion.")
            return
        if key not in self.articles:
            self._err(f"No article with key '{key}'.")
            return
        title = self.articles[key]["title"]
        print()
        try:
            ans = input(
                f"  {C.RED}{C.BOLD}DELETE{C.END}  '{C.WHT}{title}{C.END}'"
                f"  {C.A3}— irreversible.{C.END}"
                f"  {C.RED}(yes / no){C.END}  {C.A1}▶{C.END} "
            ).strip().lower()
        except (EOFError, KeyboardInterrupt):
            self._info("Deletion cancelled.")
            return
        if ans == "yes":
            del self.articles[key]
            # Remove from history and read_count
            self.history = [h for h in self.history if h != key]
            if key in self.read_count:
                del self.read_count[key]
            self._save_db()
            self._ok(f"'{title}' deleted.")
        else:
            self._info("Deletion cancelled.")

    # ─── EXIT ANIMATION ──────────────────────────────────────────────
    def _exit_anim(self):
        """Smooth shutdown sequence."""
        W       = self.W
        elapsed = int((datetime.now() - self.t0).total_seconds() // 60)
        reads   = sum(self.read_count.values())

        # Goodbye stats panel
        print()
        print(box_top(W, "SESSION  COMPLETE"))
        print(box_empty(W))
        print(box_row2(W,
            left  = f"  {C.A3}Duration{C.END}",
            right = f"{C.A1}{elapsed} minute{'s' if elapsed != 1 else ''}{C.END}",
        ))
        print(box_row2(W,
            left  = f"  {C.A3}Articles opened{C.END}",
            right = f"{C.A1}{reads}{C.END}",
        ))
        print(box_row2(W,
            left  = f"  {C.A3}Database{C.END}",
            right = f"{C.A1}{self.db_file}{C.END}",
        ))
        print(box_empty(W))
        print(box_div(W))
        print(box_row(W, centre(f"{C.A2}Thank you for using WIKI.{C.END}", W - 2)))
        print(box_bot(W))
        print()

        # Draining bar
        bar_w = min(W - 6, 52)
        sys.stdout.write(f"  {C.A3}  Powering down  {C.END}")
        sys.stdout.write(C.A2)
        for _ in range(bar_w):
            sys.stdout.write("█")
            sys.stdout.flush()
            time.sleep(0.016)
        # Drain (overwrite with spaces)
        for i in range(bar_w, 0, -1):
            sys.stdout.write(f"\r  {C.A3}  Powering down  {C.END}{C.A2}")
            sys.stdout.write("█" * i)
            sys.stdout.write(" " * (bar_w - i))
            sys.stdout.write(C.END)
            sys.stdout.flush()
            time.sleep(0.012)
        print()

        # Final typewritten sign-off
        time.sleep(0.1)
        self._tw(
            centre(f"{C.A3}[ SIGNAL LOST ]{C.END}", W),
            delay=0.04,
        )
        print()

    # ─── PROMPT ──────────────────────────────────────────────────────
    def _prompt(self) -> str:
        return input(
            f"{C.A2}╔══{C.END}{C.A1}{C.BOLD}  WIKI  {C.END}{C.A2}══╗{C.END}\n"
            f"{C.A2}╚══{C.END}{C.A1}{C.BOLD}  ▶  {C.END}"
        ).strip()

    # ─── MAIN LOOP ───────────────────────────────────────────────────
    def run(self):
        # 1. Launch splash + press any key
        self._splash()

        # 2. Banner + boot + stats
        self._banner()
        self._boot()
        self._banner()
        self._stats()

        # 3. REPL
        while True:
            try:
                raw = self._prompt()
            except (KeyboardInterrupt, EOFError):
                self._exit_anim()
                break

            if not raw:
                continue

            cmd = raw.lower()

            if cmd in ("exit", "quit"):
                self._exit_anim()
                break

            elif cmd == "clear":
                self._banner()
                self._stats()

            elif cmd == "list":
                self.show_list()

            elif cmd == "random":
                if not self.articles:
                    self._err("No articles available.")
                else:
                    self.read_article(random.choice(list(self.articles.keys())))

            elif cmd == "history":
                self.show_history()

            elif cmd == "help":
                self.show_help()

            elif cmd == "add":
                self.add_article()

            elif cmd.startswith("delete"):
                arg = raw[6:].strip()
                if not arg:
                    self._err("No key provided for deletion. Usage: delete <key>")
                else:
                    self.delete_article(arg)

            else:
                results, fuzzy = self._search(raw)
                if not results:
                    self._err(
                        f"No results for  '{raw}'.  "
                        f"Try  'list'  to browse or  'add'  to create an article."
                    )
                elif len(results) == 1:
                    self.read_article(results[0][0])
                else:
                    self._show_results(raw, results, fuzzy)
                    try:
                        choice = input(
                            f"  {C.A2}OPEN #{C.END}  "
                            f"{C.A3}(1 – {min(5, len(results))}   or   Enter to cancel){C.END}"
                            f"  {C.A1}▶{C.END} "
                        ).strip()
                    except (KeyboardInterrupt, EOFError):
                        choice = ""
                    if choice.isdigit() and 1 <= int(choice) <= len(results[:5]):
                        self.read_article(results[int(choice) - 1][0])
                    else:
                        self._info("Search cancelled.")


# ══════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    OfflineWiki().run()
