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
TOP_STORES_PATH = ROOT_DIR / "top_stores.json"
STORES_DIR = ROOT_DIR / "stores"
DETAILS_DIR = ROOT_DIR / "details"

ONLINE_STORE_ID = "51100000"
GWANGJU_GU = {"동구", "서구", "남구", "북구", "광산구"}
REGION_NORM = {
    "서울특별시": "서울", "서울시": "서울", "서울": "서울",
    "부산광역시": "부산", "부산시": "부산", "부산": "부산",
    "대구광역시": "대구", "대구시": "대구", "대구": "대구",
    "인천광역시": "인천", "인천시": "인천", "인천": "인천",
    "광주광역시": "광주", "광주시": "광주", "광주": "광주",
    "대전광역시": "대전", "대전시": "대전", "대전": "대전",
    "울산광역시": "울산", "울산시": "울산", "울산": "울산",
    "세종특별자치시": "세종", "세종시": "세종", "세종": "세종",
    "경기도": "경기", "경기": "경기",
    "강원특별자치도": "강원", "강원도": "강원", "강원": "강원",
    "충청북도": "충북", "충북": "충북",
    "충청남도": "충남", "충남": "충남",
    "전북특별자치도": "전북", "전라북도": "전북", "전북": "전북",
    "전라남도": "전남", "전남": "전남",
    "경상북도": "경북", "경북": "경북",
    "경상남도": "경남", "경남": "경남",
    "제주특별자치도": "제주", "제주도": "제주", "제주": "제주",
}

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

        def gi(key: str) -> int:
            v = item.get(key)
            return int(v) if v is not None else 0

        first_winners = gi("rnk1WnNope")
        first_prize = gi("rnk1WnAmt")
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
        "w2": gi("rnk2WnNope"),
        "p2": gi("rnk2WnAmt"),
        "w3": gi("rnk3WnNope"),
        "p3": gi("rnk3WnAmt"),
        "w4": gi("rnk4WnNope"),
        "p4": gi("rnk4WnAmt"),
        "w5": gi("rnk5WnNope"),
        "p5": gi("rnk5WnAmt"),
        "a1": gi("winType1"),
        "m1": gi("winType2"),
        "sa1": gi("winType3"),
        "s": gi("wholEpsdSumNtslAmt"),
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


def _clean_spaces(text: object) -> str:
    return " ".join(str(text or "").split())


def _resolve_region_and_addr(rec: dict) -> tuple[str, str]:
    sid = _clean_spaces(rec.get("ltShpId"))
    if sid == ONLINE_STORE_ID:
        return "인터넷", "동행복권(dhlottery.co.kr)"

    rdnm = _clean_spaces(rec.get("rdnm"))
    shp_addr = _clean_spaces(rec.get("shpAddr"))
    bef_addr = _clean_spaces(rec.get("befAddr"))
    addr = (shp_addr or rdnm) if rdnm else (bef_addr or shp_addr)

    reg_raw = _clean_spaces(rec.get("region"))
    if reg_raw == "전남광주" or addr.startswith("전남광주 "):
        toks = addr.split()
        sub = toks[1] if len(toks) > 1 else ""
        reg = "광주" if sub in GWANGJU_GU else "전남"
        if addr.startswith("전남광주 "):
            addr = f"{reg} " + addr[len("전남광주 ") :]
        return reg, addr

    if reg_raw in REGION_NORM:
        return REGION_NORM[reg_raw], addr
    first = addr.split()[0] if addr else ""
    if first in REGION_NORM:
        return REGION_NORM[first], addr
    return "기타", addr


def refresh_top_stores(latest_round: int) -> bool:
    """전국 1·2등 최다 배출 명당 집계(top_stores.json)를 1회 요청으로 자동 갱신."""
    if TOP_STORES_PATH.exists():
        try:
            existing = json.loads(TOP_STORES_PATH.read_text(encoding="utf-8"))
            if int(existing.get("toRound", 0)) >= latest_round and existing.get("stores"):
                print(f"[명당] top_stores.json 이미 최신 ({existing.get('toRound')}회)")
                return False
        except Exception:
            pass

    ts = int(time.time() * 1000)
    url = (
        "https://www.dhlottery.co.kr/wnprchsplcsrch/selectLtWnShp.do"
        f"?srchWnShpRnk=all&srchLtEpsd=&_={ts}"
    )
    decoded = fetch_json(url, referer="https://www.dhlottery.co.kr/wnprchsplcsrch/home", timeout=30.0)
    if not decoded:
        print("[명당] 동행복권 전체 배출점 조회 보류 (다음 실행에서 재시도)")
        return False

    raw_list = decoded.get("data", {}).get("list")
    if not isinstance(raw_list, list) or not raw_list:
        return False

    by_id: dict[str, dict] = {}
    min_round = 10**9
    max_round = 0
    total_r1 = 0
    total_r2 = 0

    for x in raw_list:
        if not isinstance(x, dict):
            continue
        sid = _clean_spaces(x.get("ltShpId"))
        draw = int(x.get("draw") or 0)
        rank = int(x.get("wnShpRnk") or 0)
        if not sid or draw <= 0 or rank not in (1, 2):
            continue
        if draw < min_round:
            min_round = draw
        if draw > max_round:
            max_round = draw

        st = by_id.get(sid)
        if st is None:
            st = {
                "id": sid, "name": "", "addr": "", "region": "", "closed": 0,
                "r1": 0, "r2": 0, "a1": 0, "m1": 0, "s1": 0, "lr": 0, "rec_d": -1,
            }
            by_id[sid] = st

        if rank == 1:
            st["r1"] += 1
            total_r1 += 1
            m = _clean_spaces(x.get("atmtPsvYnTxt"))
            if m == "자동":
                st["a1"] += 1
            elif m == "수동":
                st["m1"] += 1
            elif m == "반자동":
                st["s1"] += 1
        else:
            st["r2"] += 1
            total_r2 += 1

        if draw > st["lr"]:
            st["lr"] = draw
        if draw >= st["rec_d"]:
            reg, addr = _resolve_region_and_addr(x)
            name = _clean_spaces(x.get("shpNm") or x.get("tradNm")) or "상호명 미표기"
            closed = 0 if _clean_spaces(x.get("status")) == "정상" else 1
            if draw > st["rec_d"] or (not st["addr"] and addr) or (st["region"] == "기타" and reg != "기타"):
                st["rec_d"] = draw
                st["name"] = name
                if addr:
                    st["addr"] = addr
                if reg != "기타" or not st["region"]:
                    st["region"] = reg
                st["closed"] = closed

    sorted_stores = sorted(
        by_id.values(),
        key=lambda s: (-s["r1"], -s["r2"], -s["lr"], s["name"]),
    )
    rows = [
        [s["id"], s["name"], s["addr"], s["region"], s["r1"], s["r2"], s["a1"], s["m1"], s["s1"], s["lr"], s["closed"]]
        for s in sorted_stores
    ]
    payload = {
        "schemaVersion": 1,
        "fromRound": min_round if min_round < 10**9 else 262,
        "toRound": max_round,
        "totalStores": len(rows),
        "totalFirstWins": total_r1,
        "totalSecondWins": total_r2,
        "columns": ["id", "name", "addr", "region", "r1", "r2", "a1", "m1", "s1", "lr", "closed"],
        "stores": rows,
    }
    TOP_STORES_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"[명당] top_stores.json 갱신 완료 ({payload['fromRound']}~{max_round}회 · {len(rows):,}곳)")
    return True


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

    # 전국 1·2등 명당 집계(top_stores.json) 최신 회차 동기화
    time.sleep(0.5)
    refresh_top_stores(latest_round)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
