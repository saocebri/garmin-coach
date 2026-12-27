#!/usr/bin/env python3
"""Read-only CLI for querying Garmin Connect workouts and recovery metrics.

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="CLI somente leitura para consultar treinos e recuperação no Garmin Connect."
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

    p_rec = sub.add_parser("recovery", help="Sono, HRV (noite + 7 dias), FC de repouso, Body Battery e prontidão.")
    p_rec.add_argument("--date", help="Data alvo (YYYY-MM-DD). Padrão: hoje.")
    p_rec.set_defaults(func=cmd_recovery)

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
