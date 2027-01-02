#!/bin/bash
# 호가 점수 실매매를 고친 판으로 다시 켠다. 규칙을 찾을 기록도 같은 프로그램이 원화 전 종목에서 모은다
# (사용자 12/22: "호가로 어떻게든 실주문 넣으면서 방법을 찾자", "많은 종목을 열어놔야 거기서 어떤 규칙을 찾지").
# 쓰는 법(서버의 ubuntu 계정): curl -fsSL <이 커밋의 이 파일> | bash -s <커밋 전체 번호> [살 종목 — 없거나 all 이면 전 종목을 보다가 직전 거래로 그때그때, 예: KRW-DOS] [하루 횟수 — 없으면 200]
#  1) STOP 으로 새 매수를 먼저 막는다. 들고 있는 것은 그대로 두고, 새 판이 이어받아 판다(목표 · 손절 · 시간은 살 때의 값, 꺾이면 팔기는 새 판의 규칙).
#     여기서 만든 STOP(안에 deploy 라고 적는다)은 새 판을 켜면서 지운다. 사람이 만들어 둔 STOP('매수 쉬기' 버튼 pilot-pause.yml 이 만든 것도)은 끝까지 남긴다 — 사지 않게 해 둔 것을 배포가 몰래 풀지 않게(제3세션 12/28).
#  2) 종목마다의 평소 값을 새로 내고(ob_ready.py baseline — 못 내면 쓰던 것), 그 커밋의 파일과 함께 임시 폴더에서 점검한다(실제 주문 없음). 통과해야만 바꿔 끼운다.
#  3) 파일을 바꿔 끼우고 ob-pilot-live(재부팅 뒤에도 켜짐)를 다시 켠다. 장부 · 누적 손익 · 한도는 그대로 이어진다.
#     새 판이 켜지지 않으면 옛 판으로 되돌려 켠다 — 들고 있는 것을 팔 프로그램이 없는 채로 두지 않는다. 이때 STOP 은 남아 새로 사지 않는다.
#  4) 60종목을 따로 적던 ob-watch 는 끈다: 이제 실매매 프로그램이 전 종목을 읽고 적는다(서버 메모리가 416MB 라 전 종목을 읽는 프로그램을 둘 두지 않는다).
#     적어 둔 것은 지우지 않고 평소를 낼 때 같이 쓴다. 기존 10종목의 12/24 ~ 1/13 은 급락 연구의 검증 구간이라 규칙 찾기에 쓰지 않는다.
#  5) 실매매 탐지기 ob-probe(주문 없음 · 키 없음)를 켠다: 주문 순간의 호가, 체결까지의 시간, 밀린 값, 놓친 목표를 실주문마다 적는다(ob_probe.py). 떨어진 까닭까지 보고 손절했으면, 흐름을 보고 사고팔았으면 얼마였을지, 살 때 이미 힘이 빠지고 있었는지도 여기서 셈한다(ob_cause.py · ob_tide.py · ob_front.py, 기록만).
#     날마다 09:20(KST)에 평소 값을 새로 내는 ob-baseline.timer 도 켠다(살 종목을 정해 켰으면 끈다). 여기서 실패해도 실매매는 그대로 돈다.
#     산 뒤 4시간의 값과 '다르게 팔았으면'(ob_paths.py, 사용자 12/27 "기록만 하자")은 실매매 프로그램이 주문을 다 낸 뒤에 적는다. 파는 법은 바꾸지 않는다.
#  6) 그 기록을 모아 사용자의 텔레그램으로 한 번 보낸다(ob-pack, ob_pack.py. 사용자 1/1 "우리가 그동안 산 것들을 분석해서 … 공식을 찾아내야"): 아직 보내지 않은 것만, 뒤에서 천천히. 견주기는 서버 밖에서 한다.
# 손실 한도(그날 1천 원 · 누적 5천 원)는 없앤다 (사용자 12/27: "한도 걍 없애자"). 그 한도로 멈춰 있던 것도 새 판이 켜지면서 풀린다. 손실 때문에 저절로 멈추는 일은 이제 없다.
# 하루 횟수는 10 → 60 → 200 (사용자 12/23 "한도 제한 풀자", 12/27). 200 은 코드가 허락하는 최대이고, 고장 나서 끝없이 사는 것만 막는 값이다.
# 동시에 드는 종목은 1 → 3 (사용자 12/26: "종목 수도 여유 있게 늘리자". 3 은 코드가 허락하는 최대다).
# 손절은 −2% → −1% (사용자 12/28 밤 "손절 1퍼센트로 변경"). 설정 파일에 무엇이 적혀 있든 stop_pct 로 쓴다. 들고 있던 것은 살 때의 −2% 를 그대로 쓰고, 켠 뒤에 산 것부터 −1% 다.
# 목표 · 보유 시간, 한 번 금액은 설정 파일(score_all10.json)에 적힌 그대로 쓴다.
# 꼭대기를 따라가다 꺾이면 팔기(사용자 12/26 "올라가고 있다 꺾이면 팔고 … 힘이 붙으면 놔둬야지")는 설정에 따로 적혀 있지 않으면 켠다(끄려면 ob_ready.py fade off).
# 급등을 뒤늦게 타지 않기(사용자 12/27 "급등하는 걸 뒤늦게 타는 건 나도 반대")도 설정에 따로 적혀 있지 않으면 켠다(끄려면 surge_pct 0): 15분 사이에 3% 넘게 뛰고
#   아직 그 위에 있는 종목은 한 시간 동안 새로 사지 않는다. 내려왔어도 그때의 신호가 꺼졌다 다시 켜지기 전에는 사지 않는다. 거른 것도 산 셈 치고 4시간씩 적어
#   아침마다 견준다(ob_paths.py). 들고 있는 것을 파는 법은 그대로다. 0 으로 두면 거르지 않고 표시만 해서 똑같이 견준다.
#   다시 켜도 그 전의 급등을 잊지 않는다: 새 판이 켜지면서 1분마다 적어 둔 값(minutes_*.jsonl)에서 앞의 네 시간을 되읽는다.
# 어디서 멈추든 STOP 이 남아 새로 사지 않는다. bot.py · 녹화 · 키는 건드리지 않는다. 급락 시범(crash-pilot)은 파일만 같은 판으로 맞추고 켜지 않는다.
set -u

fail() { echo "✗ $1"; echo "START_FAIL (지금은 아무것도 새로 사지 않는다)"; exit 1; }

up() {                                                               # 매매와 상관없는 서비스 하나를 놓고 켠다
  sudo install -m 644 "$TMP/ob_pilot/scalp/pilot/$1.service" "$units/$1.service" && sudo systemctl daemon-reload || return 1
  sudo systemctl enable "$1" >/dev/null 2>&1
  sudo systemctl restart "$1"
  sleep "$((wait / 2))"
  [ "$(systemctl is-active "$1")" = "active" ] || { sudo journalctl -u "$1" -n 5 --no-pager; return 1; }
}

daily() {                                                            # 날마다 종목마다의 평소 값을 새로 내는 타이머. 살 종목을 정해 켰으면 끈다
  local f
  if [ -n "$only" ]; then sudo systemctl disable --now ob-baseline.timer 2>/dev/null; return 0; fi
  for f in ob-baseline.service ob-baseline.timer; do sudo install -m 644 "$TMP/ob_pilot/scalp/pilot/$f" "$units/$f" || return 1; done
  sudo systemctl daemon-reload && sudo systemctl enable ob-baseline.timer 2>/dev/null && sudo systemctl restart ob-baseline.timer
  [ "$(systemctl is-active ob-baseline.timer)" = "active" ]
}

probe() {
  mkdir -p "$home/ob_probe_state" || return 1
  put scalp/pilot/ob_cause.py && put scalp/pilot/ob_tide.py && put scalp/pilot/ob_front.py && put scalp/pilot/ob_probe.py || return 1
  up ob-probe
}

pack() {                                                             # 기다리지 않는다: 몇 분 ~ 몇십 분 걸린다
  mkdir -p "$home/ob_pack_state" && put scalp/pilot/ob_pack.py || return 1
  sudo install -m 644 "$TMP/ob_pilot/scalp/pilot/ob-pack.service" "$units/ob-pack.service" && sudo systemctl daemon-reload && sudo systemctl restart --no-block ob-pack
}

put() { cp "$TMP/ob_pilot/$1" "$base/$1.new" && mv "$base/$1.new" "$base/$1"; }

back() {                                                             # 바꿔 끼운 것을 옛 판으로 되돌린다
  local f
  for f in $files; do [ ! -f "$TMP/old/$f" ] || cp "$TMP/old/$f" "$base/$f"; done
  cp "$TMP/old/score.json" "$state/score.json"
  [ ! -f "$TMP/old/$unit" ] || { sudo install -m 644 "$TMP/old/$unit" "$units/$unit" && sudo systemctl daemon-reload; }
}

main() {
  local sha="${1:-}" only="${2:-}" count="${3:-200}" home="${PILOT_HOME:-/home/ubuntu}" wait="${PILOT_WAIT:-20}"
  local base="$home/ob_pilot" state="$home/ob_pilot_state" units="${PILOT_UNITS:-/etc/systemd/system}" unit="ob-pilot-live.service" stop_pct=1 src out f was mine=""
  local files="scalp/pilot/ob_live.py scalp/pilot/ob_pilot.py scalp/pilot/ob_paths.py scalp/pilot/ob_ready.py scalp/pilot/crash_live.py trend/h3_executor.py"
  [ "$only" = "all" ] && only=""
  [ -d "$base/trend" ] && [ -f "$state/score.json" ] || fail "예전 시범 파일이나 점수 설정이 없다"
  if [ -e "$state/STOP" ] && [ "$(cat "$state/STOP")" != "deploy" ]; then
    mine="매수를 쉬게 해 두어 새로 사지 않는다(STOP). 다시 사려면 버튼 '실매매 매수 쉬기 · 다시 사기' 에서 '다시 사기' 를 고른다"
    echo "· $mine"
  else
    echo deploy > "$state/STOP" || fail "STOP 파일을 만들지 못했다"
    echo "· 새 매수를 막았다(STOP)"
  fi
  [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || fail "커밋 전체 번호(40자)가 필요하다"
  [[ "$count" =~ ^[1-9][0-9]{0,2}$ ]] && [ "$count" -le 200 ] || fail "하루 횟수는 1 ~ 200 의 수여야 한다"
  for f in drop-pilot crash-pilot; do
    [ "$(systemctl is-active "$f")" = "active" ] && fail "급락 프로그램($f)이 켜져 있다 — 이 글을 쓰기 세션에 붙인다"
  done
  sleep "$((wait / 2))"                                              # 막 보낸 주문이 장부에 적힐 틈

  TMP="$(mktemp -d)" || fail "임시 폴더를 만들지 못했다"
  trap 'rm -rf "$TMP"' EXIT
  cp -r "$base" "$TMP/ob_pilot" && mkdir "$TMP/state" || fail "파일을 복사하지 못했다"
  for f in $files scalp/pilot/ob_{cause,tide,front,probe,pack}.py scalp/pilot/{ob-pilot-live,ob-probe,ob-baseline,ob-pack}.service scalp/pilot/ob-baseline.timer; do
    curl -fsSL --retry 3 "https://raw.githubusercontent.com/pressk2start/JJINJJINJJJIN-E-YA/$sha/$f" -o "$TMP/ob_pilot/$f" || fail "$f 를 받지 못했다"
  done
  src="$state/score_all10.json"; [ -f "$src" ] || src="$state/score.json"
  python3 -c "
import json, sys
c = json.load(open(sys.argv[1], encoding='utf-8'))
only = [m for m in sys.argv[3].split(',') if m]
if only:
    c['markets'] = {m: c['markets'][m] for m in only}
    c['version'] = str(c.get('version', '')) + '+' + '+'.join(m.split('-')[1] for m in only)
else:                                                                # 'made' 가 있으면 평소 값을 날마다 새로 내는 설정이다. 못 낼 때를 위해 마지막으로 낸 것에서 시작한다
    last = json.load(open(sys.argv[5], encoding='utf-8'))
    c.update({k: last[k] for k in ('markets', 'version', 'fit') if last.get('made')}, made='')
c['pilot'] = dict({'fade_sec': 600, 'surge_pct': 3}, **dict(c.get('pilot') or {}, max_entries_per_day=int(sys.argv[4]), max_open=3, stop=float(sys.argv[6]) / 100, loss_cap_krw=0, daily_loss_cap_krw=0))
json.dump(c, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)" "$src" "$TMP/score.json" "$only" "$count" "$state/score.json" "$stop_pct" || fail "점수 설정에서 $only 를 꺼내지 못했다"
  if [ -z "$only" ]; then
    echo "· 종목마다의 평소 값을 낸다(1 ~ 3분 걸린다)"
    OB_PILOT_STATE_DIR="$state" OB_WATCH_STATE_DIR="$home/ob_watch_state" OB_PILOT_CONFIG="$TMP/score.json" python3 "$TMP/ob_pilot/scalp/pilot/ob_ready.py" baseline \
      || echo "· 그래서 쓰던 값으로 켠다. 다음 날 09:20 에 다시 낸다"
  fi
  if [ -f "$state/state_live.json" ]; then
    cp "$state/state_live.json" "$TMP/state/"
    python3 -c "
import json, sys
p = sorted(json.load(open(sys.argv[1], encoding='utf-8'))['pos'])
print('· 들고 있는 것: ' + (' '.join(m.split('-')[1] for m in p) + ' (새 판이 이어서 판다)' if p else '없음'))" "$TMP/state/state_live.json" || fail "실매매 상태 파일을 읽지 못했다"
  fi
  out="$(OB_PILOT_STATE_DIR="$TMP/state" OB_PILOT_CONFIG="$TMP/score.json" python3 "$TMP/ob_pilot/scalp/pilot/ob_ready.py" check 2>&1)"
  echo "$out"
  [ "$(echo "$out" | tail -n 1)" = "READY_OK" ] || fail "점검을 통과하지 못했다(위의 ✗ 줄)"

  mkdir -p "$TMP/old/scalp/pilot" "$TMP/old/trend" && cp "$state/score.json" "$TMP/old/score.json" || fail "옛 판을 남겨 두지 못했다"
  for f in $files; do
    [ ! -f "$base/$f" ] || cp "$base/$f" "$TMP/old/$f" || fail "옛 판을 남겨 두지 못했다"
  done
  [ ! -f "$units/$unit" ] || cp "$units/$unit" "$TMP/old/$unit" || fail "옛 판을 남겨 두지 못했다"
  was="$(systemctl is-active ob-pilot-live)"
  [ -f "$state/score_all10.json" ] || cp "$state/score.json" "$state/score_all10.json" || fail "원래 점수 설정을 남기지 못했다"
  for f in $files; do                                                # 돌고 있는 옛 판은 이미 읽어 둔 코드로 돈다 — 멈추지 않고 바꿔 끼운다
    put "$f" || { back; fail "$f 를 놓지 못했다(옛 판으로 되돌렸다)"; }
  done
  cp "$TMP/score.json" "$state/score.json.new" && mv "$state/score.json.new" "$state/score.json" || { back; fail "점수 설정을 놓지 못했다(옛 판으로 되돌렸다)"; }
  sudo install -m 644 "$TMP/ob_pilot/scalp/pilot/$unit" "$units/$unit" || { back; fail "서비스 파일을 놓지 못했다(옛 판으로 되돌렸다)"; }
  sudo systemctl daemon-reload
  sudo systemctl stop ob-pilot 2>/dev/null
  sudo systemctl enable ob-pilot-live >/dev/null 2>&1
  [ -n "$mine" ] || rm -f "$state/STOP"
  sudo systemctl restart ob-pilot-live
  sleep "$wait"
  (cd "$base" && sha256sum $files | cut -c1-8,65-)
  if [ "$(systemctl is-active ob-pilot-live)" != "active" ]; then
    [ -n "$mine" ] || echo deploy > "$state/STOP"
    sudo journalctl -u ob-pilot-live -n 15 --no-pager
    back
    if [ "$was" = "active" ]; then
      sudo systemctl restart ob-pilot-live
      sleep "$((wait / 2))"
      echo "· 옛 판으로 되돌려 다시 켰다: $(systemctl is-active ob-pilot-live) (들고 있는 것만 판다)"
    fi
    fail "새 판을 켰는데 돌고 있지 않다"
  fi
  OB_PILOT_STATE_DIR="$state" python3 "$base/scalp/pilot/ob_pilot.py" --status
  sudo systemctl disable --now ob-watch 2>/dev/null
  if probe; then echo "PROBE_OK (실매매 탐지)"; else echo "PROBE_FAIL (탐지기만 못 켰다. 실매매는 켜졌다)"; fi
  if daily; then echo "TIMER_OK (날마다 평소 값 새로 내기)"; else echo "TIMER_FAIL (평소 값 새로 내기만 못 켰다. 실매매는 켜졌다)"; fi
  if pack; then echo "PACK_OK (신호들의 기록을 모으기 시작했다. 다 되면 텔레그램으로 간다)"; else echo "PACK_FAIL (기록 보내기만 못 했다. 실매매는 켜졌다)"; fi
  echo "LIVE_OK (${only:-직전 거래로 그때그때} · 동시 3종목 · 하루 $count번 · 손절 −$stop_pct% · 손실 한도 없음${mine:+ · $mine})"
}

main "$@"
