"""One-time YouTube authorisation, run on your own computer (docs/YOUTUBE_SETUP.md).

    python -m rags2riches.video.youtube_auth C:/path/to/client_secret_xxx.json

Opens the browser, receives the answer on 127.0.0.1 and stores the three values as GitHub Actions secrets
through the gh CLI. Nothing is printed and nothing is written to disk.
"""

import argparse
import base64
import hashlib
import http.server
import json
import secrets
import subprocess
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path

import requests

from rags2riches.video.youtube import ENV, SCOPE, TOKEN_URL

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"


def authorise(client: dict, wait_seconds: int = 300) -> str:
    """Refresh token of the account that approves in the browser (loopback redirect + PKCE)."""
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(64)
    answer: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            mine = q.get("state") == state and ("code" in q or "error" in q)
            if mine:
                answer.update(q)
            self.send_response(200 if mine else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("授權結果已收到，可以關閉這個分頁，回到終端機。".encode() if mine else b"")

        def log_message(self, *args):      # the request line holds the code
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    server.timeout = 5
    redirect = f"http://127.0.0.1:{server.server_port}"
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": SCOPE, "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"})
    print("瀏覽器會打開 Google 授權頁，請選擇要上傳影片的頻道。沒有自動打開的話，請手動開啟：\n" + url)
    webbrowser.open(url)
    deadline = time.time() + wait_seconds
    while not answer and time.time() < deadline:
        server.handle_request()
    server.server_close()
    if "code" not in answer:
        raise SystemExit(f"沒有完成授權：{answer.get('error', '等待逾時')}")
    r = requests.post(TOKEN_URL, timeout=30, data={
        "client_id": client["client_id"], "client_secret": client["client_secret"], "code": answer["code"],
        "code_verifier": verifier, "redirect_uri": redirect, "grant_type": "authorization_code"})
    if not r.ok or "refresh_token" not in r.json():
        raise SystemExit(f"Google 沒有給 refresh token（HTTP {r.status_code}）。請重新執行一次。")
    if SCOPE not in r.json().get("scope", ""):
        raise SystemExit("授權時沒有勾選 YouTube 上傳權限，請重新執行並勾選。")
    return r.json()["refresh_token"]


def store(values: dict[str, str]) -> None:
    for name, value in values.items():      # through stdin, so the value is not in the process list
        r = subprocess.run(["gh", "secret", "set", name], input=value, text=True, capture_output=True)
        if r.returncode:
            raise SystemExit(f"無法寫入 GitHub Secret {name}：{r.stderr.strip()[:300]}\n請先執行 gh auth login，再重新執行。")
        print(f"已設定 GitHub Secret：{name}")


def main() -> None:
    ap = argparse.ArgumentParser(description="YouTube 一次性授權")
    ap.add_argument("client_json", type=Path, help="從 Google Cloud 下載的 OAuth 用戶端 JSON")
    a = ap.parse_args()
    data = json.loads(a.client_json.read_text(encoding="utf-8"))
    if "installed" not in data:
        sys.exit("這個 JSON 不是「電腦版應用程式」類型的 OAuth 用戶端，請重新建立。")
    repo = subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"], capture_output=True, text=True)
    if repo.returncode:
        sys.exit("請在 Rags2Riches 資料夾內執行，並先用 gh auth login 登入 GitHub。")
    print(f"授權完成後會寫入 {repo.stdout.strip()} 的 GitHub Secrets。")
    client = data["installed"]
    token = authorise(client)
    store({ENV[0]: client["client_id"], ENV[1]: client["client_secret"], ENV[2]: token})
    print("完成。下一次影片產生後就會自動上傳。那個 JSON 檔案現在可以刪除。")


if __name__ == "__main__":
    main()
