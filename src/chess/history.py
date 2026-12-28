from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path


class HistoryError(Exception):
    pass


class HistoryStore:
    DEFAULT_MAX_GAMES = 10
    MIN_MAX_GAMES = 1
    MAX_MAX_GAMES = 1000

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path is not None else Path(__file__).with_name("history.json")
        self.max_games = self.DEFAULT_MAX_GAMES
        self.games: list[dict] = []
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return

        max_games = data.get("max_games", self.DEFAULT_MAX_GAMES)
        if (isinstance(max_games, int) and not isinstance(max_games, bool)
                and self.MIN_MAX_GAMES <= max_games <= self.MAX_MAX_GAMES):
            self.max_games = max_games

        games = data.get("games", [])
        if not isinstance(games, list):
            return
        valid_games: list[dict] = []
        for game in games:
            if not isinstance(game, dict):
                continue
            moves = game.get("moves")
            result = game.get("result")
            if not isinstance(result, str) or not isinstance(moves, list):
                continue
            if not all(self._valid_move(move) for move in moves):
                continue
            valid_games.append({
                "date": str(game.get("date", "")),
                "result": result,
                "moves": [tuple(move) for move in moves],
            })
        self.games = valid_games[-self.max_games:]

    @staticmethod
    def _valid_move(move) -> bool:
        if not isinstance(move, (list, tuple)) or len(move) not in (4, 5):
            return False
        if not all(isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 8
                   for value in move[:4]):
            return False
        return len(move) == 4 or move[4] in ('q', 'r', 'b', 'n')

    def save(self) -> None:
        data = {
            "max_games": self.max_games,
            "games": [
                {"date": game["date"], "result": game["result"],
                 "moves": [list(move) for move in game["moves"]]}
                for game in self.games
            ],
        }
        try:
            with open(self.path, "w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
        except OSError as error:
            raise HistoryError(f"Не удалось сохранить историю: {error}") from error

    def add_game(self, moves: list[tuple[int, int, int, int]], result: str) -> None:
        self.games.append({
            "date": datetime.now().strftime("%d.%m.%Y %H:%M"),
            "result": result,
            "moves": [tuple(move) for move in moves],
        })
        self._trim()
        self.save()

    def remove_last(self) -> None:
        if not self.games:
            return
        self.games.pop()
        self.save()

    def set_max_games(self, value: int) -> None:
        if not isinstance(value, int) or not self.MIN_MAX_GAMES <= value <= self.MAX_MAX_GAMES:
            raise ValueError(
                f"Количество хранимых игр должно быть от {self.MIN_MAX_GAMES} до {self.MAX_MAX_GAMES}"
            )
        self.max_games = value
        self._trim()
        self.save()

    def _trim(self) -> None:
        if len(self.games) > self.max_games:
            self.games = self.games[-self.max_games:]
