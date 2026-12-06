"""New project from a photo: the photo shrunk to the rug's size in the yarns that fit it best,
plainly or dithered (the math is in photo.py)."""
import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import photo
from . import pixelart
from .colormath import _DECODE, srgb_encode
from .palette_window import center_on
from .plan import CANVAS_DEFAULTS
from .settings import read_settings, write_settings
from .widgets import (BG, SMALL_FONT, UI_FAMILY, UI_FONT, TreeSort, free_name, swatch_image,
                      vscroll)

HEAD = (UI_FAMILY, 10, "bold")
DITHER_NAMES = {photo.NONE: "None", photo.FLOYD: "Floyd–Steinberg",
                photo.RIEMERSMA: "Riemersma"}
MIN_WIDTH, MAX_WIDTH = 10, 300      # holes across
MAX_COLORS = 60
DEFAULTS = {"width": 90, "most": 16, "dither": photo.FLOYD, "strength": 50}
SETTINGS_KEY = "photo_project"      # remembered between photos (not the excluded yarns)
REDRAW_MS = 250                     # a change redraws this long after the last keystroke
BOX_W, BOX_H = 330, 270             # the pictures' boxes at their smallest
NO_BRAND = "(no brand)"


def file_stem(name):
    """A file name's stem in lower case with hyphens ("My Dog_2.png" -> "my-dog-2"), so the
    suggested name works on every system."""
    stem = re.sub(r"[\W_]+", "-", os.path.splitext(name)[0].lower()).strip("-")
    return stem or "photo"


def _fit_photo(w, h, pixels, box_w, box_h):
    """PhotoImage of the photo scaled to fit the box at any size, averaged in linear light
    (a photo has no knots to keep square)."""
    f = min(box_w / w, box_h / h, 1.0)
    dw, dh = max(1, int(w * f)), max(1, int(h * f))
    dec = _DECODE
    rows = []
    for y in range(dh):
        y0, y1 = y * h // dh, max(y * h // dh + 1, (y + 1) * h // dh)
        row = []
        for x in range(dw):
            x0, x1 = x * w // dw, max(x * w // dw + 1, (x + 1) * w // dw)
            sr = sg = sb = 0.0
            for yy in range(y0, y1):
                for r, g, b in pixels[yy * w + x0:yy * w + x1]:
                    sr += dec[r]
                    sg += dec[g]
                    sb += dec[b]
            n = (y1 - y0) * (x1 - x0)
            row.append("#%02X%02X%02X" % (int(round(srgb_encode(sr / n))),
                                          int(round(srgb_encode(sg / n))),
                                          int(round(srgb_encode(sb / n)))))
        rows.append("{" + " ".join(row) + "}")
    img = tk.PhotoImage(width=dw, height=dh)
    img.put(" ".join(rows))
    return img


def _fit_knots(w, h, hexes, box_w, box_h):
    """PhotoImage of the knots (row-major '#RRGGBB') as large as fits the box: each knot is
    a whole number of pixels, one more or less here and there, never blurred."""
    f = min(box_w / w, box_h / h)
    dw, dh = max(1, int(w * f)), max(1, int(h * f))
    xs = [min(w - 1, int(x / f)) for x in range(dw)]
    rows = []
    for y in range(dh):
        base = min(h - 1, int(y / f)) * w
        rows.append("{" + " ".join(hexes[base + x] for x in xs) + "}")
    img = tk.PhotoImage(width=dw, height=dh)
    img.put(" ".join(rows))
    return img


class PhotoDialog(tk.Toplevel):
    """result: None (cancelled) or {"image": PixelImage one pixel per knot, "yarns": the yarns
    used, "holes_per_inch": float}. loaded: photos.rug_photo(path)."""

    def __init__(self, parent, app, path, loaded):
        super().__init__(parent)
        self.app, self.path = app, path
        self.pw, self.ph, self.pixels, self.full = loaded
        self.result = None
        self.title("New project from a photo")
        self.configure(bg=BG)
        self.transient(parent)
        self.minsize(1060, 640)
        self.geometry("1180x700")

        saved = dict(DEFAULTS)
        stored = read_settings().get(SETTINGS_KEY)
        if isinstance(stored, dict):
            saved.update({k: v for k, v in stored.items() if k in DEFAULTS})
        canvas = read_settings().get("canvas_defaults") or {}
        hpi = canvas.get("holes_per_inch", CANVAS_DEFAULTS["holes_per_inch"])
        self.excluded_brands = set(stored.get("excluded_brands", [])
                                   if isinstance(stored, dict) else [])
        self.excluded_yarns = set()          # yarn keys, for this photo only
        self._cells = {}                     # width -> (w, h, cells)
        self._picks = {}                     # (width, most, brands, yarns, weight) -> picks
        self._job = None
        self._knots = None                   # (w, h, knots, picked yarns) of the shown result
        self._images = {}
        self._swatches = {}

        body = tk.Frame(self, bg=BG, padx=16, pady=12)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(1, weight=1)

        # ---- top left: the photo and the yarn preview. The boxes take any extra height, so
        # the captions end where the settings box does.
        pics = tk.Frame(body, bg=BG)
        pics.grid(row=0, column=0, sticky="nsw")
        pics.rowconfigure(1, weight=1)
        self.canvases, self.captions = [], []
        for col, title in enumerate(("Photo", "Yarn preview")):
            tk.Label(pics, text=title, font=HEAD, bg=BG, anchor="w").grid(
                row=0, column=col, sticky="w")
            c = tk.Canvas(pics, width=BOX_W, height=BOX_H, bg="#D8D8D8", highlightthickness=1,
                          highlightbackground="#A0A0A0")
            c.grid(row=1, column=col, sticky="ns", padx=(0, 16), pady=(4, 2))
            c.bind("<Configure>", lambda e: self.schedule_pictures())
            cap = tk.Label(pics, font=SMALL_FONT, bg=BG, fg="#555", anchor="w")
            cap.grid(row=2, column=col, sticky="w")
            self.canvases.append(c)
            self.captions.append(cap)
        self.captions[0].config(text="%s  ·  %s × %s px" % (
            os.path.basename(path), format(self.full[0], ","), format(self.full[1], ",")))

        # ---- top right: settings
        st = tk.LabelFrame(body, text=" Settings ", font=HEAD, bg=BG, padx=12, pady=6)
        st.grid(row=0, column=1, sticky="nsew", pady=(6, 0))
        st.columnconfigure(1, weight=1)

        def row(r, text):
            tk.Label(st, text=text, font=UI_FONT, bg=BG, anchor="w").grid(
                row=r, column=0, sticky="w", pady=5, padx=(0, 12))
            f = tk.Frame(st, bg=BG)
            f.grid(row=r, column=1, sticky="w")
            return f

        def spin(f, var, **kw):
            s = ttk.Spinbox(f, textvariable=var, width=6, font=UI_FONT, command=self.schedule,
                            **kw)
            s.pack(side="left")
            s.bind("<KeyRelease>", lambda e: self.schedule())
            return s

        self.width_var = tk.StringVar(value=str(saved["width"]))
        self.hpi_var = tk.StringVar(value="%g" % float(hpi))
        self.most_var = tk.StringVar(value=str(saved["most"]))
        self.dither_var = tk.StringVar(value=DITHER_NAMES.get(saved["dither"], "None"))
        self.strength_var = tk.DoubleVar(value=float(saved["strength"]))
        f = row(1, "Width")
        self.width_spin = spin(f, self.width_var, from_=MIN_WIDTH, to=MAX_WIDTH)
        tk.Label(f, text="holes", font=UI_FONT, bg=BG, fg="#555").pack(side="left", padx=6)
        f = row(2, "Height")
        self.height_label = tk.Label(f, font=UI_FONT, bg=BG)
        self.height_label.pack(side="left")
        f = row(3, "Holes per inch")
        spin(f, self.hpi_var, from_=1, to=10, increment=0.25)
        self.inches_label = tk.Label(f, font=UI_FONT, bg=BG, fg="#555")
        self.inches_label.pack(side="left", padx=6)
        f = row(4, "Maximum colors")
        self.most_spin = spin(f, self.most_var, from_=1, to=MAX_COLORS)
        self.most_note = tk.Label(f, font=UI_FONT, bg=BG, fg="#555")
        self.most_note.pack(side="left", padx=6)
        f = row(5, "Dither")
        box = ttk.Combobox(f, textvariable=self.dither_var, values=list(DITHER_NAMES.values()),
                           state="readonly", width=16, font=UI_FONT)
        box.pack(side="left")
        box.bind("<<ComboboxSelected>>", lambda e: self.schedule())
        f = row(6, "Strength")
        self.strength_scale = ttk.Scale(f, from_=0, to=100, length=170,
                                        variable=self.strength_var,
                                        command=lambda v: self.on_strength())
        self.strength_scale.pack(side="left")
        self.strength_label = tk.Label(f, font=UI_FONT, bg=BG, width=5, anchor="w")
        self.strength_label.pack(side="left", padx=6)
        tk.Label(st, text="Dithering mixes neighboring knots to fake shades you have no yarn "
                          "for. Lower strength = fewer scattered single knots, easier to hook.",
                 font=SMALL_FONT, bg=BG, fg="#777", justify="left", wraplength=400).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # ---- bottom left: the yarns it picked
        yf = tk.Frame(body, bg=BG)
        yf.grid(row=1, column=0, sticky="nsew", pady=(14, 0))
        tk.Label(yf, text="Yarns", font=HEAD, bg=BG, anchor="w").pack(fill="x")
        tf = tk.Frame(yf, bg=BG)
        tf.pack(fill="both", expand=True, pady=(4, 0))
        self.yarn_tree = t = ttk.Treeview(tf, columns=("brand", "knots", "share", "state"),
                                          selectmode="extended", height=7)
        for col, text, w, anchor, stretch in (("#0", "Yarn", 210, "w", True),
                                              ("brand", "Brand", 140, "w", False),
                                              ("knots", "Knots", 70, "e", False),
                                              ("share", "Share", 65, "e", False),
                                              ("state", "Status", 80, "w", False)):
            t.heading(col, text=text, anchor="w" if anchor == "w" else "e")
            t.column(col, width=w, minwidth=40, anchor=anchor, stretch=stretch)
        t.tag_configure("excluded", foreground="#999999")
        vscroll(tf, t)
        self.yarn_rows = {}                  # iid -> yarn
        self.yarn_knots = {}                 # iid -> knots (0 = excluded)
        self.yarn_sort = TreeSort(t, {
            "#0": (lambda i: self.yarn_rows[i].sku.lower(), False),
            "brand": (lambda i: self.yarn_rows[i].brand.lower(), False),
            "knots": (lambda i: self.yarn_knots[i], True),
            "share": (lambda i: self.yarn_knots[i], True),
            "state": (lambda i: self.yarn_knots[i] == 0, False),
        }, default=lambda i: (self.yarn_knots[i] == 0, -self.yarn_knots[i]))
        t.bind("<<TreeviewSelect>>", lambda e: self.update_buttons())
        yb = tk.Frame(yf, bg=BG)
        yb.pack(fill="x", pady=(6, 0))
        self.yarn_exclude = ttk.Button(yb, text="Exclude", width=12,
                                       command=lambda: self.set_yarns(exclude=True))
        self.yarn_exclude.pack(side="left")
        self.yarn_include = ttk.Button(yb, text="Include", width=12,
                                       command=lambda: self.set_yarns(exclude=False))
        self.yarn_include.pack(side="left", padx=6)
        tk.Label(yb, text="An excluded yarn is replaced by the next best one.",
                 font=SMALL_FONT, bg=BG, fg="#777").pack(side="left", padx=10)

        # ---- bottom right: brands, as tall as the yarns table
        bf0 = tk.Frame(body, bg=BG)
        bf0.grid(row=1, column=1, sticky="nsew", pady=(14, 0))
        tk.Label(bf0, text="Brands", font=HEAD, bg=BG, anchor="w").pack(fill="x")
        bf = tk.Frame(bf0, bg=BG)
        bf.pack(fill="both", expand=True, pady=(4, 0))
        self.brand_tree = b = ttk.Treeview(bf, columns=("yarns", "state"), selectmode="extended",
                                           height=7)
        for col, text, w, anchor in (("#0", "Brand", 190, "w"), ("yarns", "Yarns", 70, "e"),
                                     ("state", "Status", 90, "w")):
            b.heading(col, text=text, anchor="w" if anchor == "w" else "e")
            b.column(col, width=w, minwidth=40, anchor=anchor, stretch=col == "#0")
        b.tag_configure("excluded", foreground="#999999")
        vscroll(bf, b)
        self.brand_counts = {}
        for y in app.yarns:
            self.brand_counts[y.brand] = self.brand_counts.get(y.brand, 0) + 1
        for name in sorted(self.brand_counts, key=lambda n: (n == "", n.lower())):
            b.insert("", "end", iid="b:" + name, text=name or NO_BRAND)
        b.bind("<<TreeviewSelect>>", lambda e: self.update_buttons())
        bb = tk.Frame(bf0, bg=BG)
        bb.pack(fill="x", pady=(6, 0))
        self.brand_exclude = ttk.Button(bb, text="Exclude", width=12,
                                        command=lambda: self.set_brands(exclude=True))
        self.brand_exclude.pack(side="left")
        self.brand_include = ttk.Button(bb, text="Include", width=12,
                                        command=lambda: self.set_brands(exclude=False))
        self.brand_include.pack(side="left", padx=6)

        # ---- last row: the dialog's buttons
        bt = tk.Frame(body, bg=BG)
        bt.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        self.note = tk.Label(bt, font=SMALL_FONT, bg=BG, fg="#555", anchor="w")
        self.note.pack(side="left")
        # made left to right, so Tab visits them in reading order; packed from the right
        self.start_btn = ttk.Button(bt, text="Start project...", width=16, default="active",
                                    command=self.accept)
        self.save_btn = ttk.Button(bt, text="Save image...", width=14, command=self.save_image)
        cancel = ttk.Button(bt, text="Cancel", width=12, command=self.destroy)
        cancel.pack(side="right")
        self.save_btn.pack(side="right", padx=6)
        self.start_btn.pack(side="right")

        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Return>", self.on_return)
        self.refresh_brands()
        self.on_strength(redraw=False)
        self.recompute()
        center_on(self, parent)
        self.grab_set()
        self.width_spin.focus_set()
        self.width_spin.selection_range(0, "end")
        self.wait_window()

    # ---------- settings
    def _int(self, var, low, high):
        try:
            v = int(var.get().strip())
        except ValueError:
            return None
        return v if low <= v <= high else None

    def _float(self, var, low, high):
        try:
            v = float(var.get().strip().replace(",", "."))
        except ValueError:
            return None
        return v if low <= v <= high else None

    def dither(self):
        name = self.dither_var.get()
        return next((k for k, v in DITHER_NAMES.items() if v == name), photo.NONE)

    def on_strength(self, redraw=True):
        self.strength_label.config(text="%d%%" % round(self.strength_var.get()))
        self.strength_scale.state(["disabled" if self.dither() == photo.NONE else "!disabled"])
        if redraw:
            self.schedule()

    def schedule(self):
        self.strength_scale.state(["disabled" if self.dither() == photo.NONE else "!disabled"])
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(REDRAW_MS, self.recompute)

    def available(self):
        """The active yarns it may use: included brands, minus excluded yarns."""
        return [y for y in self.app.yarns
                if y.brand not in self.excluded_brands and y.key not in self.excluded_yarns]

    # ---------- the result
    def recompute(self):
        self._job = None
        width = self._int(self.width_var, MIN_WIDTH, MAX_WIDTH)
        hpi = self._float(self.hpi_var, 0.5, 20)
        most = self._int(self.most_var, 1, MAX_COLORS)
        usable = self.available()
        self.most_spin.config(to=max(1, min(MAX_COLORS, len(usable))))
        self.most_note.config(text="only %d yarn%s available" % (
            len(usable), "" if len(usable) == 1 else "s")
            if most and len(usable) < most else "")
        if width is None:
            self.height_label.config(text="—")
            self.inches_label.config(text="")
            return self.show(None, "Width must be %d to %d holes." % (MIN_WIDTH, MAX_WIDTH))
        if width not in self._cells:
            self._cells[width] = photo.shrink(self.pw, self.ph, self.pixels, width)
        w, h, cells = self._cells[width]
        self.height_label.config(text="%d holes" % h)
        self.inches_label.config(text="= %.1f × %.1f in" % (w / hpi, h / hpi) if hpi else "")
        if most is None:
            return self.show(None, "Maximum colors must be 1 to %d." % MAX_COLORS)
        if not usable:
            return self.show(None, "No yarns to use: include a brand or a yarn.")
        key = (width, most, frozenset(self.excluded_brands), frozenset(self.excluded_yarns),
               self.app.weight)
        if key not in self._picks:
            self._picks[key] = [usable[i] for i in
                                photo.pick_yarns(cells, usable, most, self.app.weight)]
        picked = self._picks[key]
        knots = photo.fill(w, h, cells, [y.lab for y in picked], self.dither(),
                           self.strength_var.get() / 100.0, self.app.weight)
        self._knots = (w, h, knots, picked)
        self.show(self._knots, None)

    def show(self, result, problem):
        self._knots = result
        if result:
            w, h, knots, picked = result
            used = sorted(set(knots))
            hpi = self._float(self.hpi_var, 0.5, 20)
            self.captions[1].config(text="%d × %d holes  ·  %s%d yarn%s" % (
                w, h, "%.1f × %.1f in  ·  " % (w / hpi, h / hpi) if hpi else "",
                len(used), "" if len(used) == 1 else "s"))
        else:
            self.captions[1].config(text=problem)
        self.refresh_yarns()
        self.draw_pictures()
        state = ["!disabled"] if result else ["disabled"]
        self.start_btn.state(state)
        self.save_btn.state(state)

    # ---------- pictures
    def schedule_pictures(self):
        if getattr(self, "_pic_job", None):
            self.after_cancel(self._pic_job)
        self._pic_job = self.after(80, self.draw_pictures)

    def draw_pictures(self):
        self._pic_job = None
        c0, c1 = self.canvases
        bw, bh = c0.winfo_width() - 8, c0.winfo_height() - 8
        if bw < 20 or bh < 20:
            return
        if self._images.get("photo_box") != (bw, bh):
            self._images["photo"] = _fit_photo(self.pw, self.ph, self.pixels, bw, bh)
            self._images["photo_box"] = (bw, bh)
        c0.delete("all")
        c0.create_image(c0.winfo_width() // 2, c0.winfo_height() // 2,
                        image=self._images["photo"])
        c1.delete("all")
        if self._knots:
            w, h, knots, picked = self._knots
            hexes = [picked[k].hex for k in knots]
            self._images["knots"] = _fit_knots(w, h, hexes, c1.winfo_width() - 8,
                                               c1.winfo_height() - 8)
            c1.create_image(c1.winfo_width() // 2, c1.winfo_height() // 2,
                            image=self._images["knots"])

    # ---------- tables
    def refresh_yarns(self):
        t = self.yarn_tree
        keep = set(t.selection())
        t.delete(*t.get_children())
        self.yarn_rows, self.yarn_knots = {}, {}
        counts = {}
        if self._knots:
            w, h, knots, picked = self._knots
            for k in knots:
                counts[k] = counts.get(k, 0) + 1
            rows = [(picked[k], n) for k, n in counts.items()]
        else:
            rows = []
        total = sum(n for _, n in rows) or 1
        excluded = [y for y in self.app.yarns if y.key in self.excluded_yarns]
        for yarn, n in rows + [(y, 0) for y in excluded]:
            iid = "\x1f".join(yarn.key)
            if iid in self.yarn_rows:
                continue
            self.yarn_rows[iid], self.yarn_knots[iid] = yarn, n
            img = self._swatches.get(yarn.hex)
            if img is None:
                img = self._swatches[yarn.hex] = swatch_image([yarn.hex], w=30, h=16)
            t.insert("", "end", iid=iid, text="  " + yarn.sku, image=img,
                     values=(yarn.brand, format(n, ",") if n else "—",
                             "%.1f%%" % (100.0 * n / total) if n else "—",
                             "picked" if n else "excluded"),
                     tags=() if n else ("excluded",))
        self.yarn_sort.apply()
        t.selection_set([i for i in keep if t.exists(i)])
        self.update_buttons()

    def refresh_brands(self):
        b = self.brand_tree
        for name, n in self.brand_counts.items():
            out = name in self.excluded_brands
            b.item("b:" + name, values=(n, "excluded" if out else "included"),
                   tags=("excluded",) if out else ())
        self.update_buttons()

    def update_buttons(self):
        """Exclude/Include only when they'd change something about the selected rows."""
        ysel = self.yarn_tree.selection()
        self.yarn_exclude.state(["!disabled" if any(self.yarn_knots.get(i) for i in ysel)
                                 else "disabled"])
        self.yarn_include.state(["!disabled" if any(i in self.yarn_knots and
                                                    not self.yarn_knots[i] for i in ysel)
                                 else "disabled"])
        bsel = [i[2:] for i in self.brand_tree.selection()]
        self.brand_exclude.state(["!disabled" if any(n not in self.excluded_brands for n in bsel)
                                  else "disabled"])
        self.brand_include.state(["!disabled" if any(n in self.excluded_brands for n in bsel)
                                  else "disabled"])

    def set_yarns(self, exclude):
        for iid in self.yarn_tree.selection():
            yarn = self.yarn_rows.get(iid)
            if yarn:
                (self.excluded_yarns.add if exclude else self.excluded_yarns.discard)(yarn.key)
        self.recompute()

    def set_brands(self, exclude):
        for iid in self.brand_tree.selection():
            (self.excluded_brands.add if exclude else self.excluded_brands.discard)(iid[2:])
        self.refresh_brands()
        self.recompute()

    # ---------- finishing
    def remember(self):
        if not self.app.remember:
            return
        settings = read_settings()
        stored = {"dither": self.dither(), "strength": round(self.strength_var.get()),
                  "excluded_brands": sorted(self.excluded_brands)}
        for key, var, low, high in (("width", self.width_var, MIN_WIDTH, MAX_WIDTH),
                                    ("most", self.most_var, 1, MAX_COLORS)):
            v = self._int(var, low, high)
            if v is not None:
                stored[key] = v
        settings[SETTINGS_KEY] = stored
        write_settings(settings)

    def image(self):
        w, h, knots, picked = self._knots
        return photo.to_image(w, h, knots, [y.rgb for y in picked])

    def save_image(self):
        if not self._knots:
            return
        folder, name = os.path.split(self.path)
        out = filedialog.asksaveasfilename(
            parent=self, title="Save the yarn picture as", initialdir=folder,
            initialfile=free_name(folder, file_stem(name) + "-yarn.png"),
            defaultextension=".png", filetypes=[("PNG", "*.png")])
        if not out:
            return
        try:
            with open(out, "wb") as fh:
                fh.write(pixelart.encode_png(self.image()))
        except OSError as e:
            messagebox.showerror("Save image", "Could not save %s\n\n%s" % (out, e), parent=self)
            return
        self.remember()
        self.note.config(text="Saved %s" % os.path.basename(out))

    def on_return(self, event):
        """Enter presses the focused button; in a number box it redraws now (typing a width
        and pressing Enter means "show me", not "done"); anywhere else, Start project."""
        if isinstance(event.widget, ttk.Button):
            event.widget.invoke()
        elif isinstance(event.widget, ttk.Spinbox):
            if self._job:
                self.after_cancel(self._job)
            self.recompute()
        else:
            self.accept()

    def accept(self):
        if self._job:                 # a value typed just now: use it, not the last picture
            self.after_cancel(self._job)
            self.recompute()
        if not self._knots:
            return
        w, h, knots, picked = self._knots
        self.result = {"image": self.image(),
                       "yarns": [picked[k] for k in sorted(set(knots))],
                       "holes_per_inch": self._float(self.hpi_var, 0.5, 20)
                       or CANVAS_DEFAULTS["holes_per_inch"]}
        self.remember()
        self.destroy()
