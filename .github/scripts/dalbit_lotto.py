"""달빛 사주관 '행운 번호 맞춰보기'용 로또 6/45 추첨 결과 파일 만들기.

동행복권 공개 결과(회차별 당첨번호)를 받아 saju/lotto.json 으로 저장해요.
동행복권은 해외(GitHub 서버) 접속을 막을 때가 있어서, 막히면 공개 미러(smok95/lotto)에서 받아요.
앱은 이 파일만 읽어서 지난주 행운 번호와 비교해요. 비밀값은 필요 없어요.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

OUT = os.environ.get("DALBIT_LOTTO_OUT", "saju/lotto.json")
KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)
FIRST = dt.date(2002, 12, 7)  # 1회 추첨일(토)
API = "https://www.dhlottery.co.kr/common.do"
MIRROR = "https://smok95.github.io/lotto/results/{no}.json"
KEEP = 12  # 최근 몇 회차를 남길지


def latest_draw(now):
    """지금 시각 기준으로 추첨이 끝난 가장 최근 회차와 날짜 (토요일 20:45 추첨, 21:00 이후로 봐요)."""
    d = now.date()
    back = (d.weekday() - 5) % 7  # 토요일=5
    sat = d - dt.timedelta(days=back)
    if back == 0 and now.hour < 21:
        sat -= dt.timedelta(days=7)
    return (sat - FIRST).days // 7 + 1, sat


def fetch_json(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (dalbit-saju lotto check)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def from_official(no):
    q = urllib.parse.urlencode({"method": "getLottoNumber", "drwNo": no})
    j = fetch_json(f"{API}?{q}", 8)
    if j.get("returnValue") != "success":
        raise RuntimeError(f"결과 없음: {j.get('returnValue')}")
    nums = sorted(int(j[f"drwtNo{k}"]) for k in range(1, 7))
    return {"no": int(j["drwNo"]), "date": j["drwNoDate"], "nums": nums, "bonus": int(j["bnusNo"]), "src": "동행복권"}


def from_mirror(no):
    j = fetch_json(MIRROR.format(no=no), 20)
    nums = sorted(int(x) for x in j["numbers"])
    if len(nums) != 6:
        raise RuntimeError("번호 개수가 이상해요")
    return {"no": int(j["draw_no"]), "date": (FIRST + dt.timedelta(days=7 * (int(j["draw_no"]) - 1))).isoformat(), "nums": nums, "bonus": int(j["bonus_no"]), "src": "smok95 미러"}


def get_draw(no):
    errs = []
    for f in (from_official, from_mirror, from_mirror):
        try:
            return f(no)
        except Exception as e:  # 추첨 직후엔 아직 결과가 안 올라와 있을 수 있어요
            errs.append(f"{f.__name__}: {e}")
            time.sleep(3)
    raise RuntimeError(f"{no}회 요청 실패: " + " / ".join(errs))


def main():
    try:
        with open(OUT, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    draws = data.get("draws") or {}
    no, sat = latest_draw(NOW)
    got = 0
    for n in range(no, max(0, no - 4), -1):  # 최근 4회차만 확인(이미 있으면 건너뜀)
        key = (sat - dt.timedelta(days=7 * (no - n))).isoformat()
        if key in draws and draws[key].get("no") == n:
            continue
        try:
            rec = get_draw(n)
            draws[rec["date"]] = rec
            got += 1
        except Exception as e:
            print("실패:", e, file=sys.stderr)
    keep = sorted(draws)[-KEEP:]
    draws = {k: draws[k] for k in keep}
    if not draws:
        sys.exit("추첨 결과를 하나도 받지 못했어요.")
    out = {
        "updated": NOW.isoformat(timespec="minutes"),
        "latest": max(draws),
        "source": "로또 6/45 당첨번호: 동행복권",
        "draws": draws,
    }
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"완료: 새로 받은 회차 {got}개, 최신 {out['latest']} ({draws[out['latest']]['no']}회)")


if __name__ == "__main__":
    main()
