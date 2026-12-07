"""Uma instância SWI-Prolog independente por sala (estado dinâmico isolado)."""
from __future__ import annotations
import itertools
import subprocess
import time
from pathlib import Path
import requests


class PrologRoomPool:
    def __init__(self, prolog_dir: Path, first_port: int = 8101):
        self.prolog_dir = Path(prolog_dir)
        self._ports = itertools.count(first_port)
        self._ports_by_room: dict[str, int] = {}
        self._processes: dict[str, subprocess.Popen] = {}
        self._sessions: dict[str, requests.Session] = {}

    def _session(self, room_id: str) -> requests.Session:
        return self._sessions.setdefault(room_id.upper(), requests.Session())

    def _url(self, room_id: str) -> str:
        return f"http://127.0.0.1:{self._ports_by_room[room_id.upper()]}"

    def ping(self, room_id: str) -> bool:
        try:
            return self._session(room_id).get(self._url(room_id) + "/api/health", timeout=.4).status_code == 200
        except (requests.RequestException, KeyError):
            return False

    def start_room(self, room_id: str) -> int:
        room_id = room_id.upper()
        if room_id in self._processes and self.ping(room_id):
            return self._ports_by_room[room_id]
        port = next(self._ports)
        script = (self.prolog_dir / "servidor_prolog.pl").as_posix()
        goal = f"consult('{script}'), iniciar_servidor_prolog({port}), thread_get_message(_)"
        process = subprocess.Popen(
            ["swipl", "-q", "-g", goal], cwd=self.prolog_dir,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self._ports_by_room[room_id] = port
        self._processes[room_id] = process
        self._sessions[room_id] = requests.Session()
        for _ in range(40):
            if self.ping(room_id):
                return port
            if process.poll() is not None:
                raise RuntimeError("A instância SWI-Prolog encerrou durante a inicialização.")
            time.sleep(.15)
        process.terminate()
        raise RuntimeError("Não foi possível iniciar o servidor SWI-Prolog desta sala. Verifique se o SWI-Prolog está instalado.")

    def post(self, room_id: str, path: str, payload: dict) -> dict:
        response = self._session(room_id).post(self._url(room_id) + path, json=payload, timeout=4)
        response.raise_for_status()
        return response.json()

    def get(self, room_id: str, path: str) -> dict:
        response = self._session(room_id).get(self._url(room_id) + path, timeout=4)
        response.raise_for_status()
        return response.json()

    def close_all(self):
        for process in self._processes.values():
            if process.poll() is None:
                process.terminate()
