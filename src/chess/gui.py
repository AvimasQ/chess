from __future__ import annotations

import copy
import tkinter as tk
import tkinter.font as tkfont
import traceback
from tkinter import filedialog, messagebox

from .history import HistoryError, HistoryStore
from .pgn import PgnError, export_pgn
from .logic import (
    DEFAULT_LAYOUT,
    PROMOTION_PIECES,
    Bishop,
    GameEndError,
    GameError,
    King,
    Knight,
    Pawn,
    Queen,
    Rook,
    ng_board,
)


DEFAULT_WIDTH = 960
DEFAULT_HEIGHT = 720
MIN_WIDTH = 720
MIN_HEIGHT = 560

BG = "#efe7d8"
PANEL = "#fffaf2"
BORDER = "#d8ccb8"
TEXT = "#2b2b2b"
MUTED = "#6b6257"
ACCENT = "#8b5a2b"
ACCENT_ACTIVE = "#6f4620"
SECONDARY = "#d9c7a7"
SECONDARY_ACTIVE = "#c7b28d"

LIGHT_COLOR = "#f0d9b5"
DARK_COLOR = "#b58863"
SELECT_COLOR = "#f6f669"
LAST_MOVE_COLOR = "#d4a017"
HINT_COLOR = "#3a6b35"

_SYMBOLS = {
    Pawn: "♟",
    Knight: "♞",
    Bishop: "♝",
    Rook: "♜",
    Queen: "♛",
    King: "♚",
}

_PROMOTION_OPTIONS = (
    ("q", Queen, "Ферзь"),
    ("r", Rook, "Ладья"),
    ("b", Bishop, "Слон"),
    ("n", Knight, "Конь"),
)

# Размеры шрифтов (базовый размер, начертание, минимальный размер).
_FONT_BASES = {
    "title": (34, "bold", 22),
    "heading": (19, "bold", 14),
    "subtitle": (12, "normal", 9),
    "normal": (12, "normal", 9),
    "button": (12, "bold", 9),
    "small": (10, "normal", 8),
    "symbol": (30, "normal", 20),
}


def _banner_for_result(result: str) -> tuple[str, str]:
    if result.startswith("Мат!"):
        if "белых" in result:
            return "ПОБЕДА БЕЛЫХ", "Мат"
        return "ПОБЕДА ЧЁРНЫХ", "Мат"
    if result.startswith("Пат"):
        return "НИЧЬЯ", "Пат"
    if "недостатку материала" in result:
        return "НИЧЬЯ", "Недостаточно материала"
    if "Победа белых" in result:
        return "ПОБЕДА БЕЛЫХ", result
    if "Победа чёрных" in result:
        return "ПОБЕДА ЧЁРНЫХ", result
    return "НИЧЬЯ", result


class ChessApp:
    def __init__(self, root: tk.Tk, history: HistoryStore | None = None):
        self.root = root
        self.root.title("Шахматы")
        self.root.geometry(f"{DEFAULT_WIDTH}x{DEFAULT_HEIGHT}")
        self.root.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.root.resizable(True, True)
        self.root.configure(bg=BG)

        self.store = history if history is not None else HistoryStore()
        self.current_screen = "menu"
        self.screen_frame: tk.Frame | None = None
        self.message = ""

        self._init_fonts()
        self._clear_widget_refs()
        self._reset_game_state()

        self.replay_game: dict | None = None
        self.replay_moves: list[tuple[int, int, int, int]] = []
        self.replay_index = 0
        self.replay_board = None
        self.replay_playing = False
        self.replay_auto_job = None
        self.replay_error = ""

        self.root.report_callback_exception = self._report_callback_exception
        self.root.bind("<Configure>", self._on_root_configure)
        self.root.bind("<Control-z>", lambda event: self.undo_move())
        self.show_main_menu()

    def _init_fonts(self) -> None:
        self.fonts: dict[str, tkfont.Font] = {}
        self._font_mins: dict[str, int] = {}
        self._font_scale = 1.0
        for name, (size, weight, min_size) in _FONT_BASES.items():
            self.fonts[name] = tkfont.Font(
                root=self.root, family="DejaVu Sans", size=size, weight=weight
            )
            self._font_mins[name] = min_size

    def _resize_fonts(self, width: int, height: int) -> None:
        if width <= 1 or height <= 1:
            return
        scale = min(width / DEFAULT_WIDTH, height / DEFAULT_HEIGHT)
        scale = max(0.75, min(1.5, scale))
        if abs(scale - self._font_scale) < 0.04:
            return
        self._font_scale = scale
        for name, font in self.fonts.items():
            base_size = _FONT_BASES[name][0]
            font.configure(size=max(self._font_mins[name], round(base_size * scale)))

    def _on_root_configure(self, event: tk.Event) -> None:
        if event.widget is self.root:
            self._resize_fonts(event.width, event.height)

    def _report_callback_exception(self, exc_type, exc_value, exc_tb) -> None:
        traceback.print_exception(exc_type, exc_value, exc_tb)
        try:
            messagebox.showerror("Ошибка", f"Произошла ошибка:\n{exc_value}", parent=self.root)
        except tk.TclError:
            pass

    def _reset_game_state(self) -> None:
        self.board = ng_board(DEFAULT_LAYOUT)
        self.move_history: list[tuple[int, int, int, int]] = []
        self.undo_stack: list[tuple[object, tuple[int, int, int, int] | None]] = []
        self.last_move: tuple[int, int, int, int] | None = None
        self.selected: tuple[int, int] | None = None
        self.selected_moves: list[tuple[int, int]] = []
        self.game_over = False
        self.game_message = ""
        self.saved_history = False

    def _clear_widget_refs(self) -> None:
        self.game_canvas = None
        self.game_holder = None
        self.game_size = 0
        self.game_status_var = None
        self.undo_button = None
        self.game_overlay = None
        self.game_overlay_title = None
        self.game_overlay_subtitle = None
        self.history_listbox = None
        self.history_games: list[dict] = []
        self.history_status_var = None
        self.settings_var = None
        self.settings_status_var = None
        self.replay_canvas = None
        self.replay_holder = None
        self.replay_size = 0
        self.replay_status_var = None
        self.replay_buttons: dict[str, tk.Button] = {}

    def _make_button(self, parent, text: str, command, primary: bool = False) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=self.fonts["button"],
            bg=ACCENT if primary else SECONDARY,
            fg="#ffffff" if primary else TEXT,
            activebackground=ACCENT_ACTIVE if primary else SECONDARY_ACTIVE,
            activeforeground="#ffffff" if primary else TEXT,
            disabledforeground="#9a9a9a",
            relief="flat",
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
            highlightthickness=0,
        )

    def _switch_screen(self, name: str, builder) -> None:
        self._cancel_replay_auto()
        if self.screen_frame is not None and self.screen_frame.winfo_exists():
            self.screen_frame.destroy()
        self.current_screen = name
        self._clear_widget_refs()
        self.screen_frame = tk.Frame(self.root, bg=BG)
        self.screen_frame.pack(fill="both", expand=True)
        builder(self.screen_frame)

    # ------------------------------------------------------------------ Меню
    def _build_main_menu(self, parent: tk.Frame) -> None:
        wrapper = tk.Frame(parent, bg=BG)
        wrapper.pack(fill="both", expand=True)
        wrapper.grid_rowconfigure(0, weight=1)
        wrapper.grid_columnconfigure(0, weight=1)

        card = tk.Frame(
            wrapper, bg=PANEL, padx=36, pady=28,
            highlightthickness=1, highlightbackground=BORDER,
        )
        card.grid(row=0, column=0)

        tk.Label(card, text="♞", font=self.fonts["symbol"], bg=PANEL, fg=ACCENT).pack()
        tk.Label(card, text="ШАХМАТЫ", font=self.fonts["title"], bg=PANEL, fg=TEXT).pack()
        tk.Label(
            card, text="Игра для двух игроков на одном устройстве",
            font=self.fonts["subtitle"], bg=PANEL, fg=MUTED,
        ).pack(pady=(2, 18))

        buttons = tk.Frame(card, bg=PANEL)
        buttons.pack(fill="x")

        def add_button(text: str, command, primary: bool = False) -> None:
            button = self._make_button(buttons, text, command, primary)
            button.configure(width=24)
            button.pack(fill="x", pady=5)

        if self.move_history and not self.game_over:
            add_button("Продолжить партию", self.show_game, primary=True)
            add_button("Новая игра", self.start_new_game)
        else:
            add_button("Новая игра", self.start_new_game, primary=True)
        add_button("История игр", self.show_history)
        add_button("Настройки", self.show_settings)
        add_button("Выход", self.root.destroy)

        info = f"Сохранено игр: {len(self.store.games)} из {self.store.max_games}"
        tk.Label(card, text=info, font=self.fonts["small"], bg=PANEL, fg=MUTED).pack(pady=(16, 0))

    def show_main_menu(self) -> None:
        self._switch_screen("menu", self._build_main_menu)

    # ------------------------------------------------------------------ Игра
    def start_new_game(self) -> None:
        self._reset_game_state()
        self.message = ""
        self.show_game()

    def show_game(self) -> None:
        self._switch_screen("game", self._build_game_screen)

    def _build_game_screen(self, parent: tk.Frame) -> None:
        parent.grid_rowconfigure(1, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        top = tk.Frame(parent, bg=BG)
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        top.grid_columnconfigure(1, weight=1)

        back = self._make_button(top, "← Меню", self.show_main_menu)
        back.grid(row=0, column=0, sticky="w")

        self.game_status_var = tk.StringVar(master=self.root, value="")
        tk.Label(
            top, textvariable=self.game_status_var, font=self.fonts["heading"],
            bg=BG, fg=TEXT, anchor="w",
        ).grid(row=0, column=1, sticky="ew", padx=14)

        self.undo_button = self._make_button(top, "Отменить ход", self.undo_move)
        self.undo_button.grid(row=0, column=2, padx=(0, 8))

        new_button = self._make_button(top, "Новая партия", self.start_new_game, primary=True)
        new_button.grid(row=0, column=3)

        holder = tk.Frame(parent, bg=BG)
        holder.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 10))
        self.game_holder = holder
        self.game_canvas = tk.Canvas(holder, highlightthickness=0, bd=0, bg=BG)
        self.game_canvas.bind("<Button-1>", self.on_game_click)
        holder.bind("<Configure>", self._on_game_holder_configure)
        self._update_game_buttons()

    def _on_game_holder_configure(self, event: tk.Event) -> None:
        if self.game_canvas is None or not self.game_canvas.winfo_exists():
            return
        side = max(160, min(event.width, event.height) - 4)
        if side == self.game_size:
            return
        self.game_size = side
        self.game_canvas.place(relx=0.5, rely=0.5, anchor="center", width=side, height=side)
        self.redraw_game()

    def _update_game_buttons(self) -> None:
        if self.undo_button is not None and self.undo_button.winfo_exists():
            state = "normal" if self.undo_stack else "disabled"
            self.undo_button.configure(state=state)

    def _after_game_change(self) -> None:
        self._update_game_buttons()
        self.redraw_game()

    def on_game_click(self, event: tk.Event) -> None:
        if self.current_screen != "game" or self.game_over or self.game_size <= 0:
            return
        cell = self.game_size / 8
        col = int(event.x / cell)
        row = int(event.y / cell)
        if not (0 <= row < 8 and 0 <= col < 8):
            return

        clicked = (row, col)
        if self.selected is not None and clicked in self.selected_moves:
            self._make_game_move(self.selected, clicked)
            return
        if self.selected == clicked:
            self.selected = None
            self.selected_moves = []
            self.message = ""
            self.redraw_game()
            return

        piece = self.board.get_piece(row, col)
        if not piece.is_empty and piece.color == self.board.current_color():
            self._select_piece(clicked)
        else:
            self.selected = None
            self.selected_moves = []
            self.message = ""
            self.redraw_game()

    def _select_piece(self, pos: tuple[int, int]) -> None:
        row, col = pos
        piece = self.board.get_piece(row, col)
        try:
            all_moves = self.board.legal_moves(self.board.current_color())
        except GameError as error:
            self.message = str(error)
            self.redraw_game()
            return
        self.selected = pos
        self.selected_moves = all_moves.get(piece, [])
        self.message = ""
        self.redraw_game()

    def _ask_promotion(self) -> str | None:
        choice: dict[str, str | None] = {"value": None}
        dialog = tk.Toplevel(self.root)
        dialog.title("Превращение пешки")
        dialog.configure(bg=BG)
        dialog.transient(self.root)
        dialog.resizable(False, False)

        card = tk.Frame(
            dialog, bg=PANEL, padx=22, pady=18,
            highlightthickness=1, highlightbackground=BORDER,
        )
        card.pack(padx=12, pady=12)
        tk.Label(
            card, text="Выберите фигуру для превращения",
            font=self.fonts["subtitle"], bg=PANEL, fg=TEXT,
        ).pack(pady=(0, 12))

        row = tk.Frame(card, bg=PANEL)
        row.pack()

        def choose(letter: str) -> None:
            choice["value"] = letter
            dialog.destroy()

        for letter, piece_class, name in _PROMOTION_OPTIONS:
            button = self._make_button(
                row, f"{_SYMBOLS[piece_class]} {name}",
                lambda value=letter: choose(value), primary=(letter == "q"),
            )
            button.pack(side="left", padx=4)

        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
        try:
            dialog.grab_set()
        except tk.TclError:
            pass
        self.root.wait_window(dialog)
        return choice["value"]

    def _make_game_move(self, start: tuple[int, int], end: tuple[int, int]) -> None:
        from_row, from_col = start
        to_row, to_col = end
        piece = self.board.get_piece(from_row, from_col)
        promotion_letter = None
        promotion_class = None
        if isinstance(piece, Pawn) and to_row == (0 if piece.color == "w" else 7):
            promotion_letter = self._ask_promotion()
            if promotion_letter is None:
                self.selected = None
                self.selected_moves = []
                self.redraw_game()
                return
            promotion_class = PROMOTION_PIECES[promotion_letter]

        highlight = (from_row, from_col, to_row, to_col)
        move = highlight + ((promotion_letter,) if promotion_letter is not None else ())
        self.undo_stack.append((copy.deepcopy(self.board), self.last_move))
        try:
            self.board.move(
                from_row, from_col, to_row, to_col, promotion=promotion_class
            )
        except GameEndError as error:
            self.move_history.append(move)
            self.last_move = highlight
            self.selected = None
            self.selected_moves = []
            self.game_over = True
            self.game_message = str(error)
            self._record_finished_game()
            self._after_game_change()
            return
        except GameError as error:
            self.undo_stack.pop()
            self.selected = None
            self.selected_moves = []
            self.message = str(error)
            self.redraw_game()
            return

        self.move_history.append(move)
        self.last_move = highlight
        self.selected = None
        self.selected_moves = []
        self.message = ""
        self._after_game_change()

    def _record_finished_game(self) -> None:
        try:
            self.store.add_game(self.move_history, self.game_message)
            self.saved_history = True
        except (HistoryError, OSError) as error:
            self.saved_history = False
            self.message = f"Не удалось сохранить игру: {error}"

    def undo_move(self) -> None:
        if self.current_screen != "game" or not self.undo_stack:
            return
        if self.game_over and self.saved_history:
            try:
                self.store.remove_last()
            except (HistoryError, OSError) as error:
                self.message = f"Не удалось обновить историю: {error}"
        self.board, self.last_move = self.undo_stack.pop()
        if self.move_history:
            self.move_history.pop()
        self.selected = None
        self.selected_moves = []
        self.game_over = False
        self.game_message = ""
        self.saved_history = False
        self._after_game_change()

    # ------------------------------------------------------------------ Отрисовка доски
    def _draw_board(
        self, canvas: tk.Canvas, board, size: int,
        selected: tuple[int, int] | None = None,
        selected_moves: list[tuple[int, int]] | None = None,
        last_move: tuple[int, int, int, int] | None = None,
        overlay: tuple[str, str] | None = None,
    ) -> None:
        cell = size / 8
        canvas.delete("all")

        for row in range(8):
            for col in range(8):
                x1, y1 = col * cell, row * cell
                x2, y2 = x1 + cell, y1 + cell
                fill = LIGHT_COLOR if (row + col) % 2 == 0 else DARK_COLOR
                if selected == (row, col):
                    fill = SELECT_COLOR
                canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline="", width=0)

        if last_move is not None:
            fr, fc, tr, tc = last_move
            inset = max(1, cell * 0.04)
            for r, c in ((fr, fc), (tr, tc)):
                canvas.create_rectangle(
                    c * cell + inset, r * cell + inset,
                    (c + 1) * cell - inset, (r + 1) * cell - inset,
                    outline=LAST_MOVE_COLOR, width=max(2, int(cell * 0.05)),
                )

        for row, col in selected_moves or []:
            cx, cy = col * cell + cell / 2, row * cell + cell / 2
            target = board.get_piece(row, col)
            if target.is_empty:
                radius = cell * 0.13
                canvas.create_oval(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    fill=HINT_COLOR, outline="",
                )
            else:
                radius = cell * 0.41
                canvas.create_oval(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    outline=HINT_COLOR, width=max(2, int(cell * 0.06)),
                )

        piece_font = ("DejaVu Sans", -max(12, int(cell * 0.64)))
        for row in range(8):
            for col in range(8):
                piece = board.get_piece(row, col)
                if piece.is_empty:
                    continue
                symbol = _SYMBOLS.get(type(piece))
                if symbol is None:
                    continue
                cx, cy = col * cell + cell / 2, row * cell + cell / 2
                if piece.color == "w":
                    canvas.create_text(
                        cx + 2, cy + 2, text=symbol, font=piece_font, fill="#2b2b2b"
                    )
                    canvas.create_text(cx, cy, text=symbol, font=piece_font, fill="#ffffff")
                else:
                    canvas.create_text(
                        cx + 1, cy + 1, text=symbol, font=piece_font, fill="#5c4033"
                    )
                    canvas.create_text(cx, cy, text=symbol, font=piece_font, fill="#1a1a1a")

        if overlay is not None:
            title, subtitle = overlay
            cx = cy = size / 2
            width = size * 0.84
            height = size * 0.28
            canvas.create_rectangle(
                cx - width / 2 + 4, cy - height / 2 + 5,
                cx + width / 2 + 4, cy + height / 2 + 5,
                fill="#c9bca8", outline="",
            )
            canvas.create_rectangle(
                cx - width / 2, cy - height / 2,
                cx + width / 2, cy + height / 2,
                fill=PANEL, outline=ACCENT, width=max(2, int(cell * 0.06)),
            )
            title_font = ("DejaVu Sans", -max(14, int(size * 0.075)), "bold")
            subtitle_font = ("DejaVu Sans", -max(10, int(size * 0.032)))
            title_color = ACCENT if title.startswith("ПОБЕДА") else "#3d5a40"
            if subtitle:
                canvas.create_text(
                    cx, cy - height * 0.15, text=title, font=title_font, fill=title_color
                )
                canvas.create_text(
                    cx, cy + height * 0.22, text=subtitle, font=subtitle_font, fill=TEXT
                )
            else:
                canvas.create_text(cx, cy, text=title, font=title_font, fill=title_color)

    def redraw_game(self) -> None:
        if self.game_canvas is None or not self.game_canvas.winfo_exists():
            return
        if self.game_size <= 0:
            return
        self._draw_board(
            self.game_canvas, self.board, self.game_size,
            selected=self.selected, selected_moves=self.selected_moves,
            last_move=self.last_move,
        )
        self._update_game_overlay()
        self._update_game_status()

    def _update_game_overlay(self) -> None:
        if not self.game_over:
            if self.game_overlay is not None and self.game_overlay.winfo_exists():
                self.game_overlay.destroy()
            self.game_overlay = None
            self.game_overlay_title = None
            self.game_overlay_subtitle = None
            return
        if self.game_holder is None or not self.game_holder.winfo_exists():
            return
        title, subtitle = _banner_for_result(self.game_message)
        if self.game_overlay is None or not self.game_overlay.winfo_exists():
            frame = tk.Frame(
                self.game_holder, bg=PANEL, padx=24, pady=18,
                highlightthickness=2, highlightbackground=ACCENT,
            )
            title_label = tk.Label(
                frame, font=self.fonts["title"], bg=PANEL, fg=ACCENT,
            )
            title_label.pack()
            subtitle_label = tk.Label(
                frame, font=self.fonts["subtitle"], bg=PANEL, fg=TEXT,
            )
            subtitle_label.pack(pady=(2, 14))
            buttons = tk.Frame(frame, bg=PANEL)
            buttons.pack()
            rematch = self._make_button(
                buttons, "Реванш", self.start_new_game, primary=True
            )
            rematch.pack(side="left", padx=(0, 8))
            menu = self._make_button(buttons, "Выход в меню", self.show_main_menu)
            menu.pack(side="left")
            self.game_overlay = frame
            self.game_overlay_title = title_label
            self.game_overlay_subtitle = subtitle_label
        if title.startswith("ПОБЕДА"):
            self.game_overlay_title.configure(fg=ACCENT)
        else:
            self.game_overlay_title.configure(fg="#3d5a40")
        self.game_overlay_title.configure(text=title)
        self.game_overlay_subtitle.configure(text=subtitle)
        self.game_overlay.place(relx=0.5, rely=0.5, anchor="center")
        self.game_overlay.lift()

    def _update_game_status(self) -> None:
        if self.game_status_var is None:
            return
        if self.game_over:
            text = self.game_message
            if self.message:
                text += f" | {self.message}"
            self.game_status_var.set(text)
            return
        try:
            color = self.board.current_color()
            text = f"Ход {'белых' if color == 'w' else 'чёрных'}"
            if self.board.is_in_check(color):
                text += " — шах!"
        except GameError as error:
            text = str(error)
        if self.message:
            text += f" | {self.message}"
        self.game_status_var.set(text)

    # ------------------------------------------------------------------ История
    def show_history(self) -> None:
        self._switch_screen("history", self._build_history_screen)

    def _build_history_screen(self, parent: tk.Frame) -> None:
        parent.grid_rowconfigure(1, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        top = tk.Frame(parent, bg=BG)
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        top.grid_columnconfigure(1, weight=1)
        back = self._make_button(top, "← В меню", self.show_main_menu)
        back.grid(row=0, column=0, sticky="w")
        tk.Label(
            top, text="История игр", font=self.fonts["heading"],
            bg=BG, fg=TEXT, anchor="w",
        ).grid(row=0, column=1, sticky="ew", padx=14)

        list_frame = tk.Frame(
            parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER
        )
        list_frame.grid(row=1, column=0, sticky="nsew", padx=18, pady=(4, 10))
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)

        self.history_games = list(reversed(self.store.games))
        if self.history_games:
            listbox = tk.Listbox(
                list_frame, font=self.fonts["normal"], bg=PANEL, fg=TEXT,
                selectbackground=ACCENT, selectforeground="#ffffff",
                activestyle="none", relief="flat", highlightthickness=0, bd=0,
            )
            scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=listbox.yview)
            listbox.configure(yscrollcommand=scrollbar.set)
            listbox.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
            scrollbar.grid(row=0, column=1, sticky="ns", pady=8)
            for game in self.history_games:
                moves_count = len(game.get("moves", []))
                line = (
                    f"{game.get('date', '')}   |   {game.get('result', '')}"
                    f"   |   ходов: {moves_count}"
                )
                listbox.insert("end", line)
            listbox.selection_set(0)
            listbox.bind("<Double-Button-1>", self._on_history_double_click)
            self.history_listbox = listbox
        else:
            tk.Label(
                list_frame,
                text="История игр пуста.\nЗавершите партию — она сохранится здесь.",
                font=self.fonts["normal"], bg=PANEL, fg=MUTED, justify="center",
            ).grid(row=0, column=0, sticky="nsew")

        bottom = tk.Frame(parent, bg=BG)
        bottom.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 12))
        bottom.grid_columnconfigure(0, weight=1)

        self.history_status_var = tk.StringVar(master=self.root, value="")
        self.history_status_var.set(
            f"Хранится игр: {len(self.store.games)} из {self.store.max_games}"
        )
        tk.Label(
            bottom, textvariable=self.history_status_var, font=self.fonts["small"],
            bg=BG, fg=MUTED, anchor="w",
        ).grid(row=0, column=0, sticky="ew")

        replay_button = self._make_button(
            bottom, "Воспроизвести", self._replay_selected_history, primary=True
        )
        if not self.history_games:
            replay_button.configure(state="disabled")
        replay_button.grid(row=0, column=1, padx=(10, 0))

        export_button = self._make_button(
            bottom, "Экспорт PGN", self._export_selected_history
        )
        if not self.history_games:
            export_button.configure(state="disabled")
        export_button.grid(row=0, column=2, padx=(8, 0))

    def _selected_history_game(self) -> dict | None:
        if not self.history_games or self.history_listbox is None:
            return None
        selection = self.history_listbox.curselection()
        if not selection:
            if self.history_status_var is not None:
                self.history_status_var.set("Выберите игру в списке")
            return None
        return self.history_games[selection[0]]

    def _on_history_double_click(self, event: tk.Event) -> None:
        self._replay_selected_history()

    def _replay_selected_history(self) -> None:
        game = self._selected_history_game()
        if game is not None:
            self.show_replay(game)

    def _export_selected_history(self) -> None:
        game = self._selected_history_game()
        if game is None:
            return
        stamp = (
            str(game.get("date", ""))
            .replace(".", "-").replace(":", "-").replace(" ", "_").strip("_")
        )
        initial_file = f"chess_{stamp}.pgn" if stamp else "chess_game.pgn"
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Экспорт партии в PGN",
            defaultextension=".pgn",
            filetypes=[("PGN — шахматная партия", "*.pgn"), ("Все файлы", "*.*")],
            initialfile=initial_file,
        )
        if not path:
            return
        try:
            export_pgn(game, path)
        except PgnError as error:
            messagebox.showerror("Ошибка экспорта", str(error), parent=self.root)
            return
        if self.history_status_var is not None:
            self.history_status_var.set(f"Партия экспортирована: {path}")

    # ------------------------------------------------------------------ Настройки
    def show_settings(self) -> None:
        self._switch_screen("settings", self._build_settings_screen)

    def _build_settings_screen(self, parent: tk.Frame) -> None:
        parent.grid_rowconfigure(1, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        top = tk.Frame(parent, bg=BG)
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        top.grid_columnconfigure(1, weight=1)
        back = self._make_button(top, "← В меню", self.show_main_menu)
        back.grid(row=0, column=0, sticky="w")
        tk.Label(
            top, text="Настройки", font=self.fonts["heading"],
            bg=BG, fg=TEXT, anchor="w",
        ).grid(row=0, column=1, sticky="ew", padx=14)

        panel = tk.Frame(
            parent, bg=PANEL, padx=30, pady=24,
            highlightthickness=1, highlightbackground=BORDER,
        )
        panel.grid(row=1, column=0)

        tk.Label(
            panel, text="Количество хранимых игр", font=self.fonts["subtitle"],
            bg=PANEL, fg=TEXT,
        ).pack(anchor="w")

        self.settings_var = tk.StringVar(master=self.root, value=str(self.store.max_games))
        entry = tk.Entry(
            panel, textvariable=self.settings_var, font=self.fonts["normal"],
            justify="center", width=8, relief="solid", bd=1,
        )
        entry.pack(pady=(10, 4))
        entry.bind("<Return>", lambda event: self.save_settings())

        tk.Label(
            panel,
            text=(
                f"От {HistoryStore.MIN_MAX_GAMES} до {HistoryStore.MAX_MAX_GAMES}. "
                "Старые игры сверх лимита удаляются."
            ),
            font=self.fonts["small"], bg=PANEL, fg=MUTED,
        ).pack(anchor="w")

        save_button = self._make_button(panel, "Сохранить", self.save_settings, primary=True)
        save_button.pack(fill="x", pady=(16, 8))

        self.settings_status_var = tk.StringVar(master=self.root, value="")
        self.settings_status_var.set(f"Сейчас хранится игр: {len(self.store.games)}")
        tk.Label(
            panel, textvariable=self.settings_status_var, font=self.fonts["small"],
            bg=PANEL, fg=MUTED,
        ).pack(anchor="w")

    def save_settings(self) -> None:
        if self.settings_var is None:
            return
        raw = self.settings_var.get().strip()
        try:
            value = int(raw)
        except ValueError:
            messagebox.showwarning("Настройки", "Введите целое число.", parent=self.root)
            return
        try:
            self.store.set_max_games(value)
        except ValueError as error:
            messagebox.showwarning("Настройки", str(error), parent=self.root)
            return
        except (HistoryError, OSError) as error:
            messagebox.showerror(
                "Ошибка", f"Не удалось сохранить настройки:\n{error}", parent=self.root
            )
            return
        self.settings_var.set(str(self.store.max_games))
        if self.settings_status_var is not None:
            self.settings_status_var.set(
                f"Сохранено. Хранится игр: {len(self.store.games)} из {self.store.max_games}"
            )

    # ------------------------------------------------------------------ Просмотр партии
    def show_replay(self, game: dict) -> None:
        self.replay_game = {
            "date": str(game.get("date", "")),
            "result": str(game.get("result", "")),
            "moves": [tuple(move) for move in game.get("moves", [])],
        }
        self.replay_moves = self.replay_game["moves"]
        self.replay_index = 0
        self.replay_board = ng_board(DEFAULT_LAYOUT)
        self.replay_error = ""
        self._switch_screen("replay", self._build_replay_screen)
        self._set_replay_index(0)

    def _build_replay_screen(self, parent: tk.Frame) -> None:
        parent.grid_rowconfigure(1, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        top = tk.Frame(parent, bg=BG)
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        top.grid_columnconfigure(1, weight=1)
        back = self._make_button(top, "← К истории", self.show_history)
        back.grid(row=0, column=0, sticky="w")
        tk.Label(
            top, text="Просмотр партии", font=self.fonts["heading"],
            bg=BG, fg=TEXT, anchor="w",
        ).grid(row=0, column=1, sticky="ew", padx=14)

        holder = tk.Frame(parent, bg=BG)
        holder.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 4))
        self.replay_holder = holder
        self.replay_canvas = tk.Canvas(holder, highlightthickness=0, bd=0, bg=BG)
        holder.bind("<Configure>", self._on_replay_holder_configure)

        controls = tk.Frame(parent, bg=BG)
        controls.grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 12))
        controls.grid_columnconfigure(0, weight=1)
        self.replay_status_var = tk.StringVar(master=self.root, value="")
        tk.Label(
            controls, textvariable=self.replay_status_var, font=self.fonts["normal"],
            bg=BG, fg=TEXT,
        ).grid(row=0, column=0, sticky="ew")

        button_bar = tk.Frame(controls, bg=BG)
        button_bar.grid(row=1, column=0, pady=(6, 0))

        def add_control(key: str, text: str, command, primary: bool = False) -> None:
            button = self._make_button(button_bar, text, command, primary)
            button.pack(side="left", padx=4)
            self.replay_buttons[key] = button

        add_control("first", "В начало", self._replay_first)
        add_control("back", "◀ Назад", self._replay_back)
        add_control("auto", "▶ Авто", self._toggle_replay_auto, primary=True)
        add_control("forward", "Вперёд ▶", self._replay_forward)
        add_control("last", "В конец", self._replay_last)
        self._update_replay_controls()

    def _on_replay_holder_configure(self, event: tk.Event) -> None:
        if self.replay_canvas is None or not self.replay_canvas.winfo_exists():
            return
        side = max(140, min(event.width, event.height) - 4)
        if side == self.replay_size:
            return
        self.replay_size = side
        self.replay_canvas.place(relx=0.5, rely=0.5, anchor="center", width=side, height=side)
        self._draw_replay()

    def _build_replay_board(self, index: int):
        board = ng_board(DEFAULT_LAYOUT)
        applied = 0
        error = ""
        for move in self.replay_moves[:index]:
            try:
                if len(move) not in (4, 5):
                    raise ValueError("Ход должен состоять из 4 или 5 элементов")
                if len(move) == 5:
                    promotion_class = PROMOTION_PIECES.get(str(move[4]).lower())
                    if promotion_class is None:
                        raise GameError(f"Неизвестная фигура для превращения: {move[4]}")
                    board.move(*move[:4], promotion=promotion_class)
                else:
                    board.move(*move)
            except GameEndError:
                pass
            except (GameError, TypeError, ValueError) as exc:
                error = f"Ошибка в истории ходов: {exc}"
                break
            applied += 1
        self.replay_error = error
        return board, applied

    def _set_replay_index(self, index: int) -> None:
        if self.current_screen != "replay" or self.replay_game is None:
            return
        index = max(0, min(index, len(self.replay_moves)))
        board, applied = self._build_replay_board(index)
        self.replay_board = board
        self.replay_index = applied
        if applied != index and not self.replay_error:
            self.replay_error = "Не удалось применить ход из истории"
        self._draw_replay()
        self._update_replay_status()
        self._update_replay_controls()

    def _draw_replay(self) -> None:
        if self.replay_canvas is None or self.replay_board is None or self.replay_size <= 0:
            return
        if not self.replay_canvas.winfo_exists():
            return
        last_move = (
            self.replay_moves[self.replay_index - 1][:4]
            if self.replay_index > 0 else None
        )
        self._draw_board(
            self.replay_canvas, self.replay_board, self.replay_size,
            last_move=last_move,
        )

    def _update_replay_status(self) -> None:
        if self.replay_status_var is None or self.replay_game is None:
            return
        text = f"Ход {self.replay_index} из {len(self.replay_moves)}"
        if self.replay_moves and self.replay_index == len(self.replay_moves):
            text += f" — {self.replay_game['result']}"
            if self.replay_game["date"]:
                text += f" ({self.replay_game['date']})"
        if self.replay_error:
            text += f" | {self.replay_error}"
        self.replay_status_var.set(text)

    def _update_replay_controls(self) -> None:
        total = len(self.replay_moves)
        at_start = self.replay_index <= 0
        at_end = self.replay_index >= total
        disabled = {
            "first": at_start, "back": at_start,
            "forward": at_end, "last": at_end,
            "auto": total == 0,
        }
        for key, is_disabled in disabled.items():
            button = self.replay_buttons.get(key)
            if button is not None and button.winfo_exists():
                button.configure(state="disabled" if is_disabled else "normal")
        auto_button = self.replay_buttons.get("auto")
        if auto_button is not None and auto_button.winfo_exists() and total > 0:
            auto_button.configure(text="Пауза" if self.replay_playing else "▶ Авто")

    def _cancel_replay_auto(self) -> None:
        self.replay_playing = False
        job = self.replay_auto_job
        self.replay_auto_job = None
        if job is not None:
            try:
                self.root.after_cancel(job)
            except tk.TclError:
                pass

    def _stop_replay_auto(self) -> None:
        self._cancel_replay_auto()
        self._update_replay_controls()

    def _replay_first(self) -> None:
        self._stop_replay_auto()
        self._set_replay_index(0)

    def _replay_back(self) -> None:
        self._stop_replay_auto()
        self._set_replay_index(self.replay_index - 1)

    def _replay_forward(self) -> None:
        self._stop_replay_auto()
        self._set_replay_index(self.replay_index + 1)

    def _replay_last(self) -> None:
        self._stop_replay_auto()
        self._set_replay_index(len(self.replay_moves))

    def _toggle_replay_auto(self) -> None:
        if self.replay_playing:
            self._stop_replay_auto()
            return
        if not self.replay_moves:
            return
        if self.replay_index >= len(self.replay_moves):
            self._set_replay_index(0)
        self.replay_playing = True
        self._update_replay_controls()
        self.replay_auto_job = self.root.after(700, self._replay_auto_tick)

    def _replay_auto_tick(self) -> None:
        self.replay_auto_job = None
        if not self.replay_playing or self.current_screen != "replay":
            return
        if self.replay_index >= len(self.replay_moves):
            self._stop_replay_auto()
            return
        old_index = self.replay_index
        self._set_replay_index(self.replay_index + 1)
        if self.replay_index >= len(self.replay_moves) or self.replay_index == old_index:
            self._stop_replay_auto()
            return
        if self.replay_playing:
            self.replay_auto_job = self.root.after(700, self._replay_auto_tick)


def run() -> None:
    root = tk.Tk()
    ChessApp(root)
    root.mainloop()
