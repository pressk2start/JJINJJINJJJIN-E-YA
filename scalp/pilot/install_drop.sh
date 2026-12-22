#!/bin/bash
# drop_live 설치 (서버의 ubuntu 계정에서). 쓰는 법: curl -fsSL <이 커밋의 이 파일> | bash -s <커밋 전체 번호>
# 1) 호가 점수 시범(ob-pilot)의 새 매수를 먼저 막는다(STOP). 돌던 것은 끄지 않는다 — 들고 있는 것은 그쪽이 규칙대로 판다.
# 2) 그 커밋의 파일을 임시 폴더에 받아 점검(실제 주문 없음)하고, 통과했을 때만 제자리에 놓고 켠다.
# 어디서 멈추든 새 서비스는 켜지지 않는다. bot.py · 녹화 · 계좌 · 키는 건드리지 않는다.
set -u
SHA="${1:-}"
HOME_DIR="${DROP_HOME:-/home/ubuntu}"
RAW="https://raw.githubusercontent.com/pressk2start/JJINJJINJJJIN-E-YA/$SHA/scalp/pilot"
BASE="$HOME_DIR/ob_pilot"
FILES="ob_live.py ob_pilot.py ob_ready.py drop_live.py"
fail() { echo "✗ $1"; echo "INSTALL_FAIL (새 매매는 켜지지 않았다)"; exit 1; }

[[ "$SHA" =~ ^[0-9a-f]{40}$ ]] || fail "커밋 전체 번호(40자)가 필요하다"
if [ -d "$HOME_DIR/ob_pilot_state" ]; then
  touch "$HOME_DIR/ob_pilot_state/STOP" || fail "STOP 파일을 만들지 못했다"
  echo "· 호가 점수 시범: 새 매수 막음(STOP). 들고 있던 것은 규칙대로 판다"
fi
[ -d "$BASE/trend" ] || fail "$BASE 에 예전 시범 파일이 없다"

TMP="$(mktemp -d)" || fail "임시 폴더를 만들지 못했다"
trap 'rm -rf "$TMP"' EXIT
cp -r "$BASE" "$TMP/ob_pilot" || fail "파일을 복사하지 못했다"
for f in $FILES drop-pilot.service; do
  curl -fsSL --retry 3 "$RAW/$f" -o "$TMP/ob_pilot/scalp/pilot/$f" || fail "$f 를 받지 못했다"
done
export DROP_PILOT_STATE_DIR="$HOME_DIR/drop_pilot_state"
OUT="$(python3 "$TMP/ob_pilot/scalp/pilot/drop_live.py" --check 2>&1)"
echo "$OUT"
[ "$(echo "$OUT" | tail -n 1)" = "READY_OK" ] || fail "점검을 통과하지 못했다(위의 ✗ 줄)"

for f in $FILES; do
  cp "$TMP/ob_pilot/scalp/pilot/$f" "$BASE/scalp/pilot/$f.new" && mv "$BASE/scalp/pilot/$f.new" "$BASE/scalp/pilot/$f" || fail "$f 를 놓지 못했다"
done
sudo install -m 644 "$TMP/ob_pilot/scalp/pilot/drop-pilot.service" /etc/systemd/system/drop-pilot.service || fail "서비스 파일을 놓지 못했다"
sudo systemctl daemon-reload
sudo systemctl enable drop-pilot >/dev/null 2>&1
sudo systemctl restart drop-pilot || fail "서비스를 켜지 못했다"
sleep "${DROP_WAIT:-20}"
(cd "$BASE/scalp/pilot" && sha256sum $FILES | cut -c1-8,65-)
if [ "$(systemctl is-active drop-pilot)" = "active" ]; then
  python3 "$BASE/scalp/pilot/drop_live.py" --status
  echo "LIVE_OK"
else
  sudo journalctl -u drop-pilot -n 15 --no-pager
  echo "LIVE_FAIL"
  exit 1
fi
