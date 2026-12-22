#!/bin/bash
# 호가 점수 실매매를 DOS 하나로 줄여 다시 켠다 (사용자 12/22: "호가로 어떻게든 실주문 넣으면서 방법을 찾자").
# 쓰는 법(서버의 ubuntu 계정): curl -fsSL <이 커밋의 이 파일> | bash -s <커밋 전체 번호>
#  1) STOP 으로 새 매수를 먼저 막는다. 들고 있는 것이 있으면 바꾸지 않고 끝낸다(WAIT — 옛 프로그램이 30분 안에 판다).
#  2) 그 커밋의 파일과 DOS 만 남긴 점수 설정을 임시 폴더에서 점검한다(실제 주문 없음). 통과해야만 바꿔 끼운다.
#  3) 옛 ob-pilot 을 끄고 ob-pilot-live(재부팅 뒤에도 켜짐)를 켠다. 장부 · 누적 손익 · 한도는 그대로 이어진다.
# 점수의 정의 · 경계 · 목표 · 손절 · 한도는 바꾸지 않는다. 원래 설정은 score_all10.json 으로 남긴다.
# 어디서 멈추든 STOP 이 남아 새로 사지 않는다. bot.py · 녹화 · 키는 건드리지 않는다.
set -u

fail() { echo "✗ $1"; echo "START_FAIL (지금은 아무것도 새로 사지 않는다)"; exit 1; }

main() {
  local sha="${1:-}" home="${PILOT_HOME:-/home/ubuntu}" wait="${PILOT_WAIT:-20}" market="KRW-DOS"
  local base="$home/ob_pilot" state="$home/ob_pilot_state" files="ob_live.py ob_pilot.py ob_ready.py" src out f
  [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || fail "커밋 전체 번호(40자)가 필요하다"
  [ -d "$base/trend" ] && [ -f "$state/score.json" ] || fail "예전 시범 파일이나 점수 설정이 없다"
  touch "$state/STOP" || fail "STOP 파일을 만들지 못했다"
  echo "· 새 매수를 막았다(STOP)"
  [ "$(systemctl is-active drop-pilot)" = "active" ] && fail "급락 프로그램(drop-pilot)이 켜져 있다 — 이 글을 쓰기 세션에 붙인다"
  sleep "$((wait / 2))"                                              # 막 보낸 주문이 장부에 적힐 틈
  if [ -f "$state/state_live.json" ]; then
    python3 -c "import json,sys; s=json.load(open(sys.argv[1],encoding='utf-8')); sys.exit(1 if s['pos'] or any(o['status'] in ('sent','unknown') for o in s['orders'].values()) else 0)" "$state/state_live.json" \
      || { echo "WAIT 들고 있는 것이 있다(또는 확인 중인 주문). 옛 프로그램이 규칙대로 판다. 35분 뒤 같은 명령을 다시 친다"; exit 1; }
  fi

  TMP="$(mktemp -d)" || fail "임시 폴더를 만들지 못했다"
  trap 'rm -rf "$TMP"' EXIT
  cp -r "$base" "$TMP/ob_pilot" && mkdir "$TMP/state" || fail "파일을 복사하지 못했다"
  for f in $files ob-pilot-live.service; do
    curl -fsSL --retry 3 "https://raw.githubusercontent.com/pressk2start/JJINJJINJJJIN-E-YA/$sha/scalp/pilot/$f" -o "$TMP/ob_pilot/scalp/pilot/$f" || fail "$f 를 받지 못했다"
  done
  src="$state/score_all10.json"; [ -f "$src" ] || src="$state/score.json"
  python3 -c "
import json, sys
c = json.load(open(sys.argv[1], encoding='utf-8'))
c['markets'] = {sys.argv[3]: c['markets'][sys.argv[3]]}
c['version'] = str(c.get('version', '')) + '+DOS'
json.dump(c, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)" "$src" "$TMP/score.json" "$market" || fail "점수 설정에서 $market 를 꺼내지 못했다"
  [ -f "$state/state_live.json" ] && cp "$state/state_live.json" "$TMP/state/"
  out="$(OB_PILOT_STATE_DIR="$TMP/state" OB_PILOT_CONFIG="$TMP/score.json" python3 "$TMP/ob_pilot/scalp/pilot/ob_ready.py" check 2>&1)"
  echo "$out"
  [ "$(echo "$out" | tail -n 1)" = "READY_OK" ] || fail "점검을 통과하지 못했다(위의 ✗ 줄)"

  sudo systemctl stop ob-pilot ob-pilot-live 2>/dev/null
  for f in $files; do
    cp "$TMP/ob_pilot/scalp/pilot/$f" "$base/scalp/pilot/$f.new" && mv "$base/scalp/pilot/$f.new" "$base/scalp/pilot/$f" || fail "$f 를 놓지 못했다"
  done
  [ -f "$state/score_all10.json" ] || cp "$state/score.json" "$state/score_all10.json" || fail "원래 점수 설정을 남기지 못했다"
  cp "$TMP/score.json" "$state/score.json.new" && mv "$state/score.json.new" "$state/score.json" || fail "점수 설정을 놓지 못했다"
  sudo install -m 644 "$TMP/ob_pilot/scalp/pilot/ob-pilot-live.service" /etc/systemd/system/ob-pilot-live.service || fail "서비스 파일을 놓지 못했다"
  sudo systemctl daemon-reload
  sudo systemctl enable ob-pilot-live >/dev/null 2>&1
  rm -f "$state/STOP"
  sudo systemctl restart ob-pilot-live
  sleep "$wait"
  (cd "$base/scalp/pilot" && sha256sum $files | cut -c1-8,65-)
  if [ "$(systemctl is-active ob-pilot-live)" != "active" ]; then
    touch "$state/STOP"
    sudo journalctl -u ob-pilot-live -n 15 --no-pager
    fail "켰는데 돌고 있지 않다"
  fi
  OB_PILOT_STATE_DIR="$state" python3 "$base/scalp/pilot/ob_pilot.py" --status
  echo "LIVE_OK (DOS 만)"
}

main "$@"
