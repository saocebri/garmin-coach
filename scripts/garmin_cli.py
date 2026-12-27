#!/usr/bin/env python3
"""CLI for querying and managing Garmin Connect workouts, schedule, activities, and recovery metrics.

Designed for Antigravity Remote Agents (cloud / mobile without keeping a PC on).
Authentication order:
  1. GARMINTOKENS env var (inline JSON or base64-encoded JSON from garminconnect)
  2. Local session cache (~/.garmin_coach_tokens.json)
  3. GARMIN_EMAIL + GARMIN_PASSWORD env vars (supports interactive/2-step MFA)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from garminconnect import (
    Garmin,
    GarminConnectAuthenticationError,
    GarminConnectConnectionError,
    GarminConnectTooManyRequestsError,
)

DEFAULT_TZ = os.getenv("GARMIN_TZ", "America/Sao_Paulo")
TOKEN_CACHE_PATH = Path.home() / ".garmin_coach_tokens.json"
MFA_STATE_PATH = Path.home() / ".garmin_coach_mfa.json"


def _now_local() -> datetime:
    try:
        return datetime.now(ZoneInfo(DEFAULT_TZ))
    except Exception:
        return datetime.now()


def _parse_token_env(raw: str) -> str:
    """Accept raw JSON tokenstore or base64-encoded JSON tokenstore."""
    stripped = raw.strip()
    if stripped.startswith("{"):
        return stripped
    try:
        decoded = base64.b64decode(stripped).decode("utf-8").strip()
        if decoded.startswith("{"):
            return decoded
    except Exception:
        pass
    return stripped


def _save_token_cache(api: Garmin) -> None:
    try:
        dumped = api.client.dumps()
        TOKEN_CACHE_PATH.write_text(dumped, encoding="utf-8")
        os.chmod(TOKEN_CACHE_PATH, 0o600)
    except Exception:
        pass


def _safe_call(fn, *args, **kwargs) -> Any:
    try:
        return fn(*args, **kwargs)
    except Exception as exc:
        return {"_error": f"{type(exc).__name__}: {exc}"}


def get_client() -> Garmin:
    token_env = os.getenv("GARMINTOKENS", "").strip()
    email = os.getenv("GARMIN_EMAIL", "").strip()
    password = os.getenv("GARMIN_PASSWORD", "").strip()

    # 1. Try GARMINTOKENS environment variable
    if token_env:
        parsed = _parse_token_env(token_env)
        api = Garmin(email=email or None, password=password or None, return_on_mfa=True)
        try:
            api.login(parsed)
            _save_token_cache(api)
            return api
        except GarminConnectAuthenticationError:
            if not (email and password):
                raise

    # 2. Try local cached token file from this VM session
    if TOKEN_CACHE_PATH.is_file():
        cached = TOKEN_CACHE_PATH.read_text(encoding="utf-8").strip()
        if cached:
            api = Garmin(email=email or None, password=password or None, return_on_mfa=True)
            try:
                api.login(cached)
                _save_token_cache(api)
                return api
            except GarminConnectAuthenticationError:
                if not (email and password):
                    raise

    # 3. Try email + password login
    if not email or not password:
        raise GarminConnectAuthenticationError(
            "Credenciais do Garmin não configuradas. Defina GARMIN_EMAIL e "
            "GARMIN_PASSWORD (ou GARMINTOKENS) nas variáveis de ambiente do projeto."
        )

    api = Garmin(email=email, password=password, return_on_mfa=True)
    mfa_status, mfa_state = api.login()
    if mfa_status == "needs_mfa":
        MFA_STATE_PATH.write_text(
            json.dumps({"email": email, "state": mfa_state}), encoding="utf-8"
        )
        os.chmod(MFA_STATE_PATH, 0o600)
        print(
            json.dumps(
                {
                    "status": "needs_mfa",
                    "message": (
                        "A conta Garmin exige código de verificação (2FA/MFA). "
                        "Informe o código recebido para concluir o login com: "
                        "python3 scripts/garmin_cli.py mfa <CODIGO>"
                    ),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        sys.exit(2)

    _save_token_cache(api)
    return api


def cmd_mfa(args: argparse.Namespace) -> None:
    if not MFA_STATE_PATH.is_file():
        raise GarminConnectAuthenticationError(
            "Nenhum login MFA pendente encontrado. Execute um comando de consulta primeiro."
        )
    saved = json.loads(MFA_STATE_PATH.read_text(encoding="utf-8"))
    api = Garmin(email=saved.get("email"), return_on_mfa=True)
    api.resume_login(saved["state"], args.code.strip())
    _save_token_cache(api)
    MFA_STATE_PATH.unlink(missing_ok=True)
    print(
        json.dumps(
            {
                "status": "authenticated",
                "full_name": _safe_call(api.get_full_name),
                "timezone": _safe_call(api.get_user_timezone),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def _summarize_activity(act: dict[str, Any]) -> dict[str, Any]:
    act_type = act.get("activityType") or {}
    return {
        "activityId": act.get("activityId"),
        "activityName": act.get("activityName"),
        "activityType": act_type.get("typeKey") if isinstance(act_type, dict) else act_type,
        "startTimeLocal": act.get("startTimeLocal"),
        "duration_sec": act.get("duration"),
        "movingDuration_sec": act.get("movingDuration"),
        "distance_m": act.get("distance"),
        "elevationGain_m": act.get("elevationGain"),
        "elevationLoss_m": act.get("elevationLoss"),
        "averageSpeed_mps": act.get("averageSpeed"),
        "maxSpeed_mps": act.get("maxSpeed"),
        "averageHR": act.get("averageHR"),
        "maxHR": act.get("maxHR"),
        "avgPower": act.get("avgPower"),
        "normPower": act.get("normPower"),
        "maxPower": act.get("maxPower"),
        "max20MinPower": act.get("max20MinPower"),
        "avgBikingCadenceInRevPerMinute": act.get("averageBikingCadenceInRevPerMinute"),
        "maxBikingCadenceInRevPerMinute": act.get("maxBikingCadenceInRevPerMinute"),
        "activityTrainingLoad": act.get("activityTrainingLoad"),
        "aerobicTrainingEffect": act.get("aerobicTrainingEffect"),
        "anaerobicTrainingEffect": act.get("anaerobicTrainingEffect"),
        "trainingEffectLabel": act.get("trainingEffectLabel"),
        "differenceBodyBattery": act.get("differenceBodyBattery"),
        "calories": act.get("calories"),
        "vO2MaxValue": act.get("vO2MaxValue"),
        "intensityFactor": act.get("intensityFactor"),
        "trainingStressScore": act.get("trainingStressScore"),
        "locationName": act.get("locationName"),
    }


def _extract_activity_detail(api: Garmin, activity_id: str | int, activity_date: str | None = None) -> dict[str, Any]:
    aid = str(activity_id)
    summary = _safe_call(api.get_activity, aid)
    if not activity_date and isinstance(summary, dict):
        start_local = (
            summary.get("summaryDTO", {}).get("startTimeLocal")
            or summary.get("startTimeLocal")
            or ""
        )
        if len(start_local) >= 10:
            activity_date = start_local[:10]

    detail: dict[str, Any] = {
        "activityId": aid,
        "activity": summary,
        "hr_zones": _safe_call(api.get_activity_hr_in_timezones, aid),
        "power_zones": _safe_call(api.get_activity_power_in_timezones, aid),
        "splits": _safe_call(api.get_activity_splits, aid),
        "cycling_ftp": _safe_call(api.get_cycling_ftp),
    }
    if activity_date:
        detail["body_battery_day"] = _safe_call(api.get_body_battery, activity_date, activity_date)
        detail["body_battery_events"] = _safe_call(api.get_body_battery_events, activity_date)
        detail["training_status"] = _safe_call(api.get_training_status, activity_date)
    return detail


def cmd_status(_args: argparse.Namespace) -> None:
    api = get_client()
    out = {
        "status": "ok",
        "full_name": _safe_call(api.get_full_name),
        "timezone": _safe_call(api.get_user_timezone),
        "cycling_ftp": _safe_call(api.get_cycling_ftp),
        "local_date": _now_local().strftime("%Y-%m-%d"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_activities(args: argparse.Namespace) -> None:
    api = get_client()
    now = _now_local()

    if args.yesterday:
        target = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        acts = api.get_activities_by_date(target, target)
        date_range = {"start": target, "end": target}
    elif args.date:
        acts = api.get_activities_by_date(args.date, args.date)
        date_range = {"start": args.date, "end": args.date}
    elif args.days:
        start = (now - timedelta(days=args.days)).strftime("%Y-%m-%d")
        end = now.strftime("%Y-%m-%d")
        acts = api.get_activities_by_date(start, end)
        date_range = {"start": start, "end": end}
    else:
        acts = api.get_activities(0, args.limit)
        date_range = {"limit": args.limit}

    acts_list = acts if isinstance(acts, list) else []
    result: dict[str, Any] = {
        "query": date_range,
        "count": len(acts_list),
        "activities": [_summarize_activity(a) for a in acts_list],
    }

    if args.detailed and acts_list:
        result["details"] = [
            _extract_activity_detail(
                api,
                a["activityId"],
                (a.get("startTimeLocal") or "")[:10] or None,
            )
            for a in acts_list
            if a.get("activityId") is not None
        ]

    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_activity(args: argparse.Namespace) -> None:
    api = get_client()
    now = _now_local()

    if args.yesterday:
        target = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        acts = api.get_activities_by_date(target, target)
        if not acts:
            print(
                json.dumps(
                    {
                        "date": target,
                        "count": 0,
                        "message": f"Nenhuma atividade encontrada em {target}.",
                        "latest_activity": _summarize_activity(api.get_last_activity() or {}),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return
        out = {
            "date": target,
            "count": len(acts),
            "summaries": [_summarize_activity(a) for a in acts],
            "details": [
                _extract_activity_detail(api, a["activityId"], target)
                for a in acts
                if a.get("activityId") is not None
            ],
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    if args.latest or not args.activity_id:
        last = api.get_last_activity()
        if not last or not last.get("activityId"):
            print(json.dumps({"count": 0, "message": "Nenhuma atividade encontrada."}, ensure_ascii=False, indent=2))
            return
        aid = last["activityId"]
        adate = (last.get("startTimeLocal") or "")[:10] or None
        out = {
            "summary": _summarize_activity(last),
            "detail": _extract_activity_detail(api, aid, adate),
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    out = _extract_activity_detail(api, args.activity_id)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_recovery(args: argparse.Namespace) -> None:
    api = get_client()
    now = _now_local()
    target = args.date or now.strftime("%Y-%m-%d")
    target_dt = datetime.strptime(target, "%Y-%m-%d")
    start_7d = (target_dt - timedelta(days=6)).strftime("%Y-%m-%d")

    out = {
        "date": target,
        "range_7d": {"start": start_7d, "end": target},
        "sleep": _safe_call(api.get_sleep_data, target),
        "hrv": _safe_call(api.get_hrv_data, target),
        "hrv_7d": _safe_call(api.get_hrv_data_range, start_7d, target),
        "rhr": _safe_call(api.get_rhr_day, target),
        "rhr_7d": _safe_call(api.get_rhr_daily, start_7d, target),
        "body_battery": _safe_call(api.get_body_battery, target, target),
        "training_readiness": _safe_call(api.get_training_readiness, target),
        "training_status": _safe_call(api.get_training_status, target),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# Workout builder & management helpers
# ---------------------------------------------------------------------------

SPORT_TYPES: dict[str, dict[str, Any]] = {
    "running": {"sportTypeId": 1, "sportTypeKey": "running", "displayOrder": 1},
    "cycling": {"sportTypeId": 2, "sportTypeKey": "cycling", "displayOrder": 2},
    "other": {"sportTypeId": 3, "sportTypeKey": "other", "displayOrder": 3},
    "swimming": {"sportTypeId": 4, "sportTypeKey": "swimming", "displayOrder": 4},
    "strength": {"sportTypeId": 5, "sportTypeKey": "strength_training", "displayOrder": 5},
    "cardio": {"sportTypeId": 6, "sportTypeKey": "cardio_training", "displayOrder": 6},
    "walking": {"sportTypeId": 9, "sportTypeKey": "walking", "displayOrder": 9},
    "hiking": {"sportTypeId": 11, "sportTypeKey": "hiking", "displayOrder": 11},
}

STEP_TYPES: dict[str, dict[str, Any]] = {
    "warmup": {"stepTypeId": 1, "stepTypeKey": "warmup", "displayOrder": 1},
    "cooldown": {"stepTypeId": 2, "stepTypeKey": "cooldown", "displayOrder": 2},
    "interval": {"stepTypeId": 3, "stepTypeKey": "interval", "displayOrder": 3},
    "recovery": {"stepTypeId": 4, "stepTypeKey": "recovery", "displayOrder": 4},
    "rest": {"stepTypeId": 5, "stepTypeKey": "rest", "displayOrder": 5},
    "repeat": {"stepTypeId": 6, "stepTypeKey": "repeat", "displayOrder": 6},
    "other": {"stepTypeId": 7, "stepTypeKey": "other", "displayOrder": 7},
    "main": {"stepTypeId": 8, "stepTypeKey": "main", "displayOrder": 8},
}

END_CONDITIONS: dict[str, dict[str, Any]] = {
    "lap_button": {"conditionTypeId": 1, "conditionTypeKey": "lap.button", "displayOrder": 1, "displayable": True},
    "time": {"conditionTypeId": 2, "conditionTypeKey": "time", "displayOrder": 2, "displayable": True},
    "distance": {"conditionTypeId": 3, "conditionTypeKey": "distance", "displayOrder": 3, "displayable": True},
    "calories": {"conditionTypeId": 4, "conditionTypeKey": "calories", "displayOrder": 4, "displayable": True},
    "iterations": {"conditionTypeId": 7, "conditionTypeKey": "iterations", "displayOrder": 7, "displayable": False},
}

TARGET_TYPES: dict[str, dict[str, Any]] = {
    "no_target": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target", "displayOrder": 1},
    "power": {"workoutTargetTypeId": 2, "workoutTargetTypeKey": "power.zone", "displayOrder": 2},
    "cadence": {"workoutTargetTypeId": 3, "workoutTargetTypeKey": "cadence", "displayOrder": 3},
    "hr": {"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone", "displayOrder": 4},
    "speed": {"workoutTargetTypeId": 5, "workoutTargetTypeKey": "speed.zone", "displayOrder": 5},
    "pace": {"workoutTargetTypeId": 6, "workoutTargetTypeKey": "pace.zone", "displayOrder": 6},
}

PERCENT_UNIT = {"unitId": 253, "unitKey": "percent", "factor": 1.0}


def _load_json_spec(raw: str) -> dict[str, Any]:
    """Load JSON from '-' (stdin), a file path, or an inline JSON string."""
    if raw == "-":
        text = sys.stdin.read()
    else:
        path = Path(raw)
        if path.is_file():
            text = path.read_text(encoding="utf-8")
        else:
            text = raw
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido em --spec: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("O spec de treino deve ser um objeto JSON.")
    return parsed


def _build_target_fields(target: dict[str, Any] | None, *, secondary: bool = False) -> dict[str, Any]:
    type_key = "secondaryTargetType" if secondary else "targetType"
    v1_key = "secondaryTargetValueOne" if secondary else "targetValueOne"
    v2_key = "secondaryTargetValueTwo" if secondary else "targetValueTwo"
    unit_key = "secondaryTargetValueUnit" if secondary else "targetValueUnit"
    zone_key = "secondaryZoneNumber" if secondary else "zoneNumber"

    if not target:
        if secondary:
            return {
                type_key: None,
                v1_key: None,
                v2_key: None,
                unit_key: None,
                zone_key: None,
            }
        return {
            type_key: TARGET_TYPES["no_target"],
            v1_key: None,
            v2_key: None,
            unit_key: None,
            zone_key: None,
        }

    t = str(target.get("type", "no_target")).lower().strip()
    if t in ("no_target", "none"):
        return {
            type_key: None if secondary else TARGET_TYPES["no_target"],
            v1_key: None,
            v2_key: None,
            unit_key: None,
            zone_key: None,
        }
    if t == "power_pct":
        return {
            type_key: TARGET_TYPES["power"],
            v1_key: float(target["min"]),
            v2_key: float(target["max"]),
            unit_key: PERCENT_UNIT,
            zone_key: None,
        }
    if t == "power_watts":
        return {
            type_key: TARGET_TYPES["power"],
            v1_key: float(target["min"]),
            v2_key: float(target["max"]),
            unit_key: None,
            zone_key: None,
        }
    if t == "power_zone":
        return {
            type_key: TARGET_TYPES["power"],
            v1_key: None,
            v2_key: None,
            unit_key: None,
            zone_key: int(target["zone"]),
        }
    if t == "hr_bpm":
        return {
            type_key: TARGET_TYPES["hr"],
            v1_key: float(target["min"]),
            v2_key: float(target["max"]),
            unit_key: None,
            zone_key: None,
        }
    if t == "hr_zone":
        return {
            type_key: TARGET_TYPES["hr"],
            v1_key: None,
            v2_key: None,
            unit_key: None,
            zone_key: int(target["zone"]),
        }
    if t == "cadence":
        return {
            type_key: TARGET_TYPES["cadence"],
            v1_key: float(target["min"]),
            v2_key: float(target["max"]),
            unit_key: None,
            zone_key: None,
        }
    raise ValueError(
        f"Tipo de alvo desconhecido '{t}'. Use: power_pct, power_watts, power_zone, hr_bpm, hr_zone, cadence, no_target."
    )


def build_workout_payload(spec: dict[str, Any]) -> dict[str, Any]:
    """Convert either a simplified workout spec or a raw Garmin workout dict into a Garmin payload."""
    if "workoutSegments" in spec:
        return spec

    name = (spec.get("name") or spec.get("workoutName") or "").strip()
    if not name:
        raise ValueError("Campo 'name' é obrigatório no spec do treino.")
    steps_in = spec.get("steps")
    if not isinstance(steps_in, list) or not steps_in:
        raise ValueError("Campo 'steps' deve ser uma lista não vazia.")

    sport_key = str(spec.get("sport", "cycling")).lower().strip()
    if sport_key not in SPORT_TYPES:
        raise ValueError(f"Esporte '{sport_key}' inválido. Opções: {', '.join(sorted(SPORT_TYPES))}.")
    sport = SPORT_TYPES[sport_key]

    counter = {"order": 0, "child_id": 0}

    def _build_steps(items: list[dict[str, Any]], child_step_id: int | None = None) -> tuple[list[dict[str, Any]], float]:
        built: list[dict[str, Any]] = []
        total_secs = 0.0
        for item in items:
            stype = str(item.get("type", "interval")).lower().strip()
            if stype == "repeat":
                iterations = int(item.get("iterations", 0))
                if iterations < 1:
                    raise ValueError("Passo 'repeat' exige 'iterations' >= 1.")
                nested_in = item.get("steps")
                if not isinstance(nested_in, list) or not nested_in:
                    raise ValueError("Passo 'repeat' exige lista não vazia em 'steps'.")
                counter["order"] += 1
                group_order = counter["order"]
                counter["child_id"] += 1
                cid = counter["child_id"]
                nested_built, nested_secs = _build_steps(nested_in, child_step_id=cid)
                total_secs += nested_secs * iterations
                built.append(
                    {
                        "type": "RepeatGroupDTO",
                        "stepOrder": group_order,
                        "stepType": STEP_TYPES["repeat"],
                        "childStepId": cid,
                        "numberOfIterations": iterations,
                        "workoutSteps": nested_built,
                        "endConditionValue": float(iterations),
                        "endCondition": END_CONDITIONS["iterations"],
                        "smartRepeat": False,
                        "skipLastRestStep": item.get("skip_last_rest"),
                    }
                )
                continue

            if stype not in STEP_TYPES or stype == "repeat":
                raise ValueError(
                    f"Tipo de passo inválido '{stype}'. Use: warmup, interval, recovery, rest, cooldown, other, repeat."
                )

            counter["order"] += 1
            step_order = counter["order"]

            if "duration_sec" in item:
                end_cond = END_CONDITIONS["time"]
                end_val: float | None = float(item["duration_sec"])
                total_secs += end_val
            elif "duration_min" in item:
                end_cond = END_CONDITIONS["time"]
                end_val = float(item["duration_min"]) * 60.0
                total_secs += end_val
            elif "distance_m" in item:
                end_cond = END_CONDITIONS["distance"]
                end_val = float(item["distance_m"])
            elif "distance_km" in item:
                end_cond = END_CONDITIONS["distance"]
                end_val = float(item["distance_km"]) * 1000.0
            else:
                end_cond = END_CONDITIONS["lap_button"]
                end_val = None

            step_dto: dict[str, Any] = {
                "type": "ExecutableStepDTO",
                "stepOrder": step_order,
                "stepType": STEP_TYPES[stype],
                "childStepId": child_step_id,
                "description": item.get("notes") or item.get("description"),
                "endCondition": end_cond,
                "endConditionValue": end_val,
                "preferredEndConditionUnit": None,
                "endConditionCompare": None,
            }
            step_dto.update(_build_target_fields(item.get("target"), secondary=False))
            step_dto.update(_build_target_fields(item.get("secondary_target"), secondary=True))
            built.append(step_dto)

        return built, total_secs

    workout_steps, est_secs = _build_steps(steps_in)
    payload: dict[str, Any] = {
        "workoutName": name,
        "description": spec.get("description"),
        "sportType": sport,
        "estimatedDurationInSecs": int(round(est_secs)) if est_secs > 0 else None,
        "workoutSegments": [
            {
                "segmentOrder": 1,
                "sportType": sport,
                "workoutSteps": workout_steps,
            }
        ],
    }
    return payload


def cmd_workouts(args: argparse.Namespace) -> None:
    api = get_client()
    sport_keys = [args.sport] if args.sport else None
    raw = api.get_workouts(start=args.start, limit=args.limit, sport_type_keys=sport_keys)
    summaries = [
        {
            "workoutId": w.get("workoutId"),
            "workoutName": w.get("workoutName"),
            "sport": (w.get("sportType") or {}).get("sportTypeKey"),
            "estimatedDurationInSecs": w.get("estimatedDurationInSecs"),
            "description": w.get("description"),
            "updatedDate": w.get("updatedDate"),
            "createdDate": w.get("createdDate"),
        }
        for w in (raw or [])
    ]
    print(json.dumps({"count": len(summaries), "workouts": summaries}, ensure_ascii=False, indent=2))


def cmd_workout(args: argparse.Namespace) -> None:
    api = get_client()
    w = api.get_workout_by_id(args.workout_id)
    print(json.dumps(w, ensure_ascii=False, indent=2))


def cmd_schedule(args: argparse.Namespace) -> None:
    api = get_client()
    now = _now_local()
    start = args.start or now.strftime("%Y-%m-%d")
    if args.end:
        end = args.end
    else:
        start_dt = datetime.strptime(start, "%Y-%m-%d")
        end = (start_dt + timedelta(days=args.days)).strftime("%Y-%m-%d")
    items = api.get_scheduled_workouts_by_period(start, end)
    print(
        json.dumps(
            {"start": start, "end": end, "count": len(items or []), "scheduled": items or []},
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_devices(_args: argparse.Namespace) -> None:
    api = get_client()
    devs = api.get_devices()
    out = [
        {
            "deviceId": d.get("deviceId"),
            "displayName": d.get("displayName"),
            "productDisplayName": d.get("productDisplayName"),
            "deviceTypeName": d.get("deviceTypeName"),
            "lastUsed": d.get("lastUsed"),
        }
        for d in (devs or [])
    ]
    print(json.dumps({"count": len(out), "devices": out}, ensure_ascii=False, indent=2))


def cmd_workout_create(args: argparse.Namespace) -> None:
    spec = _load_json_spec(args.spec)
    payload = build_workout_payload(spec)
    if args.dry_run:
        print(json.dumps({"dry_run": True, "payload": payload}, ensure_ascii=False, indent=2))
        return

    api = get_client()
    created = api.upload_workout(payload)
    workout_id = created.get("workoutId") if isinstance(created, dict) else None
    result: dict[str, Any] = {"status": "created", "workoutId": workout_id, "workout": created}

    if args.schedule and workout_id:
        result["scheduled"] = api.schedule_workout(workout_id, args.schedule)

    if args.push and workout_id:
        result["pushed"] = api.push_workout_to_device(workout_id=workout_id, device_id=args.device_id)

    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_workout_update(args: argparse.Namespace) -> None:
    api = get_client()
    existing = api.get_workout_by_id(args.workout_id)

    if args.spec:
        spec = _load_json_spec(args.spec)
        payload = build_workout_payload(spec)
        for preserve_key in ("ownerId", "author", "createdDate"):
            if preserve_key in existing and preserve_key not in payload:
                payload[preserve_key] = existing[preserve_key]
    else:
        payload = dict(existing)

    if args.name is not None:
        payload["workoutName"] = args.name
    if args.description is not None:
        payload["description"] = args.description

    payload["workoutId"] = int(args.workout_id)

    if args.dry_run:
        print(json.dumps({"dry_run": True, "workoutId": args.workout_id, "payload": payload}, ensure_ascii=False, indent=2))
        return

    updated = api.update_workout(args.workout_id, payload)
    print(json.dumps({"status": "updated", "workoutId": args.workout_id, "result": updated}, ensure_ascii=False, indent=2))


def cmd_workout_delete(args: argparse.Namespace) -> None:
    api = get_client()
    res = api.delete_workout(args.workout_id)
    print(json.dumps({"status": "deleted", "workoutId": args.workout_id, "result": res}, ensure_ascii=False, indent=2))


def cmd_workout_schedule(args: argparse.Namespace) -> None:
    api = get_client()
    scheduled = api.schedule_workout(args.workout_id, args.date)
    out: dict[str, Any] = {
        "status": "scheduled",
        "workoutId": args.workout_id,
        "date": args.date,
        "result": scheduled,
    }
    if args.push:
        out["sent_to_devices"] = api.send_scheduled_workouts_to_devices()
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_workout_reschedule(args: argparse.Namespace) -> None:
    api = get_client()
    res = api.reschedule_workout(args.scheduled_workout_id, args.date)
    print(
        json.dumps(
            {
                "status": "rescheduled",
                "scheduledWorkoutId": args.scheduled_workout_id,
                "date": args.date,
                "result": res,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_workout_unschedule(args: argparse.Namespace) -> None:
    api = get_client()
    res = api.unschedule_workout(args.scheduled_workout_id)
    print(
        json.dumps(
            {
                "status": "unscheduled",
                "scheduledWorkoutId": args.scheduled_workout_id,
                "result": res,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_workout_push(args: argparse.Namespace) -> None:
    api = get_client()
    if args.all_scheduled:
        res = api.send_scheduled_workouts_to_devices()
        print(json.dumps({"status": "sent_all_scheduled", "result": res}, ensure_ascii=False, indent=2))
        return
    res = api.push_workout_to_device(workout_id=args.workout_id, device_id=args.device_id)
    print(
        json.dumps(
            {
                "status": "pushed",
                "workoutId": args.workout_id,
                "deviceId": args.device_id,
                "result": res,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def cmd_activity_update(args: argparse.Namespace) -> None:
    fields: dict[str, Any] = {}
    if args.name is not None:
        fields["activityName"] = args.name
    if args.description is not None:
        fields["description"] = args.description
    if args.favorite is not None:
        fields["metadataDTO"] = {"favorite": args.favorite == "true"}
    if not fields:
        raise ValueError("Informe ao menos um campo para atualizar: --name, --description ou --favorite.")

    api = get_client()
    res = api.update_activity(args.activity_id, fields)
    print(
        json.dumps(
            {
                "status": "updated",
                "activityId": args.activity_id,
                "updatedFields": list(fields.keys()),
                "result": res,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="CLI para consultar e gerenciar treinos, agenda, atividades e recuperação no Garmin Connect."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Verifica autenticação e dados básicos do perfil.")
    p_status.set_defaults(func=cmd_status)

    p_mfa = sub.add_parser("mfa", help="Conclui login com código 2FA/MFA pendente.")
    p_mfa.add_argument("code", help="Código de verificação MFA/2FA.")
    p_mfa.set_defaults(func=cmd_mfa)

    p_acts = sub.add_parser("activities", help="Lista atividades por data ou período.")
    p_acts.add_argument("--yesterday", action="store_true", help="Busca atividades de ontem.")
    p_acts.add_argument("--date", help="Data específica (YYYY-MM-DD).")
    p_acts.add_argument("--days", type=int, help="Últimos N dias.")
    p_acts.add_argument("--limit", type=int, default=10, help="Limite de atividades (padrão: 10).")
    p_acts.add_argument("--detailed", action="store_true", help="Inclui zonas de FC/potência, splits e Body Battery.")
    p_acts.set_defaults(func=cmd_activities)

    p_act = sub.add_parser("activity", help="Detalhes completos de uma atividade (potência, zonas, splits, carga).")
    p_act.add_argument("activity_id", nargs="?", help="ID da atividade no Garmin Connect.")
    p_act.add_argument("--yesterday", action="store_true", help="Analisa atividade(s) de ontem.")
    p_act.add_argument("--latest", action="store_true", help="Analisa a atividade mais recente.")
    p_act.set_defaults(func=cmd_activity)

    p_act_upd = sub.add_parser("activity-update", help="Altera título, descrição ou favorito de uma atividade.")
    p_act_upd.add_argument("activity_id", help="ID da atividade no Garmin Connect.")
    p_act_upd.add_argument("--name", help="Novo título da atividade.")
    p_act_upd.add_argument("--description", help="Nova descrição/notas da atividade.")
    p_act_upd.add_argument("--favorite", choices=["true", "false"], help="Marcar/desmarcar favorito.")
    p_act_upd.set_defaults(func=cmd_activity_update)

    p_rec = sub.add_parser("recovery", help="Sono, HRV (noite + 7 dias), FC de repouso, Body Battery e prontidão.")
    p_rec.add_argument("--date", help="Data alvo (YYYY-MM-DD). Padrão: hoje.")
    p_rec.set_defaults(func=cmd_recovery)

    p_devs = sub.add_parser("devices", help="Lista dispositivos Garmin conectados à conta.")
    p_devs.set_defaults(func=cmd_devices)

    p_ws = sub.add_parser("workouts", help="Lista treinos estruturados salvos na biblioteca do Garmin.")
    p_ws.add_argument("--start", type=int, default=0, help="Offset inicial (padrão: 0).")
    p_ws.add_argument("--limit", type=int, default=20, help="Quantidade máxima (padrão: 20).")
    p_ws.add_argument("--sport", help="Filtrar por esporte (ex: cycling, running, strength_training).")
    p_ws.set_defaults(func=cmd_workouts)

    p_w = sub.add_parser("workout", help="Exibe os detalhes completos (blocos/passos) de um treino estruturado.")
    p_w.add_argument("workout_id", help="ID do treino estruturado.")
    p_w.set_defaults(func=cmd_workout)

    p_sched = sub.add_parser("schedule", help="Lista treinos agendados no calendário do Garmin.")
    p_sched.add_argument("--start", help="Data inicial (YYYY-MM-DD). Padrão: hoje.")
    p_sched.add_argument("--end", help="Data final (YYYY-MM-DD).")
    p_sched.add_argument("--days", type=int, default=14, help="Dias a partir de --start se --end omitido (padrão: 14).")
    p_sched.set_defaults(func=cmd_schedule)

    p_wc = sub.add_parser("workout-create", help="Cria e sobe um novo treino estruturado para o Garmin Connect.")
    p_wc.add_argument("--spec", required=True, help="JSON inline, caminho de arquivo JSON, ou '-' para stdin.")
    p_wc.add_argument("--schedule", help="Opcional: agendar automaticamente na data YYYY-MM-DD.")
    p_wc.add_argument("--push", action="store_true", help="Opcional: enviar para o dispositivo após criar.")
    p_wc.add_argument("--device-id", help="ID do dispositivo alvo para --push (padrão: último usado).")
    p_wc.add_argument("--dry-run", action="store_true", help="Apenas gera e exibe o payload Garmin sem enviar.")
    p_wc.set_defaults(func=cmd_workout_create)

    p_wu = sub.add_parser("workout-update", help="Altera um treino estruturado existente no Garmin Connect.")
    p_wu.add_argument("workout_id", help="ID do treino estruturado.")
    p_wu.add_argument("--spec", help="JSON inline, caminho de arquivo ou '-' (simplificado ou JSON completo Garmin).")
    p_wu.add_argument("--name", help="Novo nome do treino.")
    p_wu.add_argument("--description", help="Nova descrição do treino.")
    p_wu.add_argument("--dry-run", action="store_true", help="Apenas exibe o payload que seria enviado sem atualizar.")
    p_wu.set_defaults(func=cmd_workout_update)

    p_wd = sub.add_parser("workout-delete", help="Apaga um treino estruturado da biblioteca do Garmin.")
    p_wd.add_argument("workout_id", help="ID do treino estruturado.")
    p_wd.set_defaults(func=cmd_workout_delete)

    p_wsch = sub.add_parser("workout-schedule", help="Agenda um treino estruturado em uma data do calendário.")
    p_wsch.add_argument("workout_id", help="ID do treino estruturado.")
    p_wsch.add_argument("--date", required=True, help="Data alvo (YYYY-MM-DD).")
    p_wsch.add_argument("--push", action="store_true", help="Enviar treinos agendados para os dispositivos.")
    p_wsch.set_defaults(func=cmd_workout_schedule)

    p_wresch = sub.add_parser("workout-reschedule", help="Move um treino já agendado para outra data.")
    p_wresch.add_argument("scheduled_workout_id", help="ID do agendamento (workoutScheduleId).")
    p_wresch.add_argument("--date", required=True, help="Nova data (YYYY-MM-DD).")
    p_wresch.set_defaults(func=cmd_workout_reschedule)

    p_wunsch = sub.add_parser("workout-unschedule", help="Remove um treino do calendário sem apagar da biblioteca.")
    p_wunsch.add_argument("scheduled_workout_id", help="ID do agendamento (workoutScheduleId).")
    p_wunsch.set_defaults(func=cmd_workout_unschedule)

    p_wpush = sub.add_parser("workout-push", help="Envia um treino (ou todos os agendados) para o dispositivo Garmin.")
    p_wpush.add_argument("workout_id", nargs="?", help="ID do treino (omitir com --all-scheduled ou para o mais recente).")
    p_wpush.add_argument("--device-id", help="ID do dispositivo alvo (padrão: último usado).")
    p_wpush.add_argument("--all-scheduled", action="store_true", help="Enviar todos os treinos agendados para os dispositivos.")
    p_wpush.set_defaults(func=cmd_workout_push)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except (
        GarminConnectAuthenticationError,
        GarminConnectConnectionError,
        GarminConnectTooManyRequestsError,
        ValueError,
    ) as exc:
        print(
            json.dumps(
                {"status": "error", "error_type": type(exc).__name__, "message": str(exc)},
                ensure_ascii=False,
                indent=2,
            ),
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
