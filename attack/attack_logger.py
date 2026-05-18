"""Brute force attack run kayıtlarını uygulamaya yazmak için ortak yardımcılar."""

from __future__ import annotations

import os
import threading
import requests

API_BASE_URL = os.environ.get('ATTACK_API_BASE', 'http://127.0.0.1:5001')
TIMEOUT = 3


class AttackRunClient:
    def __init__(
        self,
        *,
        script_name: str,
        target_url: str,
        username: str,
        wordlist_path: str,
        wordlist_size: int,
        thread_count: int,
        delay_seconds: float,
        api_base_url: str = API_BASE_URL,
    ):
        self.script_name = script_name
        self.target_url = target_url
        self.username = username
        self.wordlist_path = wordlist_path
        self.wordlist_size = wordlist_size
        self.thread_count = thread_count
        self.delay_seconds = delay_seconds
        self.api_base_url = api_base_url.rstrip('/')
        self.run_id: int | None = None
        self._session = requests.Session()
        self._lock = threading.Lock()
        self._warned = False

    def start(self) -> int | None:
        payload = {
            'script_name': self.script_name,
            'username': self.username,
            'target_url': self.target_url,
            'wordlist_path': self.wordlist_path,
            'wordlist_size': self.wordlist_size,
            'thread_count': self.thread_count,
            'delay_seconds': self.delay_seconds,
        }
        data = self._post_json('/api/attack-runs/start', payload)
        if isinstance(data, dict):
            self.run_id = data.get('run_id')
        return self.run_id

    def build_login_headers(self, thread_id: int = 1) -> dict[str, str]:
        if not self.run_id:
            return {}
        return {
            'X-Attack-Run-Id': str(self.run_id),
            'X-Attack-Thread-Id': str(max(1, int(thread_id))),
        }

    def log_event(
        self,
        *,
        attempt_no: int,
        thread_id: int,
        password: str,
        status_code: int,
        result: str,
        elapsed_ms: float,
        captcha_solved: bool,
    ):
        if not self.run_id:
            return
        payload = {
            'attempt_no': attempt_no,
            'thread_id': thread_id,
            'password': password,
            'status_code': status_code,
            'result': result,
            'elapsed_ms': elapsed_ms,
            'captcha_solved': captcha_solved,
        }
        self._post_json(f'/api/attack-runs/{self.run_id}/events', payload)

    def finish(
        self,
        *,
        outcome: str,
        found_password: str | None,
        duration_seconds: float,
        total_attempts: int,
        success_count: int,
        blocked_count: int,
        rate_limited_count: int,
        forbidden_count: int,
        error_count: int,
    ):
        if not self.run_id:
            return
        payload = {
            'outcome': outcome,
            'found_password': found_password or '',
            'duration_seconds': duration_seconds,
            'total_attempts': total_attempts,
            'success_count': success_count,
            'blocked_count': blocked_count,
            'rate_limited_count': rate_limited_count,
            'forbidden_count': forbidden_count,
            'error_count': error_count,
        }
        self._post_json(f'/api/attack-runs/{self.run_id}/finish', payload)

    def _post_json(self, path: str, payload: dict):
        url = f'{self.api_base_url}{path}'
        try:
            with self._lock:
                resp = self._session.post(url, json=payload, timeout=TIMEOUT)
            if resp.ok:
                if resp.headers.get('content-type', '').startswith('application/json'):
                    return resp.json()
                return {'ok': True}
            self._warn_once(f'API {resp.status_code} döndü: {url}')
        except requests.RequestException as exc:
            self._warn_once(f'Attack log API erişilemedi: {exc}')
        return None

    def _warn_once(self, message: str):
        if self._warned:
            return
        self._warned = True
        print(f'[!] {message}')
