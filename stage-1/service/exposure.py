"""Exposure stage-1 logic: fleet software exposure + daily patch plan.

Pure stdlib, deterministic, no network. Input (POST /score, /exposure or
/patch-plan) is a JSON object:

  {"date": "2026-12-22",
   "machines": [{"id": "web-1", "internet_facing": true, "criticality": "high",
                 "software": [{"name": "openssl", "version": "3.0.1"}]}],
   "advisories": [{"id": "CVE-2026-0001", "package": "openssl",
                   "severity": "critical", "cvss": 9.8,
                   "fixed_version": "3.0.2", "published": "2026-12-20",
                   "exploit_known": true, "title": "..."}]}

Advisory affected-range forms supported: fixed_version (installed < fixed),
affected_versions (exact list), affected_range (comma clauses <,<=,>,>=,==).
Output: per-machine exposures, fleet summary, and a prioritised patch plan
for today (what to patch first, and why).
"""
from __future__ import annotations
import re
from datetime import date

SEVERITY_WEIGHT = {"critical": 10.0, "high": 7.5, "medium": 5.0,
                   "low": 2.5, "none": 0.5}
CRITICALITY = {"critical": 1.6, "high": 1.3, "medium": 1.0, "low": 0.7}

def _norm(name):
    return re.sub(r"[-_.]+", "-", str(name).strip().lower())

def parse_version(v):
    parts = re.split(r"[.\-_+]", str(v).strip().lstrip("vV"))
    out = []
    for p in parts:
        m = re.match(r"(\d+)(.*)", p)
        out.append((int(m.group(1)), m.group(2)) if m else (0, p))
    return out

def cmp_version(a, b):
    pa, pb = parse_version(a), parse_version(b)
    n = max(len(pa), len(pb))
    pa += [(0, "")] * (n - len(pa)); pb += [(0, "")] * (n - len(pb))
    for (na, sa), (nb, sb) in zip(pa, pb):
        if na != nb: return -1 if na < nb else 1
        if sa != sb:
            # release > prerelease suffix (1.0 > 1.0rc1); lexical otherwise
            if sa == "": return 1
            if sb == "": return -1
            return -1 if sa < sb else 1
    return 0

def _clause_ok(installed, clause):
    m = re.match(r"\s*(<=|>=|==|<|>)\s*(\S+)\s*$", clause)
    if not m: return False
    c = cmp_version(installed, m.group(2)); op = m.group(1)
    return {"<": c < 0, "<=": c <= 0, ">": c > 0, ">=": c >= 0,
            "==": c == 0}[op]

def is_affected(installed, advisory):
    if advisory.get("affected_versions"):
        return any(cmp_version(installed, v) == 0
                   for v in advisory["affected_versions"])
    if advisory.get("affected_range"):
        return all(_clause_ok(installed, c)
                   for c in str(advisory["affected_range"]).split(","))
    fixed = advisory.get("fixed_version") or advisory.get("patched_version")
    if fixed:
        return cmp_version(installed, fixed) < 0
    return True  # advisory with no range data: assume affected, say so

def _age_days(published, today):
    try:
        return max(0, (today - date.fromisoformat(str(published)[:10])).days)
    except (ValueError, TypeError):
        return 0

def exposure_report(payload):
    today_raw = payload.get("date") or payload.get("today")
    try:
        today = date.fromisoformat(str(today_raw)[:10]) if today_raw else date.today()
    except ValueError:
        today = date.today()
    machines = payload.get("machines") or payload.get("fleet") or []
    advisories = payload.get("advisories") or []
    by_pkg = {}
    for adv in advisories:
        pkg = adv.get("package") or adv.get("software") or adv.get("name")
        if pkg: by_pkg.setdefault(_norm(pkg), []).append(adv)
    machine_reports, plan = [], []
    for machine in machines:
        mid = machine.get("id") or machine.get("name") or "unknown"
        facing = bool(machine.get("internet_facing") or machine.get("exposed"))
        crit = CRITICALITY.get(str(machine.get("criticality", "medium")).lower(), 1.0)
        exposures = []
        for sw in machine.get("software") or machine.get("packages") or []:
            name = sw.get("name") or sw.get("package"); ver = sw.get("version")
            if not name or ver is None: continue
            for adv in by_pkg.get(_norm(name), []):
                if not is_affected(ver, adv): continue
                sev = str(adv.get("severity", "")).lower()
                base = adv.get("cvss")
                base = float(base) if isinstance(base, (int, float)) else SEVERITY_WEIGHT.get(sev, 5.0)
                age = _age_days(adv.get("published") or adv.get("date"), today)
                score = base * crit * (1.5 if facing else 1.0)
                if adv.get("exploit_known") or adv.get("known_exploited"): score *= 2.0
                score *= 1.0 + min(age, 30) / 100.0  # older unpatched = worse, capped
                score = round(score, 2)
                fixed = adv.get("fixed_version") or adv.get("patched_version")
                entry = {"machine": mid, "package": name, "installed_version": ver,
                         "advisory": adv.get("id") or adv.get("cve"),
                         "severity": sev or None, "cvss": adv.get("cvss"),
                         "fixed_version": fixed, "age_days": age,
                         "internet_facing": facing,
                         "exploit_known": bool(adv.get("exploit_known") or adv.get("known_exploited")),
                         "exposure_score": score,
                         "action": (f"upgrade {name} {ver} -> {fixed}" if fixed
                                    else f"mitigate/remove {name} {ver} (no fixed version published)")}
                exposures.append(entry); plan.append(entry)
        exposures.sort(key=lambda e: -e["exposure_score"])
        machine_reports.append({"id": mid, "internet_facing": facing,
            "exposure_count": len(exposures),
            "max_exposure_score": exposures[0]["exposure_score"] if exposures else 0,
            "exposures": exposures})
    plan.sort(key=lambda e: (-e["exposure_score"], str(e["machine"]), str(e["package"])))
    for i, e in enumerate(plan, 1):
        e["rank"] = i
        e["priority"] = ("P0-today" if e["exposure_score"] >= 15 else
                         "P1-today" if e["exposure_score"] >= 8 else
                         "P2-this-week" if e["exposure_score"] >= 4 else "P3-backlog")
    return {"date": today.isoformat(),
            "summary": {"machines": len(machines),
                        "machines_exposed": sum(1 for m in machine_reports if m["exposure_count"]),
                        "total_exposures": len(plan),
                        "patch_today": sum(1 for e in plan if e["priority"].endswith("today"))},
            "machines": machine_reports, "patch_plan": plan}
