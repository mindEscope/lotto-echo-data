#!/usr/bin/env python3
"""
매주 토요일 동행복권 공개 당첨번호(lotto_history.json) 및 1·2등 판매점(stores/*.json)
정적 백업 JSON 자동 업데이트 스크립트 (외부 패키지 의존성 없음 · Python 3 표준 라이브러리 전용)
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
HISTORY_PATH = ROOT_DIR / "lotto_history.json"
STORES_DIR = ROOT_DIR / "stores"
DETAILS_DIR = ROOT_DIR / "details"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}


def fetch_json(url: str, referer: str, timeout: float = 8.0) -> dict | None:
    req = urllib.request.Request(
        url,
        headers={**HEADERS, "Referer": referer},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                print(f"[경고] HTTP {resp.status}: {url}")
                return None
            raw = resp.read().decode("utf-8", errors="replace")
            decoded = json.loads(raw)
            return decoded if isinstance(decoded, dict) else None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        print(f"[안내] 조회 보류 ({exc}): {url}")
        return None


def fetch_round_draw_and_detail(round_no: int) -> tuple[dict, dict] | None:
    ts = int(time.time() * 1000)
    url = (
        f"https://www.dhlottery.co.kr/lt645/selectPstLt645Info.do"
        f"?srchLtEpsd={round_no}&_={ts}"
    )
    decoded = fetch_json(url, referer="https://www.dhlottery.co.kr/lt645/result")
    if not decoded:
        return None

    data = decoded.get("data")
    if not isinstance(data, dict):
        return None
    items = data.get("list")
    if not isinstance(items, list) or not items:
        return None

    item = items[0]
    if not isinstance(item, dict):
        return None

    try:
        epsd = int(item["ltEpsd"])
        if epsd != round_no:
            return None
        nums = sorted(
            [
                int(item["tm1WnNo"]),
                int(item["tm2WnNo"]),
                int(item["tm3WnNo"]),
                int(item["tm4WnNo"]),
                int(item["tm5WnNo"]),
                int(item["tm6WnNo"]),
            ]
        )
        bonus = int(item["bnsWnNo"])
        first_winners = int(item.get("rnk1WnNope") or 0)
        first_prize = int(item.get("rnk1WnAmt") or 0)
    except (KeyError, TypeError, ValueError):
        return None

    if len(set(nums)) != 6 or any(n < 1 or n > 45 for n in nums):
        return None
    if bonus < 1 or bonus > 45 or bonus in nums:
        return None

    draw_entry = {
        "r": epsd,
        "n": nums,
        "b": bonus,
        "w1": first_winners,
        "p1": first_prize,
    }
    return draw_entry, decoded


def fetch_stores(round_no: int, rank: int) -> list[dict] | None:
    ts = int(time.time() * 1000)
    url = (
        f"https://www.dhlottery.co.kr/wnprchsplcsrch/selectLtWnShp.do"
        f"?srchWnShpRnk={rank}&srchLtEpsd={round_no}&_={ts}"
    )
    decoded = fetch_json(url, referer="https://www.dhlottery.co.kr/wnprchsplcsrch/home")
    if not decoded:
        return None

    data = decoded.get("data")
    if isinstance(data, dict) and isinstance(data.get("list"), list):
        raw_list = data["list"]
    elif isinstance(decoded.get("stores"), list):
        raw_list = decoded["stores"]
    else:
        return None

    stores: list[dict] = []
    for raw in raw_list:
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("shpNm") or raw.get("tradNm") or raw.get("name") or "").strip()
        addr = str(raw.get("shpAddr") or raw.get("befAddr") or raw.get("address") or "").strip()
        region = str(raw.get("region") or "").strip()
        if not region and addr:
            region = addr.split()[0]
        mode = str(raw.get("atmtPsvYnTxt") or raw.get("mode") or "").strip()
        if not name and not addr:
            continue
        stores.append(
            {
                "name": name or "상호명 미표기",
                "address": addr,
                "region": region or "기타",
                "mode": mode,
            }
        )
    return stores or None


def main() -> int:
    if not HISTORY_PATH.exists():
        print(f"[오류] {HISTORY_PATH} 파일이 없습니다.")
        return 1

    decoded = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    draws_raw = decoded.get("draws", [])
    by_round: dict[int, dict] = {}
    for entry in draws_raw:
        if isinstance(entry, dict) and "r" in entry:
            by_round[int(entry["r"])] = entry

    if not by_round:
        print("[오류] 기존 회차 데이터가 비어 있습니다.")
        return 1

    latest_round = max(by_round)
    added_rounds: list[int] = []

    DETAILS_DIR.mkdir(parents=True, exist_ok=True)
    for target in range(latest_round + 1, latest_round + 13):
        if target > latest_round + 1:
            time.sleep(0.45)
        fetched = fetch_round_draw_and_detail(target)
        if fetched is None:
            break
        draw, raw_detail = fetched
        by_round[target] = draw
        added_rounds.append(target)
        detail_path = DETAILS_DIR / f"{target}.json"
        detail_path.write_text(
            json.dumps(raw_detail, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        print(f"[추가] {target}회 당첨번호·상세 반영 완료: {draw['n']} + {draw['b']}")

    if added_rounds:
        sorted_draws = [by_round[r] for r in sorted(by_round)]
        latest_round = sorted_draws[-1]["r"]
        payload = {
            "schemaVersion": int(decoded.get("schemaVersion", 1)),
            "latestRound": latest_round,
            "totalRounds": len(sorted_draws),
            "draws": sorted_draws,
        }
        HISTORY_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        print(f"[저장] lotto_history.json 갱신 완료 (최신 {latest_round}회, 총 {len(sorted_draws)}회)")
    else:
        print(f"[유지] 새 회차 없음 (현재 최신 {latest_round}회)")

    # 최근 5개 회차의 1~5등 상세(details) 및 1·2등 판매점 캐시 보충 (이미 있는 파일은 건너뜀)
    STORES_DIR.mkdir(parents=True, exist_ok=True)
    DETAILS_DIR.mkdir(parents=True, exist_ok=True)
    recent_rounds = sorted(by_round)[-5:]
    for r in recent_rounds:
        detail_path = DETAILS_DIR / f"{r}.json"
        if not detail_path.exists():
            time.sleep(0.35)
            fetched = fetch_round_draw_and_detail(r)
            if fetched is not None:
                detail_path.write_text(
                    json.dumps(fetched[1], ensure_ascii=False, separators=(",", ":")),
                    encoding="utf-8",
                )
                print(f"[상세] {r}회 1~5등 상세 저장 -> {detail_path.name}")
        for rank in (1, 2):
            out_path = STORES_DIR / f"{r}_r{rank}.json"
            if out_path.exists():
                continue
            time.sleep(0.35)
            stores = fetch_stores(r, rank)
            if stores:
                out_path.write_text(
                    json.dumps(
                        {"round": r, "rank": rank, "stores": stores},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                    encoding="utf-8",
                )
                print(f"[판매점] {r}회 {rank}등 {len(stores)}곳 저장 -> {out_path.name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
