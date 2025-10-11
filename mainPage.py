import customtkinter as ctk
from PIL import Image, ImageTk


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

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

# === PLACEHOLDER GENERATOR ===
def create_placeholder_item(item_id="Data 1", keterangan="Keterangan"):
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

    # Add “GIF” text inside placeholder
    gif_label = ctk.CTkLabel(gif_placeholder, text="GIF", text_color="#333", font=("Arial", 14, "bold"))
    gif_label.pack(expand=True)

    # Right side — Texts (inside content_frame)
    text_frame = ctk.CTkFrame(content_frame, fg_color="transparent")
    text_frame.pack(side="left", padx=15, fill="both", expand=True)

    title_label = ctk.CTkLabel(text_frame, text=item_id, font=("Times New Roman", 18, "bold"), text_color="#333")
    title_label.pack(anchor="w")

    desc_label = ctk.CTkLabel(text_frame, text=keterangan, font=("Arial", 14), text_color="#4B3F2F")
    desc_label.pack(anchor="w", pady=(5, 0))


# === GENERATE SAMPLE PLACEHOLDERS ===
for i in range(1, 6):
    create_placeholder_item(f"Data {i}", "Contoh keterangan item")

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
        # For this popup we only store the textarea content; create a short title from the first line
        details = desc_text.get("1.0", "end").strip() or "(no details)"
        first_line = details.splitlines()[0] if details else "Untitled"
        title = first_line if len(first_line) <= 40 else first_line[:37] + "..."
        create_placeholder_item(title, details)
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