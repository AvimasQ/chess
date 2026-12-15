from __future__ import annotations


class AppError(Exception):
    pass
class GameError(AppError):
    pass
class LayoutError(GameError):
    pass
class LayoutTypeError(LayoutError):
    pass
class LayoutSizeError(LayoutError):
    pass
class UnknownPieceError(LayoutError):
    pass
class MoveError(GameError):
    pass
class OutOfBoardError(MoveError):
    pass
class IllegalMoveError(MoveError):
    pass


def _verify_pos(row:int, col:int) -> bool:
    return 0 <= row < 8 and 0 <= col < 8

def _char_to_piece(char:str) -> Piece|None:
    key = char.lower()
    if key not in _pieces:
        raise UnknownPieceError(f"Неизвестная фигура в Layout: {char}")
    piece = _pieces[key]
    return None if not piece else piece('w' if char.isupper() else 'b')

def _verify_layout(layout:list[list[str]]) -> None:
    if not isinstance(layout, list):
        raise LayoutTypeError("Layout должен быть list[list[str]]")
    if not all(isinstance(row, list) for row in layout):
        raise LayoutTypeError("Layout должен быть list[list[str]]")
    if len(layout) != 8 or any(len(row) != 8 for row in layout):
        raise LayoutSizeError("Layout должен быть строго 8х8 клеток")
    if not all(all(isinstance(col, str) for col in row) for row in layout):
        raise LayoutTypeError("Layout должен быть list[list[str]]")




class Board:
    _board:list[list[Piece|None]]

    def __init__(self):
        self._board = [[None for _ in range(8)] for _ in range(8)]

    def _set_piece(self, piece:Piece|None, row:int, col:int):
        if not _verify_pos(row, col):
            raise OutOfBoardError(f"Позиция ({row},{col}) находится за пределами игровой доски")
        self._board[row][col] = piece

    def _get_piece(self, row, col) -> Piece|None:
        if not _verify_pos(row, col):
            raise OutOfBoardError(f"Позиция ({row},{col}) находится за пределами игровой доски")
        return self._board[row][col]


def ng_board(layout:list[list[str]]) -> Board:
    _verify_layout(layout)
    board = Board()
    for row in range(8):
        for col in range(8):
            name = layout[row][col]
            piece = _char_to_piece(name)
            board._set_piece(piece, row, col)
    return board



class Piece:
    color:str

    def __init__(self, color):
        self.color = color


    def _trace_straight(self, dst_row:int, dst_col:int) -> list[list[int]]:
        pass

    def _trace_diagonal(self, row:int, col:int):
        pass


class Pawn(Piece):
    can_en_passant:bool

    def __init__(self, color:str):
        super().__init__(color)
        self.can_en_passant = False

    def possible_moves(self, row:int, col:int):
        pass


class King(Piece):
    has_moved:bool

    def __init__(self, color:str):
        super().__init__(color)
        self.has_moved = False

    def possible_moves(self, row:int, col:int):
        pass


class Queen(Piece):
    def __init__(self, color:str):
        super().__init__(color)

    def possible_moves(self, row:int, col:int):
        pass


class Bishop(Piece):
    def __init__(self, color:str):
        super().__init__(color)

    def possible_moves(self, row:int, col:int):
        pass


class Rook(Piece):
    has_moved:bool

    def __init__(self, color:str):
        super().__init__(color)
        self.has_moved = False

    def possible_moves(self, row:int, col:int):
        pass


class Knight(Piece):

    def __init__(self, color:str):
        super().__init__(color)

    def possible_moves(self, row:int, col:int):
        pass


DEFAULT_LAYOUT = [['r','n','b','q','k','b','n','r'],
                   ['p','p','p','p','p','p','p','p'],
                   ['*','*','*','*','*','*','*','*'],
                   ['*','*','*','*','*','*','*','*'],
                   ['*','*','*','*','*','*','*','*'],
                   ['*','*','*','*','*','*','*','*'],
                   ['P','P','P','P','P','P','P','P'],
                   ['R','N','B','Q','K','B','N','R']]

_pieces = {'p':Pawn,
          'b':Bishop,
          'n':Knight,
          'q':Queen,
          'r':Rook,
          'k':King,
          '*':None}





