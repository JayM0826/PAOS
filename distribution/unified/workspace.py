"""Keyboard workspace for the Full framebuffer. / Full 帧缓冲键盘桌面。"""
from . import catalog, devices, insights
from .raster import Canvas


PAPER, WHITE, RULE = 0xEEF3F4, 0xFFFFFF, 0xD8E3E5
INK, MUTED, NAVY = 0x102D3C, 0x496374, 0x102737
TEAL, MINT, ALERT = 0x006B64, 0x7AE6CA, 0xAE421E
APPS = {
    "notes": ("Three notes", 0x955814, 0xFFF0CF),
    "insights": ("Memory trends", TEAL, 0xD6F5E9),
    "devices": ("Device status", 0x3157A8, 0xE2ECFF),
    "files": ("Recent reports", 0x6948A2, 0xEEE7FF),
    "documents": ("Documents", 0x215B83, 0xD6EDFF),
    "apps": ("Apps", 0x8C394C, 0xFFE1E7),
}
SHORTCUTS = {"home": "F1", "notes": "F2", "insights": "F3", "devices": "F4",
             "files": "F5", "documents": "F8", "apps": "F9"}
STORAGE = {
    "ready": "Ready to save",
    "saved": "Saved",
    "dirty": "Unsaved changes",
    "disabled": "Notes disabled",
    "error": "Storage error",
}


def _icon(c, x, y, app):
    _, ink, tint = APPS[app]
    c.rect(x, y, 48, 48, tint, 12)
    if app == "apps":
        for i in range(4):
            c.rect(x+11+i%2*15, y+11+i//2*15, 11, 11, ink, 3)
    elif app == "documents":
        c.rect(x+10, y+14, 22, 26, ink, 3)
        c.rect(x+14, y+8, 26, 30, tint, 3)
        c.rect(x+16, y+8, 22, 28, ink, 3)
        for dy in (15, 21, 27):
            c.rect(x+21, y+dy, 12, 2, tint)
    elif app == "notes":
        c.rect(x+13, y+10, 22, 28, ink, 3)
        for dy, length in ((17, 14), (23, 14), (29, 9)):
            c.rect(x+17, y+dy, length, 2, tint)
    elif app == "insights":
        for i, height in enumerate((13, 22, 17, 27)):
            c.rect(x+11+i*7, y+37-height, 5, height, ink, 2)
    elif app == "devices":
        c.rect(x+9, y+12, 26, 20, ink, 3)
        c.rect(x+12, y+15, 20, 14, tint)
        c.rect(x+16, y+34, 9, 3, ink)
        c.rect(x+26, y+19, 15, 21, tint, 3)
        c.rect(x+28, y+21, 11, 17, ink, 2)
        c.rect(x+32, y+34, 3, 2, tint)
    else:
        c.rect(x+9, y+13, 13, 12, ink, 3)
        c.rect(x+9, y+17, 30, 19, ink, 3)
        c.rect(x+12, y+21, 24, 2, tint)


def _rail(c, app, notice=None):
    c.rect(0, 0, 184, 600, NAVY)
    for i in range(4):
        c.rect(23+i%2*15, 32+i//2*15, 12, 12, WHITE if i == 3 else MINT, 3)
    c.text(66, 35, "PAOS", WHITE, 3)
    if notice:
        # Reserve the workspace label area, never cover the active application.
        # 通知只使用侧边栏标题区，不遮挡当前应用。
        ready = notice == "classified"
        c.rect(10, 74, 164, 52, TEAL if ready else ALERT, 8)
        c.text(20, 82, "Task ready" if ready else "Task unclear", WHITE)
        c.text(20, 103, "F8 Review", WHITE)
    else:
        c.text(24, 106, "WORKSPACE", MINT)
    for i, name in enumerate(SHORTCUTS):
        y = 150 + i*52
        active = app == name
        if active:
            c.rect(10, y-17, 164, 48, MINT, 10)
        c.text(22, y, SHORTCUTS[name], INK if active else 0x94B9C6)
        c.text(56, y, name.title(), INK if active else WHITE)
    c.rect(22, 504, 140, 2, 0x345060)
    c.text(22, 529, "ESC", MINT)
    c.text(22, 557, "Dashboard" if app == "home" else "Home", WHITE)


def _home(c, local_disk, shared=False):
    c.rect(212, 28, 560, 164, 0x10494E, 18)
    c.text(242, 66, "Desktop", WHITE, 5)
    if local_disk:
        c.text(242, 126, "F8 Documents on local disk", MINT)
        c.text(242, 158, "F9 Meter on same disk" if shared else "Other apps in RAM only", WHITE)
    else:
        c.text(242, 132, "Press 1 to 4 to open", MINT)
    # Pixel sunset over water. / 像素风水面落日。
    c.circle(661, 100, 46, 0xFFCF84)
    for i in range(5):
        c.rect(609, 112+i*8, 104, 2+i, 0x10494E)
    for i, width in enumerate((160, 94, 52)):
        c.rect(661-width//2, 146+i*9, width, 3, MINT, 1)
    for x, y in ((565, 84), (727, 53), (591, 56), (737, 104)):
        c.rect(x-4, y-1, 10, 2, WHITE)
        c.rect(x, y-5, 2, 10, WHITE)
    for i, app in enumerate(("notes", "insights", "devices", "files")):
        label, ink, tint = APPS[app]
        x, y = 212+i%2*288, 212+i//2*190
        c.rect(x, y, 272, 172, RULE, 16)
        c.rect(x, y, 272, 169, WHITE, 16)
        _icon(c, x+22, y+18, app)
        c.rect(x+214, y+22, 36, 32, tint, 8)
        c.text(x+227, y+31, str(i+1), ink)
        c.text(x+24, y+85, app.title(), INK, 3)
        c.text(x+24, y+128, label, MUTED)


def _notes(c, note, storage):
    if storage in ("disabled", "error"):
        c.rect(212, 126, 560, 180, WHITE, 16)
        disabled = storage == "disabled"
        c.text(244, 168, STORAGE[storage], INK if disabled else ALERT, 3)
        if disabled:
            c.text(244, 234, "F7  Restore notes", TEAL)
        else:
            c.text(244, 234, "Notes unavailable this session", MUTED)
        return
    if storage is not None:
        c.rect(440, 40, 332, 44, WHITE, 10)
        c.text(456, 55, "F6 Save note", TEAL)
        c.text(636, 55, "F7 Disable", INK)
    for i, count in enumerate(note["counts"]):
        x = 212 + i*190
        active = note["slot"] == i+1
        c.rect(x, 126, 180, 56, TEAL if active else WHITE, 12)
        c.text(x+16, 147, f"Note {i+1}", WHITE if active else INK)
        c.text(x+140, 147, f"{count:2}", MINT if active else MUTED)
    status = STORAGE[storage] if storage is not None else "RAM only"
    _editor(c, note, status, storage == "dirty")
    c.text(220, 489, "Up/Down  Switch note    Left/Right  Move", INK)
    c.text(220, 528, "Letters, digits, space    Backspace  Erase", MUTED)


def _editor(c, draft, status, warning):
    text = draft["text"]
    c.rect(212, 198, 560, 260, WHITE, 16)
    for i in range(4):
        y = 226 + i*49
        c.rect(244, y+32, 496, 2, RULE)
        if i*24 < len(text):
            c.text(250, y, text[i*24:(i+1)*24], INK, 3)
    row, col = divmod(draft["cursor"], 24)
    c.rect(247+col*18, 222+row*49, 3, 29, TEAL)
    c.text(244, 421, status, ALERT if warning else TEAL)
    c.text(642, 421, f"{len(text):2} / 90", ALERT if len(text) == 90 else TEAL)


def _row(c, y, active, name):
    if active:
        c.rect(224, y-12, 536, 38, TEAL, 8)
    c.text(286, y, name, WHITE if active else INK)


def _statistics(c, name, stats):
    c.rect(212, 114, 560, 354, WHITE, 16)
    c.text(244, 148, name, INK, 3)
    c.text(244, 196, "Saved document statistics", MUTED)
    for i, key in enumerate(("characters", "words", "lines", "digits")):
        x, y = 244 + i%2*256, 238 + i//2*104
        c.rect(x, y, 240, 90, PAPER, 10)
        c.text(x+18, y+16, key.title(), MUTED)
        c.text(x+18, y+46, str(stats[key]), TEAL, 3)
    c.text(220, 486, "Counted by a separate app process.", TEAL)
    c.text(220, 520, "Characters include spaces.", MUTED)
    c.text(220, 562, "F7 Back to list", INK)


def _document_task(c, data):
    # Only the public sample is shown. / 仅显示固定公开样本。
    status = data["status"]
    c.text(550, 55, "AI task", TEAL)
    c.rect(212, 114, 560, 332, WHITE, 16)
    c.text(238, 140, "/demo", INK, 3)
    c.text(504, 140, status.title(), ALERT if status in ("uncertain", "executing") else TEAL, 3)
    c.text(238, 194, "Public sample only: show memory", INK)
    c.text(238, 228, "Broker between boots. Live target:", MUTED)
    c.text(238, 256, "Paratera / Qwen3.7-Plus", TEAL)
    c.text(238, 290, "1 request / up to 32 output tokens", MUTED)
    c.rect(238, 326, 508, 2, RULE)
    if data["output_tokens"]:
        c.text(238, 350, f"Tokens in {data['input_tokens']}    Out {data['output_tokens']}", MUTED)
    else:
        c.text(238, 350, "Core action: read available memory once", MUTED)
    if status == "done":
        c.text(238, 392, f"Available: {data['result']} MiB", INK, 3)
    else:
        hint = {
            "absent": "Approval locks this sample permanently.",
            "approved": "R Queue for broker",
            "queued": "Shut down for broker handoff.",
            "uncertain": "Request outcome unknown. No retry.",
            "executing": "Core outcome unknown. No retry.",
            "classified": "R Read available memory once",
            "revoked": "Permission revoked.",
        }
        c.text(238, 396, hint[status], TEAL)
    if data["denied"]:
        c.text(220, 464, "Action denied", ALERT)
    if status == "absent":
        c.text(220, 508, "G Approve once    B Test zero budget", INK)
    elif status in ("approved", "queued", "classified"):
        c.text(220, 508, "X Revoke", INK)
    c.text(220, 556, "F7 Back to list", TEAL)


def _local_task(c, data, action):
    # No provider or credential is involved for these three local counts.
    # 三类本地计数既不连接模型，也不读取凭据。
    label, detail = {
        "files": ("Files", "Both document folders, including demo"),
        "apps": ("Apps", "Installed built-ins, including disabled"),
        "cpus": ("CPUs", "Logical CPUs visible to PAOS"),
    }[action]
    status = data["status"]
    c.text(548, 55, "Local count", TEAL)
    c.rect(212, 114, 560, 332, WHITE, 16)
    c.text(238, 140, "/demo", INK, 3)
    c.text(504, 140, status.title(), TEAL, 3)
    c.text(238, 194, "Count " + label, INK, 3)
    c.text(238, 238, detail, MUTED)
    c.text(238, 272, "Local only. No data sent.", TEAL)
    c.rect(238, 302, 508, 2, RULE)
    if status == "done":
        c.text(238, 370, f"Saved count: {data['result']}", INK, 3)
    else:
        prompt = {"absent": "Approval locks the sample permanently.",
                  "approved": "Ready to count once.",
                  "executing": "Outcome unknown. No retry.",
                  "revoked": "Permission revoked. Sample stays locked."}
        c.text(238, 370, prompt[status], INK)
    if data["denied"]:
        c.text(220, 464, "Action denied", ALERT)
    if status == "absent":
        c.text(220, 508, "G Approve once", TEAL)
    elif status == "approved":
        c.text(220, 508, "R Count now    X Revoke", TEAL)
    c.text(220, 556, "F7 Back to documents", MUTED)


def _history_task(c, data, action, history, ram):
    """Review the bound task rather than the current document. / 以任务绑定信息为准。"""
    ident, count = history["id"], history["count"]
    status = data["status"]
    source = ("/work/" if history["folder"] == "work" else "/") + history["name"]
    local = action in ("files", "apps", "cpus")
    title = {"files": "Count documents", "apps": "Count built-in apps", "cpus": "Count CPUs",
             "total": "Total memory", "available": "Available memory", "used": "Used memory"}
    c.text(552, 54, f"History {count}/128", TEAL)
    c.text(552, 80, "RAM only" if ram else "Local disk", ALERT if ram else MUTED)
    c.rect(212, 114, 560, 332, WHITE, 16)
    c.text(238, 136, f"Task #{ident}" if ident else "Draft", TEAL, 3)
    c.text(500, 138, status.title(), ALERT if status in ("executing", "uncertain") else INK, 3)
    c.text(238, 179, "Source  " + source, MUTED)
    c.text(238, 216, title[action], INK, 3)
    if local:
        detail = {"files": "Root and work folders", "apps": "Includes disabled built-in apps",
                  "cpus": "Logical CPUs visible to PAOS"}
        c.text(238, 260, detail[action], MUTED)
        c.text(238, 289, "Local only. No data sent.", TEAL)
    else:
        c.text(238, 256, 'Only query sent: "show memory"', TEAL)
        c.text(238, 281, "Paratera / Qwen3.7-Plus", MUTED)
        usage = (f"Tokens in {data['input_tokens']}    Out {data['output_tokens']}"
                 if data["output_tokens"] else "1 request / up to 32 output tokens")
        c.text(238, 306, usage, MUTED)
    c.rect(238, 338, 508, 2, RULE)
    if status == "done":
        c.text(238, 374, f"Result  {data['result']}" + ("" if local else " MiB"), INK, 3)
    else:
        hint = {"absent": "Review this document before approval.",
                "approved": "Approved for one run.", "revoked": "Permission revoked.",
                "queued": "Submission interrupted. No replay.",
                "pending": "You can leave. Watch for a notice.",
                "classified": "Check memory now?",
                "uncertain": "Request outcome unknown. No retry.",
                "executing": "Run outcome unknown. No retry."}
        c.text(238, 380, hint[status], INK)
    if data["denied"]:
        c.text(238, 414, "Action denied", ALERT)
    action_keys = {"absent": "G Approve once", "approved": "R Run" if local else "R Send sample",
                   "classified": "R Read memory", "pending": "X Cancel locally",
                   "done": "N New from source", "revoked": "N New from source"}
    keys = action_keys.get(status, "")
    if status in ("approved", "classified", "queued"):
        keys += "    X Revoke"
    c.text(220, 468, keys, TEAL)
    c.text(220, 511, "Left/Right Browse tasks", INK)
    c.text(220, 555, "F7 Back to documents", MUTED)


def _resident_task(c, data, action=None, events=False):
    # The label authorizes no actions. Explain each separate user decision.
    # 分类本身不授予权限，分别说明用户需要确认的操作。
    status = data["status"]
    if events and action in ("files", "apps", "cpus"):
        _local_task(c, data, action)
        return
    c.text(548, 55, "Memory check", TEAL)
    c.rect(212, 114, 560, 332, WHITE, 16)
    c.text(238, 140, "/demo", INK, 3)
    c.text(504, 140, status.title(), ALERT if status in ("uncertain", "executing") else TEAL, 3)
    if action:
        # Name the local action separately from the sole public request.
        # 区分本地动作与唯一允许外发的公开查询。
        c.text(238, 184, f"Local task: {action} memory", INK)
        c.text(238, 209, 'Only query sent: "show memory"', TEAL)
    else:
        c.text(238, 193, 'Public sample: "show memory"', INK)
    c.text(238, 236 if action else 229, "Live target: Paratera / Qwen3.7-Plus", MUTED)
    c.text(238, 261, "1 request / up to 32 output tokens", MUTED)
    c.rect(238, 302, 508, 2, RULE)
    if data["output_tokens"]:
        c.text(238, 328, f"Tokens in {data['input_tokens']}    Out {data['output_tokens']}", MUTED)
    else:
        c.text(238, 328, "Core reads memory only if you confirm.", MUTED)
    if status == "done":
        label = "Saved " + action if action else "Saved reading"
        c.text(238, 381, f"{label}: {data['result']} MiB", INK, 3)
    else:
        prompt = {
            "absent": "Approval locks the sample permanently.",
            "approved": "Ready to classify. No request sent yet.",
            "queued": "Interrupted before sending. No replay.",
            "uncertain": "Request outcome unknown. No retry.",
            "pending": "You can leave. Watch for a notice." if events else "You can leave and check back later.",
            "classified": "System request. Check memory now?",
            "executing": "Core outcome unknown. No retry.",
            "revoked": "Permission revoked. Sample stays locked.",
        }
        c.text(238, 389, prompt[status], INK)
    if data["denied"]:
        c.text(220, 464, "Action denied", ALERT)
    actions = {
        "absent": "G Approve once    B Test zero budget",
        "approved": "R Send sample    X Revoke",
        "pending": "X Cancel locally" if events else "P Check status    X Cancel locally",
        "classified": f"R Read {action or 'available'} memory    X Revoke",
        "queued": "X Revoke",
    }
    if status in actions:
        c.text(220, 508, actions[status], TEAL)
    c.text(220, 556, "F7 Back to documents", MUTED)


def _documents(c, doc, ram_only, local_disk, ai_ready=False, ai_locked=False, resident=False,
               asynchronous=False, events=False, task_count=None):
    home = task_count is not None
    mode, status = doc["mode"], doc["status"]
    names, index = doc["names"], doc["index"]
    if local_disk:
        c.text(524, 55, "Local disk", TEAL)
    elif ram_only:
        c.text(524, 55, "RAM only", ALERT)
    if mode == "error":
        _details(c, ("Storage error", "Documents unavailable this session."))
        return
    if local_disk or home:
        work = doc.get("folder") == "work"
        c.text(524, 82, "Folder /work" if work else "Folder /", MUTED)
        if mode == "stats":
            _statistics(c, names[index], doc["stats"])
            return
        if mode == "stats_error":
            c.rect(212, 114, 560, 354, WHITE, 16)
            c.text(244, 164, "Statistics unavailable", ALERT, 3)
            c.text(244, 240, "The app process returned no valid result.", MUTED)
            c.rect(244, 292, 496, 2, RULE)
            c.text(244, 346, "Your document was not changed.", INK)
            c.text(220, 514, "F7 Back to list", INK)
            return
    if mode == "edit":
        c.text(244, 147, names[index], TEAL, 3)
        dirty = status == "dirty"
        _editor(c, doc, "Unsaved changes" if dirty else "Editing", dirty)
        save = "Save to disk" if local_disk else "Save to RAM" if ram_only else "Save"
        c.text(220, 489, f"F6 {save}     F7 Cancel", INK)
        c.text(220, 528, "Left/Right Move     Backspace Erase", MUTED)
        if home:
            c.text(220, 566, "Try cha wenjian then Tab", TEAL)
        return
    c.rect(212, 114, 560, 354, WHITE, 16)
    if mode == "list":
        c.text(676 if local_disk else 652, 55, f"{len(names)} / 8", MUTED)
        for i, name in enumerate(names):
            y = 143 + 42*i
            _row(c, y, index == i, name)
            c.text(244, y, str(i+1), MINT if index == i else MUTED)
        if not names:
            c.text(244, 156, "No documents yet", MUTED, 3)
            if home:
                c.text(244, 226, "Create a task", TEAL, 3)
                c.text(244, 280, "N  Choose a name, then press F6.", INK)
                c.text(244, 314, "Try count files or show total memory.", INK)
                c.text(244, 348, "Or type cha wenjian and press Tab.", INK)
                c.text(244, 398, "F6 Save    A Review task", TEAL)
            elif resident and not work:
                c.text(244, 234, "Try a task" if events else "Try a memory check", TEAL, 3)
                c.text(244, 296, "N  Name the document demo and press F6.", INK)
                if events:
                    c.text(244, 327, "Try show total memory, count files,", INK)
                    c.text(244, 358, "count apps or show cpu count.", INK)
                    c.text(244, 400, "F6 Save    A Review task", TEAL)
                elif asynchronous:
                    c.text(244, 327, "Try how much memory is free,", INK)
                    c.text(244, 358, "show total memory or show used memory.", INK)
                    c.text(244, 400, "F6 Save    A Review before sending", TEAL)
                else:
                    c.text(244, 336, "Type show memory and press F6 to save.", INK)
                    c.text(244, 376, "A  Review the request before sending.", INK)
        saved = "Saved to disk" if local_disk else "Saved to RAM" if ram_only else "Saved"
        feedback = {"ready": "", "saved": saved, "renamed": "Renamed",
                    "removed": "Deleted", "full": "8 document limit reached"}
        c.text(220, 490, feedback[status], ALERT if status == "full" else TEAL)
        if resident and ai_ready:
            c.text(488, 490, "A  Review task" if events else "A  Review memory task", TEAL)
        elif names:
            c.text(528, 490, "Up/Down Select", MUTED)
        if ai_ready and not resident:
            c.text(686, 82, "A AI", TEAL)
        actions = "N New   O Open   R Rename   D Delete" if names else "N New"
        if ai_locked:
            actions = "N New   Task active   A Review" if home else "N New   Sample locked   A AI task"
        c.text(220, 536, actions, INK)
        if home:
            c.text(220, 570, "W Root" if work else "W Work", TEAL)
            if names:
                c.text(356, 570, "S Stats", TEAL)
            c.text(528, 570, f"H History ({task_count})", TEAL)
        elif local_disk:
            c.text(220, 570, "W Open root /" if work else "W Open /work", TEAL)
            if names:
                c.text(528, 570, "S Statistics", TEAL)
    elif mode == "delete":
        c.text(244, 156, "Delete this document?", ALERT, 3)
        c.text(244, 232, names[index], INK, 3)
        c.text(244, 358, "Y Delete    N Keep", INK)
    else:
        creating = mode == "new"
        title = "New document" if creating else "Rename " + names[index]
        c.text(244, 156, title, INK, 3)
        c.text(244, 214, "Name: 1-12 lowercase letters or digits", MUTED)
        c.rect(244, 254, 496, 66, PAPER, 8)
        c.text(264, 276, doc["name"], INK, 3)
        c.rect(262+len(doc["name"])*18, 272, 3, 29, TEAL)
        if status != "ready":
            c.text(244, 346, "Name in use" if status == "exists" else "Enter a name", ALERT)
        action = "Create" if creating else "Rename"
        c.text(244, 410, f"F6 {action}    F7 Cancel", INK)


def _meter(c, data, home_ram=False):
    c.text(560, 55, "M  Built-in apps", TEAL)
    c.rect(212, 114, 560, 312, WHITE, 16)
    c.text(244, 146, "Meter", INK, 4)
    status = data["status"]
    c.text(550, 150, status.title(), ALERT if status == "uncertain" else TEAL, 3)
    c.text(244, 204, "Read available memory once", MUTED)
    c.rect(244, 248, 496, 94, PAPER, 10)
    c.text(266, 266, "Last result", MUTED)
    result = data["result"]
    c.text(266, 298, "No result" if result is None else f"{result} MiB", INK, 3)
    c.text(244, 374, f"Generation {data['generation']}", MUTED)
    c.text(488, 374, "Meter journal in RAM" if home_ram else "Meter journal on disk", TEAL)
    if status == "uncertain":
        c.text(220, 450, "Outcome unknown. All actions blocked.", ALERT)
    elif data["denied"]:
        c.text(220, 450, "Action denied", ALERT)
    c.text(220, 500, "I Install     G Grant once     R Run", INK)
    c.text(220, 546, "V Revoke      X Uninstall", INK)


def _apps(c, data, ram_only, local_disk):
    index = data["index"]
    c.text(544, 55, "This session only", MUTED)
    c.rect(212, 114, 560, 314, WHITE, 16)
    for i, app in enumerate(catalog.APPS):
        y = 143 + i*48
        _row(c, y, i == index, app.title())
        color = MINT if i == index else MUTED
        c.text(244, y, SHORTCUTS[app], color)
        c.text(608, y, data["states"][i].title(), color)
    selected = catalog.APPS[index]
    temporary = ram_only or (local_disk and selected != "documents")
    c.rect(244, 374, 496, 2, RULE)
    c.text(244, 394, catalog.CAPABILITIES[selected], MUTED)
    if data["confirm"]:
        c.text(220, 462, f"Uninstall {selected.title()}?", ALERT, 3)
        c.text(220, 508, "Data stays in RAM this session." if temporary else "Saved data will be kept.", MUTED)
        c.text(220, 552, "Y Uninstall     N Cancel", INK)
    else:
        c.text(220, 466, "Up/Down Select", MUTED)
        action = {"enabled": "D Disable    X Uninstall",
                  "disabled": "E Enable     X Uninstall",
                  "absent": "I Reinstall"}
        c.text(220, 520, action[data["states"][index]], INK)


def _details(c, lines):
    c.rect(212, 126, 560, 374, WHITE, 16)
    for i, label in enumerate(lines):
        y = 156 + i*70
        if i:
            c.rect(240, y-28, 504, 2, RULE)
        c.text(240, y, label, TEAL if i == 0 else INK)
    c.text(220, 538, "Read only", MUTED)


def _files(c, rows, offset):
    c.rect(212, 126, 560, 374, WHITE, 16)
    if not rows:
        c.text(244, 166, "No recent reports", INK, 3)
        return
    report = rows[-1-offset]
    c.text(244, 158, f"Report {report['number']}", INK, 3)
    c.text(640, 162, f"{len(rows)-offset} of {len(rows)}", TEAL)
    c.text(244, 210, "Available memory", MUTED)
    for i, role in enumerate(("desktop", "edge")):
        x = 244 + i*256
        c.rect(x, 248, 240, 130, PAPER, 12)
        c.text(x+20, 266, role.title(), MUTED)
        c.text(x+20, 304, f"{report[role+'_mib']} MiB", INK, 3)
        low = report[role+"_low"]
        c.text(x+20, 346, "Below 20%" if low else "At least 20%", ALERT if low else TEAL)
    c.text(244, 422, "Most available", MUTED)
    c.text(590, 418, report["winner"].title(), TEAL, 3)
    if offset+1 < len(rows):
        c.text(220, 538, "Left  Older", INK)
    if offset:
        c.text(630, 538, "Right  Newer", INK)


def _local_devices(state, local_disk):
    storage = "Documents on disk" if local_disk else "Docs in RAM"
    if state.get("shared") is True:
        storage = "F8 + F9 on disk"
    if "total" not in state:
        return (storage, "Device readings unavailable in preview.")
    core = "ready" if state["core"] else "unavailable"
    keyboard = "ready" if state["keyboard"] else "unavailable"
    return (
        f"Local device - {storage} - {state['status']}",
        f"Total memory      {state['total']} MiB",
        f"Available memory  {state['available']} MiB",
        f"CPUs {state['cpus']}   Tasks {state['tasks']}",
        f"Core {core}   Keyboard {keyboard}",
    )


def render(side, desk, state, rows):
    """Paint a validated workspace snapshot. / 绘制经校验的桌面快照。"""
    app = desk["app"]
    local_disk = desk.get("local_disk") is True
    ram_only = not local_disk and state.get("ram_only") is True
    c = Canvas(side, PAPER)
    _rail(c, app, desk.get("notice"))
    if app == "home":
        _home(c, local_disk, state.get("shared") is True)
        if ram_only:
            c.text(242, 162, "Documents in RAM only", WHITE)
    else:
        _icon(c, 212, 38, app)
        c.text(280, 48, app.title(), INK, 4)
        if app == "notes":
            _notes(c, desk["notes"], desk.get("storage"))
        elif (ram_only or local_disk) and app == "insights" and not rows and "total" in state:
            _details(c, insights.standalone_lines(state))
        elif (ram_only or local_disk) and app in ("files", "insights") and not rows:
            if local_disk:
                _details(c, ("No comparison reports.", "F8 opens documents on the local disk."))
            else:
                _details(c, ("No comparison reports in RAM mode.", "F8 opens your session documents."))
        elif app == "files":
            _files(c, rows, desk["offset"])
        elif app == "insights":
            _details(c, insights.lines(rows))
        elif app == "documents":
            if "ai" in desk:
                if desk.get("home"):
                    _history_task(c, desk["ai"], desk["action"], desk["history"], ram_only)
                elif desk.get("resident"):
                    _resident_task(c, desk["ai"], desk.get("action"), desk.get("events"))
                else:
                    _document_task(c, desk["ai"])
            else:
                _documents(c, desk["documents"], ram_only, local_disk,
                           desk.get("ai_ready"), desk.get("ai_locked"), desk.get("resident"),
                           desk.get("asynchronous"), desk.get("events"), desk.get("task_count"))
        elif app == "apps" and "meter" in desk:
            _meter(c, desk["meter"], desk.get("home_ram"))
        elif app == "apps":
            _apps(c, desk["apps"], ram_only, local_disk)
        else:
            _details(c, _local_devices(state, local_disk) if ram_only or local_disk else devices.lines(state))
        if app == "insights":
            c.text(468, 538, "Offline view - AI off", MUTED)
    return c.image
