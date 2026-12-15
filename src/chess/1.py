from __future__ import annotations
from abc import ABC, abstractmethod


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
class PosError(GameError):
    pass
class PosTypeError(PosError):
    pass
class OutOfBoardError(PosError):
    pass
class IllegalMoveError(PosError):
    pass


def _verify_pos(row:int, col:int) -> bool:
    if not isinstance(row, int) or not isinstance(col, int):
        raise PosTypeError(f"Значения позиции должны быть int, получено: "
                           f"row - {type(row).__name__}, col - {type(col).__name__}")
    return 0 <= row < 8 and 0 <= col < 8

def _char_to_piece(char:str) -> Piece|EmptySpace:
    key = char.lower()
    if key not in _pieces:
        raise UnknownPieceError(f"Неизвестная фигура в Layout: {char}")
    piece = _pieces[key]
    return piece() if piece is EmptySpace else piece('w' if char.isupper() else 'b')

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
    _board:list[list[Piece|EmptySpace]]

    def __init__(self):
        self._board = [[EmptySpace() for _ in range(8)] for _ in range(8)]

    def _set_piece(self, piece:Piece|EmptySpace, row:int, col:int):
        if not _verify_pos(row, col):
            raise OutOfBoardError(f"Позиция ({row},{col}) находится за пределами игровой доски")
        self._board[row][col] = piece

    def get_piece(self, row, col) -> Piece|EmptySpace:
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

class EmptySpace:
    _OPPONENT = {'w':'b', 'b':'w'}
    is_attacked: dict[str, bool]

    @property
    def is_empty(self) -> bool:
        return True

    def __init__(self):
        self.is_attacked = {'w': False, 'b': False}

    def attack(self, color):
        if color not in self.is_attacked:
            raise GameError(f"Неизвестный цвет: {color}")
        self.is_attacked[color] = True

    def remove_attack(self, color):
        if color not in self.is_attacked:
            raise GameError(f"Неизвестный цвет: {color}")
        self.is_attacked[color] = False



class Piece(ABC, EmptySpace):
    color: str

    @property
    def is_empty(self) -> bool:
        return False

    _STRAIGHTS = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    _DIAGONALS = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    _BOTH = _STRAIGHTS + _DIAGONALS

    def __init__(self, color):
        super().__init__()
        self.color = color

    def _trace(self, board:Board, row:int, col:int, vectors:list[tuple[int,int]], trace_range:int = 8)\
                                                                                -> list[tuple[int,int]]:
        if not _verify_pos(row, col):
            raise OutOfBoardError(f"Позиция ({row},{col}) находится за пределами игровой доски")
        valid_moves = []
        for v in vectors:
            for pos in range(1,trace_range):
                if not _verify_pos(row+pos*v[0], col+pos*v[1]):
                    break
                piece = board.get_piece(row + pos * v[0], col + pos * v[1])
                if piece.is_empty:
                    valid_moves.append((row+pos*v[0],col+pos*v[1]))
                    continue
                if piece.color != self.color:
                    valid_moves.append((row + pos * v[0],col + pos * v[1]))
                break
        return valid_moves

    @abstractmethod
    def possible_moves(self, row:int, col:int, board:Board)->list[tuple[int,int]]:
        return []
        #Составление списка легальных ходов(позиций) для фигуры.



class Pawn(Piece):
    can_be_taken_en_passant:bool
    has_moved:bool
    can_transform:bool

    def __init__(self, color:str):
        super().__init__(color)
        self.can_be_taken_en_passant = False
        self.has_moved = False
        self.can_transform = False

    def check_en_passant(self, row:int, col:int, board:Board)->list[tuple[int,int]]:
        direction = -1 if self.color == 'w' else 1
        if not _verify_pos(row, col):
            raise OutOfBoardError(f"Позиция ({row},{col}) находится за пределами игровой доски")
        moves = []
        row_after = row + direction
        if _verify_pos(row, col+1):
            right = board.get_piece(row, col+1)
            if isinstance(right, Pawn):
                if (right.can_be_taken_en_passant and right.color != self.color and _verify_pos(row_after, col+1)
                                                              and board.get_piece(row_after, col+1).is_empty):
                    moves.append((row_after, col+1))
        if _verify_pos(row, col-1):
            left = board.get_piece(row, col - 1)
            if isinstance(left, Pawn):
                if (left.can_be_taken_en_passant and left.color != self.color and _verify_pos(row_after, col-1)
                                                            and board.get_piece(row_after, col-1).is_empty):
                    moves.append((row_after, col - 1))
        return moves

    def check_capture(self, row:int, col:int, board:Board)->list[tuple[int,int]]:
        direction = -1 if self.color == 'w' else 1
        moves = []
        for v in [(direction,1), (direction,-1)]:
            if not _verify_pos(row+v[0], col+v[1]):
                continue
            piece = board.get_piece(row+v[0], col+v[1])
            if not piece.is_empty:
                continue
            if piece.color == self.color:
                continue
            moves.append((row+v[0], col+v[1]))
        return moves

    def possible_moves(self, row: int, col: int, board: Board) -> list[tuple[int, int]]:
        direction = -1 if self.color == "w" else 1
        start_row = 6 if self.color == "w" else 1
        moves = []
        dmove = row + direction
        if _verify_pos(dmove, col) and board.get_piece(dmove, col).is_empty:
            moves.append((dmove, col))
            if not self.has_moved and row == start_row:
                smove = row + 2 * direction
                if not board.get_piece(smove, col).is_empty:
                    moves.append((smove, col))

        moves += self.check_capture(row, col, board)
        moves += self.check_en_passant(row, col, board)
        return moves


class King(Piece):
    has_moved:bool

    def __init__(self, color:str):
        super().__init__(color)
        self.has_moved = False

    def possible_moves(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        moves = self._trace(board, row, col, self._BOTH, 2)
        return [move for move in moves if not board.get_piece(move[0], move[1]).is_attacked[self._OPPONENT[self.color]]]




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
          '*':EmptySpace}





