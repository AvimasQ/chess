from __future__ import annotations

import textwrap
from datetime import datetime
from pathlib import Path

from .logic import (
    DEFAULT_LAYOUT,
    PROMOTION_PIECES,
    Bishop,
    CheckmateError,
    GameEndError,
    GameError,
    King,
    Knight,
    Pawn,
    Queen,
    Rook,
    ng_board,
)


class PgnError(Exception):
    pass


_FILES = "abcdefgh"
_PIECE_LETTERS = {
    Knight: "N",
    Bishop: "B",
    Rook: "R",
    Queen: "Q",
    King: "K",
}


def result_code(result: str) -> str:
    if "Победа белых" in result:
        return "1-0"
    if "Победа чёрных" in result:
        return "0-1"
    lower = result.lower()
    if "ничья" in lower or "пат" in lower:
        return "1/2-1/2"
    return "*"


def _pgn_date(date_text: str) -> str:
    try:
        moment = datetime.strptime(str(date_text), "%d.%m.%Y %H:%M")
        return moment.strftime("%Y.%m.%d")
    except (TypeError, ValueError):
        return "????.??.??"


def _disambiguation(board, piece, from_row: int, from_col: int,
                    to_row: int, to_col: int, all_moves) -> str:
    candidates: list[tuple[int, int]] = []
    for row in range(8):
        for col in range(8):
            other = board.get_piece(row, col)
            if other is piece or other.is_empty:
                continue
            if type(other) is not type(piece) or other.color != piece.color:
                continue
            if (to_row, to_col) in all_moves.get(other, []):
                candidates.append((row, col))
    if not candidates:
        return ""
    if all(col != from_col for _, col in candidates):
        return _FILES[from_col]
    if all(row != from_row for row, _ in candidates):
        return str(8 - from_row)
    return _FILES[from_col] + str(8 - from_row)


def _move_san(board, move: tuple) -> str:
    if len(move) not in (4, 5):
        raise GameError("Ход должен состоять из 4 или 5 элементов")
    from_row, from_col, to_row, to_col = move[:4]
    promotion_letter = str(move[4]).lower() if len(move) == 5 else "q"
    if len(move) == 5 and promotion_letter not in PROMOTION_PIECES:
        raise GameError(f"Неизвестная фигура для превращения: {move[4]}")

    piece = board.get_piece(from_row, from_col)
    if piece.is_empty:
        raise GameError(f"На клетке ({from_row},{from_col}) нет фигуры")
    all_moves = board.legal_moves(piece.color)
    if (to_row, to_col) not in all_moves.get(piece, []):
        raise GameError(
            f"Недопустимый ход из ({from_row},{from_col}) в ({to_row},{to_col})"
        )

    capture = not board.get_piece(to_row, to_col).is_empty
    if isinstance(piece, Pawn):
        to_square = _FILES[to_col] + str(8 - to_row)
        if from_col != to_col:
            notation = _FILES[from_col] + "x" + to_square
        else:
            notation = to_square
        if to_row in (0, 7):
            notation += "=" + promotion_letter.upper()
    elif isinstance(piece, King) and abs(to_col - from_col) == 2:
        notation = "O-O" if to_col > from_col else "O-O-O"
    else:
        letter = _PIECE_LETTERS.get(type(piece))
        if letter is None:
            raise GameError(f"Неизвестная фигура: {type(piece).__name__}")
        disambiguation = _disambiguation(
            board, piece, from_row, from_col, to_row, to_col, all_moves
        )
        notation = (
            letter + disambiguation + ("x" if capture else "")
            + _FILES[to_col] + str(8 - to_row)
        )

    try:
        board.move(
            from_row, from_col, to_row, to_col,
            promotion=PROMOTION_PIECES[promotion_letter],
        )
    except CheckmateError:
        notation += "#"
    except GameEndError:
        pass
    else:
        try:
            if board.is_in_check(board.current_color()):
                notation += "+"
        except GameError:
            pass
    return notation


def to_pgn(game: dict) -> str:
    moves = game.get("moves")
    if not isinstance(moves, list):
        raise PgnError("В записи партии отсутствует список ходов")

    result = str(game.get("result", ""))
    code = result_code(result)
    board = ng_board(DEFAULT_LAYOUT)
    san_moves: list[str] = []
    for index, raw_move in enumerate(moves):
        if not isinstance(raw_move, (list, tuple)) or len(raw_move) not in (4, 5):
            raise PgnError(f"Некорректный ход №{index + 1}")
        try:
            san_moves.append(_move_san(board, tuple(raw_move)))
        except (GameError, TypeError, ValueError) as error:
            raise PgnError(f"Ошибка в ходе №{index + 1}: {error}") from error

    tokens: list[str] = []
    for index, notation in enumerate(san_moves):
        if index % 2 == 0:
            tokens.append(f"{index // 2 + 1}.")
        tokens.append(notation)
    tokens.append(code)

    movetext = " ".join(tokens)
    lines = textwrap.wrap(
        movetext, width=79, break_long_words=False, break_on_hyphens=False
    ) or [code]

    headers = [
        '[Event "Chess"]',
        '[Site "Local"]',
        f'[Date "{_pgn_date(game.get("date", ""))}"]',
        '[Round "-"]',
        '[White "White"]',
        '[Black "Black"]',
        f'[Result "{code}"]',
    ]
    return "\n".join(headers) + "\n\n" + "\n".join(lines) + "\n"


def export_pgn(game: dict, path: str | Path) -> Path:
    text = to_pgn(game)
    target = Path(path)
    try:
        with open(target, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
    except OSError as error:
        raise PgnError(f"Не удалось записать файл: {error}") from error
    return target
