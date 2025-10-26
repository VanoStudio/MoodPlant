import customtkinter as ctk
import openai
import os
from PIL import Image, ImageTk
from dotenv import load_dotenv
import json
from datetime import datetime
import mysql.connector
from mysql.connector import Error

load_dotenv()  # Load environment variables from .env file
client = openai.OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key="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",
)


# --- Database helpers -------------------------------------------------
DB_ENABLED = False

def get_db_config_from_env():
    # Expected variables in api.env (or environment): DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        # XAMPP default user is 'root' with empty password on many local installs
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        # default database name used by this app
        "database": os.getenv("DB_NAME", "moodplant"),
    }


def try_connect_db():
    """Try to create a DB connection. Returns a connection or None. Sets DB_ENABLED flag."""
    global DB_ENABLED
    cfg = get_db_config_from_env()
    # Attempt to connect to the named database. If database doesn't exist,
    # try to create it (useful for fresh XAMPP installs) and ensure the
    # `mood` table exists.
    try:
        conn = mysql.connector.connect(
            host=cfg["host"],
            port=cfg["port"],
            user=cfg["user"],
            password=cfg["password"],
            database=cfg["database"],
        )
        if conn.is_connected():
            ensure_mood_table(conn)
            DB_ENABLED = True
            return conn
    except mysql.connector.errors.ProgrammingError as e:
        # ProgrammingError often means database does not exist; attempt create
        try:
            print("Database not found, attempting to create database:", cfg["database"])
            tmp = mysql.connector.connect(
                host=cfg["host"],
                port=cfg["port"],
                user=cfg["user"],
                password=cfg["password"],
            )
            tmp_cursor = tmp.cursor()
            tmp_cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{cfg['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci")
            tmp.commit()
            tmp_cursor.close()
            tmp.close()
            # now try reconnecting to the created database
            conn = mysql.connector.connect(
                host=cfg["host"],
                port=cfg["port"],
                user=cfg["user"],
                password=cfg["password"],
                database=cfg["database"],
            )
            if conn.is_connected():
                ensure_mood_table(conn)
                DB_ENABLED = True
                return conn
        except Exception as e2:
            print("Failed to create database:", e2)
            DB_ENABLED = False
            return None
    except Exception as e:
        print("DB connection failed:", e)
        DB_ENABLED = False
        return None


def ensure_mood_table(conn):
    """Ensure the `mood` table exists in the connected database."""
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS mood (
                ID INT AUTO_INCREMENT PRIMARY KEY,
                raw_text TEXT,
                mood TEXT,
                description TEXT,
                created_at TEXT
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
        )
        conn.commit()
        cur.close()
    except Exception as e:
        print("Failed to ensure mood table:", e)


def insert_mood_record(raw_text: str, mood: str, description: str, created_at: str):
    """Insert a record into the `mood` table. created_at should be a string like '%Y-%m-%d %H:%M'."""
    conn = try_connect_db()
    if not conn:
        return False
    try:
        cursor = conn.cursor()
        sql = "INSERT INTO mood (raw_text, mood, description, created_at) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (raw_text, mood, description, created_at))
        conn.commit()
        inserted_id = cursor.lastrowid
        cursor.close()
        conn.close()
        return inserted_id
    except Error as e:
        print("Failed to insert record:", e)
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        return False


def update_mood_record(db_id: int, raw_text: str, mood: str, description: str):
    """Update an existing mood record by its ID."""
    conn = try_connect_db()
    if not conn:
        return False
    try:
        cursor = conn.cursor()
        sql = "UPDATE mood SET raw_text=%s, mood=%s, description=%s WHERE ID=%s"
        cursor.execute(sql, (raw_text, mood, description, db_id))
        conn.commit()
        cursor.close()
        conn.close()
        return True
    except Error as e:
        print("Failed to update record:", e)
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        return False


def delete_mood_record(db_id: int):
    """Delete a mood record by its ID."""
    conn = try_connect_db()
    if not conn:
        return False
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM mood WHERE ID=%s", (db_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return True
    except Error as e:
        print("Failed to delete record:", e)
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        return False


def load_recent_moods(limit: int = 25):
    """Load recent mood records from DB ordered by ID desc. Returns list of dicts."""
    conn = try_connect_db()
    if not conn:
        return []
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(f"SELECT ID, raw_text, mood, description, created_at FROM mood ORDER BY ID DESC LIMIT %s", (limit,))
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return rows
    except Error as e:
        print("Failed to load records:", e)
        try:
            cursor.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        return []

# try an initial connection so DB_ENABLED is accurate
try_connect_db()


def analyze_mood(user_text: str):
    prompt = f"""
Kamu harus *hanya* membalas dengan JSON valid, tanpa teks tambahan.
Analisis teks berikut dan tentukan mood-nya:
{{
    "mood": "Senang / Sedih / Marah",
    "description": "Deskripsi singkat tentang suasana hati",
    "advice": "Saran positif singkat agar suasana hati lebih baik"
}}
Teks: "{user_text}"
"""
    try:
        response = client.chat.completions.create(
            model="tngtech/deepseek-r1t2-chimera:free",
            messages=[
                {"role": "system", "content": "Kamu adalah asisten yang menganalisis suasana hati pengguna berdasarkan teks."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.6,
        )

        result_text = response.choices[0].message.content.strip()
        try:
            json_start = result_text.find("{")
            json_end = result_text.rfind("}") + 1
            clean_json = result_text[json_start:json_end]
            data = json.loads(clean_json)
        except Exception:
            print("Respon mentah dari model:", result_text)
            data = {
                "mood": "Tidak diketahui",
                "description": "Format respons AI tidak sesuai JSON.",
                "advice": "Coba lagi nanti ya!"
            }

        return data

    except Exception as e:
        print("Error:", e)
        return {
            "mood": "Tidak diketahui",
            "description": "Terjadi kesalahan dalam analisis.",
            "advice": "Coba lagi nanti ya!"
        }

    except Exception as e:
        print("Error:", e)
        return {
            "mood": "Tidak diketahui",
            "description": "Terjadi kesalahan dalam analisis.",
            "advice": "Coba lagi nanti ya!"
        }


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# --- GIF helpers (top-level so other functions can reuse) ----------------
def load_gif_frames(path):
    try:
        im = Image.open(path)
    except Exception:
        return None
    frames = []
    try:
        for i in range(getattr(im, "n_frames", 1)):
            im.seek(i)
            frame = im.convert("RGBA")
            frames.append(ImageTk.PhotoImage(frame))
    except Exception:
        try:
            frames.append(ImageTk.PhotoImage(im.convert("RGBA")))
        except Exception:
            return None
    return frames


def find_gif_for_mood(mood_text: str):
    if not mood_text:
        return None
    s = mood_text.lower()
    # map common words in Indonesian/English to filenames
    if "senang" in s or "happy" in s or "bahagia" in s:
        name = "happy.gif"
    elif "sedih" in s or "sad" in s:
        name = "sad.gif"
    elif "marah" in s or "mad" in s:
        name = "mad.gif"
    else:
        return None

    # candidate directories to look for gifs
    candidates = ["venv/img", "img", "assets", "assets/gifs", "gifs"]
    for d in candidates:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    # also try relative to script
    p = os.path.join(os.path.dirname(__file__), name)
    if os.path.exists(p):
        return p
    return None


def animate_label_frames(lbl, frames, delay=120):
    """Animate frames on a label. Returns the after id."""
    if not frames or not lbl:
        return None

    def _animate(i=0):
        try:
            frm = frames[i]
            lbl.configure(image=frm)
            lbl.image = frm
            next_i = (i + 1) % len(frames)
            aid = lbl.after(delay, lambda: _animate(next_i))
            # store aid so it can be cancelled externally
            lbl._anim_aid = aid
            return aid
        except Exception:
            return None

    return _animate(0)


def restart_item_gif(internal_id, mood_text):
    """Restart the gif animation for a given item (by internal id) using mood_text."""
    widgets = items_widgets.get(internal_id)
    if not widgets:
        return
    gif_lbl = widgets.get("gif_label")
    # cancel old animation
    aid = widgets.get("anim_after_id")
    try:
        if gif_lbl and aid:
            gif_lbl.after_cancel(aid)
    except Exception:
        pass

    # find new gif
    gif_path = None
    try:
        gif_path = find_gif_for_mood(mood_text)
    except Exception:
        gif_path = None

    if gif_path:
        frames = load_gif_frames(gif_path)
        if frames and gif_lbl:
            # set new animation
            new_aid = animate_label_frames(gif_lbl, frames)
            widgets["gif_frames"] = frames
            widgets["anim_after_id"] = new_aid
            return

    # fallback: show text label
    try:
        if gif_lbl:
            gif_lbl.configure(image=None, text="GIF")
            widgets["gif_frames"] = None
            widgets["anim_after_id"] = None
    except Exception:
        pass


app = ctk.CTk()
app.title("MoodPlant")

screen_width = app.winfo_screenwidth()
screen_height = app.winfo_screenheight()

x = (screen_width - 800) // 2
y = (screen_height - 400) // 2

app.geometry(f"800x400+{x}+{y}")

# Create the CTkFrame
main_frame = ctk.CTkFrame(app, fg_color="#FFF8E7") # Example background color

# Use pack to make the frame fill the parent
main_frame.pack(fill="both", expand=True)

image = Image.open("venv/img/Logo MoodPlant.png")

# Convert to CTkImage (you can set size)
ctk_image = ctk.CTkImage(light_image=image, dark_image=image, size=(170, 100))

image_label = ctk.CTkLabel(main_frame, image=ctk_image, text="")
image_label.pack(pady=0)
image_label.place(relx=0.2, rely=0.15, anchor="center")

def button_event():
    print("button pressed")

button1 = ctk.CTkButton(
    master=main_frame,
    text="Add",
    command=button_event,
    fg_color="#7DBE7D",
    width=130,
    height=40,
    font=("Times New Roman", 20, "bold"),
)
button1.pack(pady=10)
button1.place(relx=0.4, rely=0.17, anchor="center")

button2 = ctk.CTkButton(
    master=main_frame,
    text="Edit",
    command=button_event,
    fg_color="#D9B68B",
    width=130,
    height=40,
    font=("Times New Roman", 20, "bold"),
    text_color="#4B3F2F"
)
button2.pack(pady=10)
button2.place(relx=0.57, rely=0.17, anchor="center")

button3 = ctk.CTkButton(
    master=main_frame,
    text="Delete",
    command=button_event,
    fg_color="#E07A5F",
    width=130,
    height=40,
    font=("Times New Roman", 20, "bold"),
    text_color="#4B3F2F"
)
button3.pack(pady=10)
button3.place(relx=0.74, rely=0.17, anchor="center")

# === SCROLLABLE AREA ===
scrollable_frame = ctk.CTkScrollableFrame(main_frame, width=350, height=350, fg_color="#FFF8E7")
scrollable_frame.place(relx=0.3, rely=0.70, anchor="center")

# === STYLING ===
ITEM_BG = "#F3EED9"
BORDER_COLOR = "#4B3F2F"

# In-memory item management for edit/delete/select
next_item_id = 1
items_data = {}       # id -> {title, details}
items_widgets = {}    # id -> {'frame','title_label','desc_label'}
selected_item_id = None
SELECT_HIGHLIGHT = "#7DBE7D"

# === PLACEHOLDER GENERATOR ===
def create_placeholder_item(item_id="Data 1", keterangan="Keterangan", raw_text=None, meta=None):
    """Create an item in the scrollable list and register it for edit/delete/select.

    Returns the internal numeric id for the created item.
    """
    global next_item_id, items_data, items_widgets

    internal_id = next_item_id
    next_item_id += 1

    item_frame = ctk.CTkFrame(
        scrollable_frame,
        width=300,
        height=100,
        corner_radius=10,
        fg_color=ITEM_BG,
        border_width=2,
        border_color=BORDER_COLOR
    )
    # Pack the outer bordered frame and prevent it from shrinking
    item_frame.pack(padx=10, pady=8, fill="x")
    item_frame.pack_propagate(False)

    # Create an inner content frame so children don't overlap the border
    # Leave a small padding equal to the border to visually separate content
    INNER_PAD = 4
    content_frame = ctk.CTkFrame(item_frame, fg_color=ITEM_BG)
    content_frame.pack(fill="both", expand=True, padx=INNER_PAD, pady=INNER_PAD)

    # Placeholder box for GIF (inside content_frame now)
    gif_placeholder = ctk.CTkFrame(
        content_frame,
        width=80,
        height=80,
        fg_color="#D9D9D9",
        corner_radius=8
    )
    gif_placeholder.pack(side="left", padx=10, pady=10)
    gif_placeholder.pack_propagate(False)

    # Try to load mood-specific GIF and play it. We'll keep frames and
    # animation id in items_widgets so we can cancel when removing the item.
    def load_gif_frames(path):
        try:
            im = Image.open(path)
        except Exception:
            return None
        frames = []
        try:
            for i in range(getattr(im, "n_frames", 1)):
                im.seek(i)
                frame = im.convert("RGBA")
                frames.append(ImageTk.PhotoImage(frame))
        except Exception:
            try:
                frames.append(ImageTk.PhotoImage(im.convert("RGBA")))
            except Exception:
                return None
        return frames

    def find_gif_for_mood(mood_text: str):
        if not mood_text:
            return None
        s = mood_text.lower()
        # map common words in Indonesian/English to filenames
        if "senang" in s or "happy" in s or "bahagia" in s:
            name = "happy.gif"
        elif "sedih" in s or "sad" in s:
            name = "sad.gif"
        elif "marah" in s or "marah" in s or "mad" in s:
            name = "mad.gif"
        else:
            return None

        # candidate directories to look for gifs
        candidates = ["venv/img", "img", "assets", "assets/gifs", "gifs"]
        for d in candidates:
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
        # also try relative to script
        p = os.path.join(os.path.dirname(__file__), name)
        if os.path.exists(p):
            return p
        return None

    gif_label = None
    gif_frames = None
    anim_after_id = None
    mood_value = None
    if meta:
        mood_value = meta.get("mood") or meta.get("mood_text")
    # find gif path
    gif_path = None
    try:
        gif_path = find_gif_for_mood(mood_value if mood_value else item_id)
    except Exception:
        gif_path = None

    if gif_path:
        # Use a CTkLabel to host the image; we'll update it with frames
        gif_label = ctk.CTkLabel(gif_placeholder, image=None, text="")
        gif_label.pack(expand=True)
        gif_frames = load_gif_frames(gif_path)
        if gif_frames:
            # animation function
            def _animate(i=0, lbl=gif_label, frames=gif_frames):
                try:
                    frm = frames[i]
                    lbl.configure(image=frm)
                    lbl.image = frm
                    next_i = (i + 1) % len(frames)
                    aid = lbl.after(120, lambda: _animate(next_i, lbl, frames))
                    return aid
                except Exception:
                    return None

            # start animation and store id after it returns
            try:
                anim_after_id = _animate(0)
            except Exception:
                anim_after_id = None
        else:
            # failed to load gif frames, show fallback label
            gif_label.destroy()
            gif_label = ctk.CTkLabel(gif_placeholder, text="GIF", text_color="#333", font=("Arial", 14, "bold"))
            gif_label.pack(expand=True)
    else:
        gif_label = ctk.CTkLabel(gif_placeholder, text="GIF", text_color="#333", font=("Arial", 14, "bold"))
        gif_label.pack(expand=True)

    # Right side — Texts (inside content_frame)
    text_frame = ctk.CTkFrame(content_frame, fg_color="transparent")
    text_frame.pack(side="left", padx=15, fill="both", expand=True)

    title_label = ctk.CTkLabel(text_frame, text=item_id, font=("Times New Roman", 18, "bold"), text_color="#333")
    title_label.pack(anchor="w")

    desc_label = ctk.CTkLabel(text_frame, text=keterangan, font=("Arial", 14), text_color="#4B3F2F")
    desc_label.pack(anchor="w", pady=(5, 0))

    # store data and widget refs
    # Store optional raw text and analysis metadata alongside displayed summary
    entry = {"title": item_id, "details": keterangan}
    # store raw story if provided
    if raw_text is not None:
        entry["raw"] = raw_text

    # merge meta and ensure time exists
    timestamp = None
    if meta:
        for k, v in meta.items():
            entry[k] = v
        timestamp = meta.get("time")
        # store db_id if provided in meta (may be named db_id or ID)
        db_id = meta.get("db_id") or meta.get("ID") or meta.get("id")
        if db_id is not None:
            try:
                entry["db_id"] = int(db_id)
            except Exception:
                entry["db_id"] = db_id

    if not timestamp:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry["time"] = timestamp

    items_data[internal_id] = entry
    items_widgets[internal_id] = {
        "frame": item_frame,
        "title_label": title_label,
        "desc_label": desc_label,
        "gif_label": gif_label,
        "gif_frames": gif_frames,
        "anim_after_id": anim_after_id,
    }

    # clicking the item selects it for edit/delete
    def _on_click(event, iid=internal_id):
        select_item(iid)

    # bind clicks to the outer frame and inner content so clicks register anywhere
    item_frame.bind("<Button-1>", _on_click)
    content_frame.bind("<Button-1>", _on_click)
    text_frame.bind("<Button-1>", _on_click)
    title_label.bind("<Button-1>", _on_click)
    desc_label.bind("<Button-1>", _on_click)

    return internal_id


# === GENERATE SAMPLE PLACEHOLDERS ===
def populate_from_db_or_samples():
    """Populate the scrollable list from DB if available, otherwise create sample placeholders."""
    try:
        rows = load_recent_moods(25)
        if rows:
            # rows are ordered by newest first; create items in that order
            for r in rows:
                title = r.get("mood") or "(no mood)"
                desc = r.get("description") or ""
                raw = r.get("raw_text")
                time = r.get("created_at")
                dbid = r.get("ID") or r.get("id")
                summary = f"{title} — {desc}"
                meta = {"mood": title, "description": desc, "time": time, "db_id": dbid}
                create_placeholder_item(title, summary, raw_text=raw, meta=meta)
            return
    except Exception:
        pass

    # fallback: show a single 'no data' template (no sample entries)
    create_placeholder_item("Tidak ada data", "Belum ada mood yang tercatat. Klik Add untuk menambah.", raw_text=None, meta={"mood": None})


# populate UI
populate_from_db_or_samples()


def select_item(iid):
    """Select an item by internal id and update visual highlight."""
    global selected_item_id
    # un-highlight previous
    if selected_item_id in items_widgets:
        prev_frame = items_widgets[selected_item_id]["frame"]
        try:
            prev_frame.configure(border_color=BORDER_COLOR)
        except Exception:
            pass

    selected_item_id = iid

    # highlight current
    if iid in items_widgets:
        cur_frame = items_widgets[iid]["frame"]
        try:
            cur_frame.configure(border_color=SELECT_HIGHLIGHT)
        except Exception:
            pass

    # render details for the newly selected item
    try:
        render_detail_for(iid)
    except Exception:
        # fail silently if UI not ready
        pass

detail_frame = ctk.CTkFrame(main_frame, fg_color="#FFF8E7", width=350, height=275, border_width=2, border_color=BORDER_COLOR)
detail_frame.place(relx=0.75, rely=0.63, anchor="center")
detail_frame.pack_propagate(False)


def clear_detail():
    """Remove all widgets from the detail_frame and show a placeholder message."""
    for w in detail_frame.winfo_children():
        try:
            w.destroy()
        except Exception:
            pass

    placeholder = ctk.CTkLabel(detail_frame, text="Pilih item untuk melihat detail", font=("Arial", 14), text_color="#4B3F2F", wraplength=320)
    placeholder.place(relx=0.5, rely=0.45, anchor="center")


def render_detail_for(iid):
    """Render the detail view for the given internal item id.

    Reads from items_data and populates `detail_frame` with title and details.
    """
    clear_detail()
    if iid is None:
        return

    data = items_data.get(iid)
    if not data:
        return

    title = data.get("title", "(no title)")
    details = data.get("details", "(no details)")
    # Top area: title and time in one row
    top_row = ctk.CTkFrame(detail_frame, fg_color="transparent")
    top_row.pack(fill="x", padx=12, pady=(12, 2))

    h = ctk.CTkLabel(top_row, text=title, font=("Times New Roman", 16, "bold"), text_color="#333333")
    h.pack(side="left", anchor="w")

    time_text = data.get("time")
    if time_text:
        time_lbl = ctk.CTkLabel(top_row, text=time_text, font=("Arial", 10), text_color="#666666")
        time_lbl.pack(side="right", anchor="e")

    # small separator
    divider = ctk.CTkFrame(detail_frame, height=1, fg_color="#E6E0D5")
    divider.pack(fill="x", padx=12, pady=(6, 6))

    # Mood row
    mood_row = ctk.CTkFrame(detail_frame, fg_color="transparent")
    mood_row.pack(fill="x", padx=12)
    mood_text = data.get("mood") or "-"
    mood_lbl = ctk.CTkLabel(mood_row, text=f"Mood: {mood_text}", font=("Arial", 12, "bold"), text_color="#4B3F2F")
    mood_lbl.pack(side="left", anchor="w")

    # Story area (compact)
    raw = data.get("raw")
    content_text = raw if raw is not None else details
    story_box = ctk.CTkFrame(detail_frame, fg_color="#FFFFFF", corner_radius=8, border_width=1, border_color="#CFC8B8", height=60)
    story_box.pack(fill="x", padx=12, pady=(8, 6))
    story_box.pack_propagate(False)

    story_widget = ctk.CTkTextbox(story_box, wrap="word", fg_color="#FFFFFF", text_color="#000000")
    story_widget.pack(fill="both", expand=True, padx=6, pady=6)
    story_widget.insert("1.0", content_text)
    story_widget.configure(state="disabled")

    # Solution area: larger and allowed to expand; put it in a frame that expands
    sol_outer = ctk.CTkFrame(detail_frame, fg_color="transparent")
    sol_outer.pack(fill="both", expand=True, padx=12, pady=(6, 12))

    solution_box = ctk.CTkFrame(sol_outer, fg_color="#FFFBEA", corner_radius=8, border_width=1, border_color="#E6D8AD")
    solution_box.pack(fill="both", expand=True)
    solution_box.pack_propagate(False)

    sol_label = ctk.CTkLabel(solution_box, text="Solusi AI", font=("Times New Roman", 14, "bold"), text_color="#333333")
    sol_label.pack(anchor="nw", padx=8, pady=(8, 4))

    advice_text = data.get("advice") or data.get("details", "Tidak ada saran dari AI.")
    sol_textbox = ctk.CTkTextbox(solution_box, wrap="word", fg_color="#FFFBEA", text_color="#333333")
    sol_textbox.pack(fill="both", expand=True, padx=8, pady=(0, 8))
    sol_textbox.insert("1.0", advice_text)
    sol_textbox.configure(state="disabled")



def edit_entry():
    """Open an edit popup for the currently selected item."""
    global selected_item_id
    if selected_item_id is None:
        show_message("No item selected", "Please select an item to edit.")
        return

    data = items_data.get(selected_item_id)
    if not data:
        show_message("Item missing", "Selected item data not found.")
        return

    popup = ctk.CTkToplevel(app)
    popup.title("Edit entry")
    # center popup relative to main window
    try:
        pw, ph = 520, 420
        px = app.winfo_rootx() + (app.winfo_width() - pw) // 2
        py = app.winfo_rooty() + (app.winfo_height() - ph) // 2
        popup.geometry(f"{pw}x{ph}+{px}+{py}")
    except Exception:
        try:
            popup.geometry("520x420")
        except Exception:
            pass
    popup.transient(app)
    popup.grab_set()

    POPUP_BG = "#F3EED9"
    try:
        popup.configure(fg_color=POPUP_BG)
    except Exception:
        pass

    content = ctk.CTkFrame(popup, fg_color=POPUP_BG)
    content.pack(fill="both", expand=True)

    h1 = ctk.CTkLabel(content, text="Edit entry", font=("Times New Roman", 16, "bold"))
    h1.pack(pady=(12, 6))

    # Raw text box (full content)
    raw_label = ctk.CTkLabel(content, text="Full text:")
    raw_label.pack(pady=(6, 0), padx=16, anchor="w")
    raw_box = ctk.CTkFrame(content, fg_color="#FFFFFF", corner_radius=8, border_width=1, border_color="#CFC8B8", height=100)
    raw_box.pack(fill="both", padx=16, pady=(0, 8), expand=False)
    raw_box.pack_propagate(False)
    raw_text = ctk.CTkTextbox(raw_box, wrap="word", fg_color="#FFFFFF", text_color="#000000")
    raw_text.pack(fill="both", expand=True, padx=8, pady=8)
    raw_text.insert("1.0", data.get("raw", data.get("details", "")))

    # Mood input (OptionMenu for tidy UI)
    mood_label = ctk.CTkLabel(content, text="Mood:")
    mood_label.pack(pady=(6, 0), padx=16, anchor="w")
    mood_options = ["Senang", "Sedih", "Marah", "Netral", "Tidak diketahui"]
    # use a StringVar to hold current selection
    mood_var = ctk.StringVar(value=data.get("mood", "Tidak diketahui"))
    try:
        mood_menu = ctk.CTkOptionMenu(content, values=mood_options, variable=mood_var)
        mood_menu.pack(fill="x", padx=16, pady=(0, 8))
    except Exception:
        # fallback to entry if OptionMenu not available
        mood_entry = ctk.CTkEntry(content)
        mood_entry.pack(fill="x", padx=16, pady=(0, 8))
        mood_entry.insert(0, data.get("mood", ""))

    # Short description
    desc_label2 = ctk.CTkLabel(content, text="Short description:")
    desc_label2.pack(pady=(6, 0), padx=16, anchor="w")
    desc_entry = ctk.CTkTextbox(content, wrap="word", fg_color="#FFFFFF", text_color="#000000", height=4)
    desc_entry.pack(fill="both", padx=16, pady=(0, 8))
    desc_entry.insert("1.0", data.get("description", data.get("details", "")))

    btn_frame = ctk.CTkFrame(content, fg_color="transparent")
    btn_frame.pack(fill="x", padx=16, pady=12)

    def _save_edit():
        new_raw = raw_text.get("1.0", "end").strip()
        # read mood from OptionMenu if present, otherwise from entry
        try:
            new_mood = mood_var.get().strip()
        except Exception:
            try:
                new_mood = mood_entry.get().strip()
            except Exception:
                new_mood = ""
        new_desc = desc_entry.get("1.0", "end").strip()

        # update in-memory
        items_data[selected_item_id]["raw"] = new_raw
        items_data[selected_item_id]["mood"] = new_mood
        items_data[selected_item_id]["description"] = new_desc
        advice = items_data[selected_item_id].get("advice", "")
        if new_mood:
            items_data[selected_item_id]["details"] = f"{new_mood} — {new_desc}\n💡 {advice}"
        else:
            items_data[selected_item_id]["details"] = new_desc


        # persist to DB if db_id exists and show result
        db_update_ok = True
        try:
            dbid = items_data[selected_item_id].get("db_id")
            if dbid:
                try:
                    db_update_ok = update_mood_record(int(dbid), new_raw, new_mood, new_desc)
                except Exception:
                    db_update_ok = False
        except Exception:
            db_update_ok = False

        # update UI label and restart GIF for the item
        widgets = items_widgets.get(selected_item_id)
        if widgets:
            try:
                widgets["desc_label"].configure(text=items_data[selected_item_id]["details"])
            except Exception:
                pass
        # restart gif according to new mood
        try:
            restart_item_gif(selected_item_id, new_mood)
        except Exception:
            pass

        # show feedback to user
        if db_update_ok:
            show_message("Berhasil", "Entry berhasil diperbarui.")
        else:
            show_message("Perhatian", "Perubahan disimpan secara lokal. Update DB gagal atau tidak tersedia.")

        try:
            render_detail_for(selected_item_id)
        except Exception:
            pass
        try:
            popup.grab_release()
        except Exception:
            pass
        popup.destroy()

    save_btn = ctk.CTkButton(btn_frame, text="Submit", command=_save_edit, fg_color="#7DBE7D")
    save_btn.pack(side="right", padx=(6, 0))

    def _cancel_edit():
        try:
            popup.grab_release()
        except Exception:
            pass
        popup.destroy()

    cancel_btn = ctk.CTkButton(btn_frame, text="Cancel", command=_cancel_edit, fg_color="#D9B68B")
    cancel_btn.pack(side="right")


def delete_entry():
    """Delete the currently selected item after confirmation."""
    global selected_item_id
    if selected_item_id is None:
        show_message("No item selected", "Please select an item to delete.")
        return

    # simple confirm popup
    confirm = ctk.CTkToplevel(app)
    confirm.title("Confirm delete")
    confirm.geometry("320x140")
    confirm.transient(app)
    confirm.grab_set()

    lbl = ctk.CTkLabel(confirm, text="Are you sure you want to delete this entry?", wraplength=280)
    lbl.pack(pady=12, padx=12)

    def _do_delete():
        global selected_item_id
        # attempt to delete from DB if the item has a db_id
        try:
            data_for_del = items_data.get(selected_item_id)
            if data_for_del:
                dbid = data_for_del.get("db_id")
                if dbid:
                    try:
                        delete_mood_record(int(dbid))
                    except Exception:
                        pass
        except Exception:
            pass

        widgets = items_widgets.pop(selected_item_id, None)
        if widgets:
            try:
                # cancel any gif animation scheduled
                gif_lbl = widgets.get("gif_label")
                aid = widgets.get("anim_after_id")
                try:
                    if gif_lbl and aid:
                        gif_lbl.after_cancel(aid)
                except Exception:
                    pass
                widgets["frame"].destroy()
            except Exception:
                pass
        items_data.pop(selected_item_id, None)
        # if deleted item was selected, clear selection and detail view
        try:
            if selected_item_id not in items_data:
                selected_item_id = None
                clear_detail()
        except Exception:
            pass
        try:
            confirm.grab_release()
        except Exception:
            pass
        confirm.destroy()

    btnf = ctk.CTkFrame(confirm, fg_color="transparent")
    btnf.pack(fill="x", padx=12, pady=8)
    btn_yes = ctk.CTkButton(btnf, text="Delete", command=_do_delete, fg_color="#E07A5F")
    btn_yes.pack(side="right", padx=(6, 0))
    btn_no = ctk.CTkButton(btnf, text="Cancel", command=lambda: (confirm.grab_release(), confirm.destroy()), fg_color="#D9B68B")
    btn_no.pack(side="right")


def show_message(title, message):
    m = ctk.CTkToplevel(app)
    m.title(title)
    m.geometry("320x120")
    m.transient(app)
    lbl = ctk.CTkLabel(m, text=message, wraplength=280)
    lbl.pack(padx=12, pady=18)
    ok = ctk.CTkButton(m, text="OK", command=lambda: (m.destroy()))
    ok.pack(pady=6)

# Bind Edit/Delete buttons
try:
    button2.configure(command=edit_entry)
    button3.configure(command=delete_entry)
except Exception:
    pass

def add_entry():
    """Open a modal popup to add a new daily experience entry.

    The popup collects a short title and a multiline description. On save,
    it creates a new placeholder item inside the scrollable frame.
    """
    popup = ctk.CTkToplevel(app)
    popup.title("Add new mood")
    popup.geometry("480x380")
    popup.transient(app)
    popup.grab_set()

    # set background color and make content area match
    POPUP_BG = "#F3EED9"
    try:
        popup.configure(fg_color=POPUP_BG)
    except Exception:
        # some CTk versions don't accept fg_color on Toplevel
        pass
    

    # Try to center popup relative to main window
    try:
        pw, ph = 420, 320
        px = app.winfo_rootx() + (app.winfo_width() - pw) // 2
        py = app.winfo_rooty() + (app.winfo_height() - ph) // 2
        popup.geometry(f"{pw}x{ph}+{px}+{py}")
    except Exception:
        pass

    # Create a content frame with the popup background so spacing looks consistent
    content = ctk.CTkFrame(popup, fg_color=POPUP_BG)
    content.pack(fill="both", expand=True)

    h1 = ctk.CTkLabel(content, text="Add new mood", font=("Times New Roman", 18, "bold"), text_color="#000000")
    h1.pack(pady=(16, 4), padx=16)

    h2 = ctk.CTkLabel(content, text="Ceritakan apa yang kamu alami hari ini", font=("Arial", 12), text_color="#333333")
    h2.pack(pady=(0, 12), padx=16)

    # boxed multiline textbox: wrap it in a frame with a border to look like a box
    box_frame = ctk.CTkFrame(content, fg_color="#FFFFFF", corner_radius=8, border_width=1, border_color="#CFC8B8", height=100)
    box_frame.pack(fill="both", padx=16, pady=(0, 12), expand=True)
    box_frame.pack_propagate(False)

    # Make the textbox background white so it looks like a boxed input area
    desc_text = ctk.CTkTextbox(box_frame, wrap="word", fg_color="#FFFFFF", text_color="#000000")
    desc_text.pack(fill="both", expand=True, padx=8, pady=8)

    btn_frame = ctk.CTkFrame(content, fg_color="transparent")
    btn_frame.pack(fill="x", padx=16, pady=12)

    def _save():
        # Ambil teks dari input box
        details = desc_text.get("1.0", "end").strip() or "(no details)"
        first_line = details.splitlines()[0] if details else "Untitled"
        title = first_line if len(first_line) <= 40 else first_line[:37] + "..."

        # Tambahkan indikator proses
        loading_label = ctk.CTkLabel(content, text="⏳ Menganalisis mood kamu...", text_color="#333333")
        loading_label.pack(pady=(5, 5))
        app.update()

        # === Panggil fungsi analisis mood yang sudah kamu buat di awal ===
        result = analyze_mood(details)

        # Ambil hasil dari JSON yang dikembalikan
        mood = result.get("mood", "Tidak diketahui")
        desc = result.get("description", "")
        advice = result.get("advice", "")

        # Gabungkan hasil analisis jadi teks singkat untuk ditampilkan di daftar
        summary = f"{mood} — {desc}\n💡 {advice}"

        # Persist to DB if configured and capture inserted ID
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        inserted_id = None
        try:
            inserted_id = insert_mood_record(details, mood, desc, created_at)
        except Exception:
            inserted_id = None

        # Add to UI list (include db_id in meta if saved)
        meta = {"mood": mood, "description": desc, "advice": advice, "time": created_at}
        if inserted_id:
            try:
                meta["db_id"] = int(inserted_id)
            except Exception:
                meta["db_id"] = inserted_id

        new_id = create_placeholder_item(mood, summary, raw_text=details, meta=meta)

        # automatically select the newly added item and render details
        try:
            select_item(new_id)
        except Exception:
            pass

        # Update tampilan status dan tutup popup
        loading_label.configure(text="✅ Mood berhasil ditambahkan!", text_color="#2E7D32")
        app.update()

        try:
            popup.grab_release()
        except Exception:
            pass
        popup.destroy()


    save_btn = ctk.CTkButton(btn_frame, text="Submit", command=_save, fg_color="#7DBE7D")
    save_btn.pack(side="right", padx=(6, 0))

    def _cancel():
        
        try:
            popup.grab_release()
        except Exception:
            pass
        popup.destroy()

    cancel_btn = ctk.CTkButton(btn_frame, text="Cancel", command=_cancel, fg_color="#D9B68B")
    cancel_btn.pack(side="right")

# Rebind the Add button to open the add-entry popup
try:
    button1.configure(command=add_entry)
except Exception:
    # If button1 isn't in scope for some reason, ignore silently
    pass


app.mainloop()