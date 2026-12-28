from __future__ import annotations
from abc import ABC, abstractmethod
import copy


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
class MoveError(PosError):
    pass
class PosTypeError(PosError):
    pass
class OutOfBoardError(PosError):
    pass
class IllegalMoveError(MoveError):
    pass
class GameEndError(GameError):
    pass
class CheckmateError(GameEndError):
    pass
class StalemateError(GameEndError):
    pass
class InsufficientMaterialError(GameEndError):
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
    last_move_color:str|None

    def __init__(self):
        self._board = [[EmptySpace() for _ in range(8)] for _ in range(8)]
        self.last_move_color = None

    def _set_piece(self, piece:Piece|EmptySpace, row:int, col:int):
        if not _verify_pos(row, col):
            raise OutOfBoardError(f"Позиция ({row},{col}) находится за пределами игровой доски")
        self._board[row][col] = piece

    def get_piece(self, row, col) -> Piece|EmptySpace:
        if not _verify_pos(row, col):
            raise OutOfBoardError(f"Позиция ({row},{col}) находится за пределами игровой доски")
        return self._board[row][col]

    def current_color(self) -> str:
        if self.last_move_color is None:
            return 'w'
        if self.last_move_color not in ('w', 'b'):
            raise GameError(f"Неизвестный цвет последнего хода: {self.last_move_color}")
        return EmptySpace._OPPONENT[self.last_move_color]

    def capture(self, row:int, col:int) -> Piece:
        if not _verify_pos(row, col):
            raise OutOfBoardError(f"Позиция ({row},{col}) находится за пределами игровой доски")
        piece = self._board[row][col]
        if piece.is_empty:
            raise MoveError(f"На клетке ({row},{col}) нет фигуры для взятия")
        self._board[row][col] = EmptySpace()
        return piece

    def handle_castling(self, from_row:int, from_col:int, to_col:int) -> None:
        if abs(to_col - from_col) != 2:
            return
        step = 1 if to_col > from_col else -1
        rook_col = 7 if step == 1 else 0
        rook = self._board[from_row][rook_col]
        self._board[from_row][from_col + step] = rook
        self._board[from_row][rook_col] = EmptySpace()
        if isinstance(rook, Rook):
            rook.has_moved = True

    def calculate_attacks(self) -> None:
        for row in range(8):
            for col in range(8):
                cell = self._board[row][col]
                cell.is_attacked['w'] = False
                cell.is_attacked['b'] = False
        for row in range(8):
            for col in range(8):
                piece = self._board[row][col]
                if piece.is_empty:
                    continue
                for r, c in piece.attacks(row, col, self):
                    self._board[r][c].is_attacked[piece.color] = True

    def _find_king(self, color:str) -> tuple[int, int] | None:
        for row in range(8):
            for col in range(8):
                piece = self._board[row][col]
                if isinstance(piece, King) and piece.color == color:
                    return row, col
        return None

    def verify_board(self) -> None:
        if self.last_move_color is not None and self.last_move_color not in ('w', 'b'):
            raise GameError(f"Неизвестный цвет последнего хода: {self.last_move_color}")
        self.calculate_attacks()
        if self.last_move_color is None:
            return
        pos = self._find_king(self.last_move_color)
        if pos is None:
            raise IllegalMoveError(f"На доске нет короля цвета {self.last_move_color}")
        row, col = pos
        opponent = EmptySpace._OPPONENT[self.last_move_color]
        if self._board[row][col].is_attacked[opponent]:
            raise IllegalMoveError(f"Король цвета {self.last_move_color} находится под шахом после своего хода")

    def is_in_check(self, color:str) -> bool:
        if color not in ('w', 'b'):
            raise GameError(f"Неизвестный цвет: {color}")
        self.calculate_attacks()
        pos = self._find_king(color)
        if pos is None:
            raise IllegalMoveError(f"На доске нет короля цвета {color}")
        row, col = pos
        opponent = EmptySpace._OPPONENT[color]
        return self._board[row][col].is_attacked[opponent]

    def is_insufficient_material(self) -> bool:
        minors: list[tuple[str, int | None]] = []
        for row in range(8):
            for col in range(8):
                piece = self._board[row][col]
                if piece.is_empty or isinstance(piece, King):
                    continue
                if isinstance(piece, (Pawn, Rook, Queen)):
                    return False
                if isinstance(piece, Bishop):
                    minors.append(('b', (row + col) % 2))
                elif isinstance(piece, Knight):
                    minors.append(('n', None))
                else:
                    return False
        if len(minors) <= 1:
            return True
        return (all(kind == 'b' for kind, _ in minors) and
                len({square_color for _, square_color in minors}) == 1)

    def check_game_end(self) -> None:
        if self.last_move_color is None:
            return
        if self.last_move_color not in ('w', 'b'):
            raise GameError(f"Неизвестный цвет последнего хода: {self.last_move_color}")
        next_color = EmptySpace._OPPONENT[self.last_move_color]
        if not any(self.legal_moves(next_color).values()):
            if self.is_in_check(next_color):
                winner = 'белых' if self.last_move_color == 'w' else 'чёрных'
                raise CheckmateError(f"Мат! Победа {winner}")
            raise StalemateError("Пат — ничья")
        if self.is_insufficient_material():
            raise InsufficientMaterialError("Ничья по недостатку материала")

    def legal_moves(self, color:str) -> dict[Piece, list[tuple[int, int]]]:
        if color not in ('w', 'b'):
            raise GameError(f"Неизвестный цвет: {color}")
        self.calculate_attacks()
        result: dict[Piece, list[tuple[int, int]]] = {}
        for row in range(8):
            for col in range(8):
                piece = self._board[row][col]
                if piece.is_empty or piece.color != color:
                    continue
                legal: list[tuple[int, int]] = []
                for to_row, to_col in piece.possible_moves(row, col, self):
                    test_board = copy.deepcopy(self)
                    test_board.last_move_color = 'b' if color == 'w' else 'w'
                    try:
                        test_board.move(row, col, to_row, to_col, _check_end=False)
                    except IllegalMoveError:
                        continue
                    legal.append((to_row, to_col))
                result[piece] = legal
        return result

    def move(self, from_row:int, from_col:int, to_row:int, to_col:int,
             promotion:type[Piece]|None = None, _check_end:bool = True) -> None:
        if not _verify_pos(from_row, from_col):
            raise OutOfBoardError(f"Позиция ({from_row},{from_col}) находится за пределами игровой доски")
        if not _verify_pos(to_row, to_col):
            raise OutOfBoardError(f"Позиция ({to_row},{to_col}) находится за пределами игровой доски")
        piece = self._board[from_row][from_col]
        if piece.is_empty:
            raise MoveError(f"На клетке ({from_row},{from_col}) нет фигуры")
        if self.last_move_color not in (None, 'w', 'b'):
            raise GameError(f"Неизвестный цвет последнего хода: {self.last_move_color}")
        turn_color = 'w' if self.last_move_color is None else EmptySpace._OPPONENT[self.last_move_color]
        if piece.color != turn_color:
            raise IllegalMoveError(f"Сейчас ход цвета {turn_color}, а выбрана фигура цвета {piece.color}")
        self.calculate_attacks()
        if (to_row, to_col) not in piece.possible_moves(from_row, from_col, self):
            raise IllegalMoveError(f"Фигура {type(piece).__name__} не может ходить из ({from_row},{from_col}) в ({to_row},{to_col})")

        backup = copy.deepcopy(self._board)
        old_last = self.last_move_color
        try:
            for row in range(8):
                for col in range(8):
                    cell = self._board[row][col]
                    if isinstance(cell, Pawn):
                        cell.can_be_taken_en_passant = False

            if isinstance(piece, King) and abs(to_col - from_col) == 2:
                self.handle_castling(from_row, from_col, to_col)

            if isinstance(piece, Pawn):
                if from_col != to_col and self._board[to_row][to_col].is_empty:
                    self.capture(from_row, to_col)
                if abs(to_row - from_row) == 2:
                    piece.can_be_taken_en_passant = True

            if not self._board[to_row][to_col].is_empty:
                self.capture(to_row, to_col)
            self._board[to_row][to_col] = piece
            self._board[from_row][from_col] = EmptySpace()
            if isinstance(piece, Pawn) and to_row == (0 if piece.color == 'w' else 7):
                piece.can_transform = True
                piece = piece.transform(Queen if promotion is None else promotion)
                self._board[to_row][to_col] = piece
            if hasattr(piece, 'has_moved'):
                piece.has_moved = True

            self.last_move_color = piece.color
            self.verify_board()
        except Exception:
            self._board = backup
            self.last_move_color = old_last
            raise
        if _check_end:
            self.check_game_end()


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

    def _trace(self, board:Board, row:int, col:int, vectors:list[tuple[int,int]], trace_range:int = 8,
               include_own:bool = False) -> list[tuple[int,int]]:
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
                if piece.color != self.color or include_own:
                    valid_moves.append((row + pos * v[0],col + pos * v[1]))
                break
        return valid_moves

    @abstractmethod
    def possible_moves(self, row:int, col:int, board:Board)->list[tuple[int,int]]:
        return []
        #Составление списка легальных ходов(позиций) для фигуры.

    @abstractmethod
    def attacks(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        return []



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

    def transform(self, piece_class:type[Piece]) -> Piece:
        if not isinstance(piece_class, type) or not issubclass(piece_class, Piece):
            raise GameError(f"Преобразовать пешку можно только в фигуру, получено: {piece_class}")
        if issubclass(piece_class, (Pawn, King)):
            raise GameError(f"Пешку нельзя превратить в {piece_class.__name__}")
        return piece_class(self.color)

    def attacks(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        direction = -1 if self.color == 'w' else 1
        return [(row + direction, col + dc) for dc in (1, -1)
                if _verify_pos(row + direction, col + dc)]

    def check_capture(self, row:int, col:int, board:Board)->list[tuple[int,int]]:
        direction = -1 if self.color == 'w' else 1
        moves = []
        for v in [(direction,1), (direction,-1)]:
            if not _verify_pos(row+v[0], col+v[1]):
                continue
            piece = board.get_piece(row+v[0], col+v[1])
            if piece.is_empty or piece.color != self._OPPONENT[self.color]:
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
                if board.get_piece(smove, col).is_empty:
                    moves.append((smove, col))

        moves += self.check_capture(row, col, board)
        moves += self.check_en_passant(row, col, board)
        return moves


class King(Piece):
    has_moved:bool

    def __init__(self, color:str):
        super().__init__(color)
        self.has_moved = False

    def attacks(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        return self._trace(board, row, col, self._BOTH, 2, include_own=True)

    def check_castling(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        if self.has_moved or col != 4:
            return []
        opponent = self._OPPONENT[self.color]
        moves = []
        for rook_col, move_col in ((0, col - 2), (7, col + 2)):
            rook = board.get_piece(row, rook_col)
            if not isinstance(rook, Rook) or rook.color != self.color or rook.has_moved:
                continue
            step = 1 if rook_col > col else -1
            between = range(col + step, rook_col, step)
            if not all(board.get_piece(row, c).is_empty for c in between):
                continue
            path = (col, col + step, col + 2 * step)
            if not all(_verify_pos(row, c) for c in path):
                continue
            if all(not board.get_piece(row, c).is_attacked[opponent] for c in path):
                moves.append((row, move_col))
        return moves

    def possible_moves(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        moves = self._trace(board, row, col, self._BOTH, 2)
        moves = [move for move in moves if not board.get_piece(move[0], move[1]).is_attacked[self._OPPONENT[self.color]]]
        moves += self.check_castling(row, col, board)
        return moves




class Queen(Piece):
    def __init__(self, color:str):
        super().__init__(color)

    def possible_moves(self, row:int, col:int, board:Board) -> list[tuple[int,int]]:
        return self._trace(board, row, col, self._BOTH)

    def attacks(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        return self._trace(board, row, col, self._BOTH, include_own=True)


class Bishop(Piece):
    def __init__(self, color:str):
        super().__init__(color)

    def possible_moves(self, row:int, col:int, board:Board) -> list[tuple[int,int]]:
        return self._trace(board, row, col, self._DIAGONALS)

    def attacks(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        return self._trace(board, row, col, self._DIAGONALS, include_own=True)


class Rook(Piece):
    has_moved:bool

    def __init__(self, color:str):
        super().__init__(color)
        self.has_moved = False

    def possible_moves(self, row:int, col:int, board:Board) -> list[tuple[int,int]]:
        return self._trace(board, row, col, self._STRAIGHTS)

    def attacks(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        return self._trace(board, row, col, self._STRAIGHTS, include_own=True)


class Knight(Piece):
    _VECTORS = [(2, 1), (2, -1), (-2, 1), (-2, -1),
                (1, 2), (1, -2), (-1, 2), (-1, -2)]

    def __init__(self, color:str):
        super().__init__(color)

    def possible_moves(self, row:int, col:int, board:Board) -> list[tuple[int,int]]:
        moves = []
        for v in self._VECTORS:
            r, c = row + v[0], col + v[1]
            if not _verify_pos(r, c):
                continue
            piece = board.get_piece(r, c)
            if piece.is_empty or piece.color == self._OPPONENT[self.color]:
                moves.append((r, c))
        return moves

    def attacks(self, row:int, col:int, board:Board) -> list[tuple[int, int]]:
        return [(row + v[0], col + v[1]) for v in self._VECTORS
                if _verify_pos(row + v[0], col + v[1])]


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

PROMOTION_PIECES = {'q':Queen, 'r':Rook, 'b':Bishop, 'n':Knight}





