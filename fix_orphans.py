#!/usr/bin/env python3
"""Limpiador de sesiones huerfanas de opencode (BD sqlite).

Comportamiento:
- Reasigna sesiones cuya carpeta fue movida/renombrada (mapa conocido o
  heuristica por nombre base en C:/proy y C:/), si hay candidata unica.
- Mata sesiones huerfanas del proyecto 'global' (no ligadas a ningun
  proyecto) que no tienen candidata de reasignacion.
- Deja intactas las sesiones ligadas a proyectos git sin candidata.
- Nunca toca la sesion activa ni el directorio actual del TUI.

Uso: python fix_orphans.py <db> [--cwd=<dir>] [--active=<session_id>]
Salida: JSON en stdout.
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time

# Mapa fijo de reasignaciones conocidas (rutas viejas -> nuevas)
FIXED = {
    "C:/krrier": "C:/proy/krrier1",
    "C:/mousecontrol": "C:/proy/MouSnake",
    "C:/proy/mousecontrol": "C:/proy/MouSnake",
}

HEURISTIC_ROOTS = ("C:/proy", "C:/")


def norm(path):
    return (path or "").replace("\\", "/")


def candidate(old_dir):
    """Devuelve la ruta nueva candidata para un directorio viejo, o None."""
    old = norm(old_dir)
    if old in FIXED:
        if os.path.isdir(FIXED[old]):
            return FIXED[old]
        return None
    base = os.path.basename(old.rstrip("/"))
    if not base:
        return None
    hits = set()
    parent = os.path.dirname(old)
    roots = [parent] + list(HEURISTIC_ROOTS)
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        try:
            names = os.listdir(root)
        except OSError:
            continue
        for name in names:
            low = name.lower()
            if low == base.lower():
                hits.add(os.path.join(root, name))
            elif low.startswith(base.lower()) and len(name) > len(base) and name[len(base):].isdigit():
                hits.add(os.path.join(root, name))
    valid = [h for h in hits if os.path.isdir(h)]
    return valid[0] if len(valid) == 1 else None


def fmt_time_ms():
    return int(time.time() * 1000)


def main():
    args = [a for a in sys.argv[1:]]
    db = cwd = active = None
    for a in args:
        if a.startswith("--db="):
            db = a[5:]
        elif a.startswith("--cwd="):
            cwd = a[6:]
        elif a.startswith("--active="):
            active = a[9:]
    if not db or not os.path.isfile(db):
        print(json.dumps({"err": "base de datos no encontrada: %s" % db},
                         ensure_ascii=False))
        return

    report = {
        "checked": 0,
        "killed": [],
        "reassigned": [],
        "kept": [],
        "errors": [],
        "backup": None,
    }

    try:
        con = sqlite3.connect(db, timeout=60)
    except Exception as ex:
        report["errors"].append("no se pudo abrir la BD: %s" % ex)
        print(json.dumps(report, ensure_ascii=False))
        return

    cur = con.cursor()
    rows = cur.execute(
        "SELECT id, project_id, directory, title FROM session "
        "WHERE directory IS NOT NULL").fetchall()

    killed, reassigned, kept = [], [], []
    now = fmt_time_ms()

    with con:
        for sid, pid, directory, title in rows:
            d = norm(directory)
            if not d or os.path.isdir(d):
                continue
            if sid == active:
                continue
            if cwd and os.path.normcase(d) == os.path.normcase(norm(cwd)):
                continue
            report["checked"] += 1
            entry = {"id": sid, "title": title or "", "dir": d}
            cand = candidate(d)
            if cand:
                # ---- reasignar (tabla + evento session.updated.1) ----
                try:
                    new_path = cand[len("C:/"):]
                    last = cur.execute(
                        "SELECT data FROM event WHERE aggregate_id=? AND type IN "
                        "('session.created.1','session.updated.1') "
                        "ORDER BY seq DESC LIMIT 1", (sid,)).fetchone()
                    if last:
                        import json as _json
                        ev = _json.loads(last[0])
                        info = ev.get("info") or {}
                        if isinstance(info, dict):
                            created = (info.get("time") or {}).get("created") \
                                if isinstance(info.get("time"), dict) else None
                            info["directory"] = cand
                            info["path"] = new_path
                            info["time"] = {"created": created, "updated": now}
                            info.pop("summary", None)
                            ev["sessionID"] = sid
                            row = cur.execute(
                                "SELECT MAX(seq) FROM event WHERE aggregate_id=?", (sid,)).fetchone()
                            new_seq = (row[0] if row[0] is not None else -1) + 1
                            import secrets
                            cur.execute(
                                "INSERT INTO event (id, aggregate_id, seq, type, data) "
                                "VALUES (?,?,?,?,?)",
                                ("evt_orphan_" + secrets.token_hex(8), sid, new_seq,
                                 "session.updated.1", _json.dumps(ev)))
                            cur.execute(
                                "UPDATE event_sequence SET seq=? WHERE aggregate_id=? AND seq<?",
                                (new_seq, sid, new_seq))
                            if cur.rowcount == 0:
                                cur.execute(
                                    "INSERT INTO event_sequence (aggregate_id, seq, owner_id) "
                                    "VALUES (?,?,?)", (sid, new_seq, None))
                    cur.execute(
                        "UPDATE session SET directory=?, path=?, time_updated=? WHERE id=?",
                        (cand, new_path, now, sid))
                    reassigned.append({**entry, "to": cand})
                except Exception as ex:
                    report["errors"].append("%s (%s): %s" % (sid, d, ex))
            elif pid == "global":
                # ---- matar: no ligada a ningun proyecto y sin candidata ----
                try:
                    msg_ids = [r[0] for r in cur.execute(
                        "SELECT id FROM message WHERE session_id=?", (sid,)).fetchall()]
                    part_ids = [r[0] for r in cur.execute(
                        "SELECT id FROM part WHERE session_id=?", (sid,)).fetchall()]
                    aggs = [sid] + msg_ids + part_ids
                    if aggs:
                        ph = ",".join("?" * len(aggs))
                        cur.execute("DELETE FROM event WHERE aggregate_id IN (%s)" % ph, aggs)
                        cur.execute("DELETE FROM event_sequence WHERE aggregate_id IN (%s)" % ph, aggs)
                    cur.execute("DELETE FROM message WHERE session_id=?", (sid,))
                    cur.execute("DELETE FROM part WHERE session_id=?", (sid,))
                    cur.execute("DELETE FROM todo WHERE session_id=?", (sid,))
                    cur.execute("DELETE FROM session_input WHERE session_id=?", (sid,))
                    cur.execute("DELETE FROM session_message WHERE session_id=?", (sid,))
                    cur.execute("DELETE FROM session_context_epoch WHERE session_id=?", (sid,))
                    cur.execute("DELETE FROM session WHERE id=?", (sid,))
                    diff = os.path.join(os.path.dirname(db), "storage",
                                        "session_diff", sid + ".json")
                    if os.path.isfile(diff):
                        try:
                            os.remove(diff)
                        except OSError:
                            pass
                    killed.append(entry)
                except Exception as ex:
                    report["errors"].append("%s (%s): %s" % (sid, d, ex))
            else:
                kept.append(entry)

    con.close()

    report["killed"] = killed
    report["reassigned"] = reassigned
    report["kept"] = kept

    if killed or reassigned:
        try:
            os.makedirs(os.path.join(tempfile.gettempdir(), "opencode"), exist_ok=True)
            backup = os.path.join(tempfile.gettempdir(), "opencode",
                                  "opencode.db.backup.%d" % fmt_time_ms())
            shutil.copy2(db, backup)
            report["backup"] = backup
        except OSError as ex:
            report["errors"].append("backup fallido: %s" % ex)

    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
