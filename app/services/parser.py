import re
from datetime import datetime, timedelta, timezone

EN_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
HI_MONTHS = {
    "जनवरी": 1, "फरवरी": 2, "मार्च": 3, "अप्रैल": 4, "मई": 5, "जून": 6,
    "जुलाई": 7, "अगस्त": 8, "सितंबर": 9, "अक्टूबर": 10, "नवंबर": 11, "दिसंबर": 12,
}
EN_WEEKDAYS = {
    "sunday": 6, "sun": 6, "monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2, "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4, "saturday": 5, "sat": 5,
}
HI_WEEKDAYS = {
    "रविवार": 6, "सोमवार": 0, "मंगलवार": 1, "बुधवार": 2, "गुरुवार": 3, "शुक्रवार": 4, "शनिवार": 5,
    "इतवार": 6, "मंगल": 1, "बुध": 2, "गुरु": 3, "शुक्र": 4, "शनि": 5,
}
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6,
    "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12,
}


def _num(value):
    v = str(value).strip().lower()
    if v in NUMBER_WORDS:
        return NUMBER_WORDS[v]
    try:
        return int(v)
    except ValueError:
        return None


def _at_hour(dt, hour, minute=0, period=None):
    h = hour
    if period == "pm" and h < 12:
        h += 12
    if period == "am" and h == 12:
        h = 0
    if not period and 1 <= h <= 7:
        h += 12
    return dt.replace(hour=h, minute=minute or 0, second=0, microsecond=0)


def _fmt_label(dt):
    return dt.strftime("%d %b, %I:%M %p").lstrip("0")


def _to_iso(dt):
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def extract_datetime(raw_input, now=None):
    now = now or datetime.now().astimezone()
    if not raw_input:
        return {"date": None, "label": "", "matched": []}
    text = raw_input.lower()
    found = None
    matched = []

    m = re.search(r"\b(?:at\s+)?(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)\b", text, re.I)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        period = "pm" if m.group(3).lower().startswith("p") else "am"
        if 1 <= hour <= 12 and minute < 60:
            h = hour + 12 if (period == "pm" and hour < 12) else 0 if (period == "am" and hour == 12) else hour
            dt = now.replace(hour=h, minute=minute, second=0, microsecond=0)
            if dt < now - timedelta(seconds=60):
                dt += timedelta(days=1)
            found = dt
            matched.append(m.group(0))
            text = text.replace(m.group(0), " ", 1)

    if not found:
        m = re.search(r"(?:^|\s)(?:at\s+)?([01]?\d|2[0-3])[:.]([0-5]\d)(?=\s|$)", text)
        if m:
            dt = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
            if dt < now:
                dt += timedelta(days=1)
            found = dt
            matched.append(m.group(0))
            text = text.replace(m.group(0), " ", 1)

    if not found:
        m = re.search(
            r"(सुबह|सुभ|subah|शाम|sham|shyaam|रात|raat|दोपहर|dopahar|dopohar)?\s*(\d{1,2}|एक|दो|तीन|चार|पांच|पाँच|छह|सात|आठ|नौ|दस|ग्यारह|बारह)\s*(?:बजे|baje|bje)",
            text, re.I,
        )
        if m:
            hour = _num(m.group(2))
            pw = (m.group(1) or "").lower()
            period = None
            if re.search(r"सुबह|सुभ|subah", pw):
                period = "am"
            if re.search(r"शाम|sham|श्याम|दोपहर|dopahar|dopohar|रात|raat", pw):
                period = "pm"
            if hour is not None:
                dt = _at_hour(now, hour, 0, period)
                if dt < now:
                    dt += timedelta(days=1)
                found = dt
                matched.append(m.group(0))
                text = text.replace(m.group(0), " ", 1)

    if not found:
        m = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\b", text)
        if m:
            hour = int(m.group(1))
            minute = int(m.group(2) or 0)
            if 1 <= hour <= 23:
                dt = _at_hour(now, hour, minute, None)
                if dt < now:
                    dt += timedelta(days=1)
                found = dt
                matched.append(m.group(0))
                text = text.replace(m.group(0), " ", 1)

    day_offset = None
    day_match = None
    for rex, off in [(r"\bday after tomorrow\b|परसों", 2), (r"\btomorrow\b|\btom\b|कल", 1), (r"\btoday\b|\btonight\b|आज", 0)]:
        mm = re.search(rex, text)
        if mm:
            day_offset = off
            day_match = mm.group(0)
            text = text.replace(mm.group(0), " ", 1)
            break
    part = re.search(r"\b(morning|afternoon|evening|night)\b|(सुबह|दोपहर|शाम|रात)", text)
    if not found and (day_offset is not None or part):
        dt = now
        if day_offset is not None:
            dt = now + timedelta(days=day_offset)
        if part:
            p = part.group(0).lower()
            hour = 9
            if re.search(r"afternoon|दोपहर", p):
                hour = 15
            elif re.search(r"evening|शाम", p):
                hour = 18
            elif re.search(r"night|रात", p):
                hour = 21
            dt = dt.replace(hour=hour, minute=0, second=0, microsecond=0)
        else:
            dt = dt.replace(hour=9, minute=0, second=0, microsecond=0)
        found = dt
        matched.append(((day_match or "") + " " + (part.group(0) if part else "")).strip())

    if not found:
        names = {**EN_WEEKDAYS, **HI_WEEKDAYS}
        wd_re = re.compile(r"\b(?:next\s+|this\s+)?(" + "|".join(names.keys()) + r")\b", re.I)
        m = wd_re.search(text)
        if m:
            target = names[m.group(1).lower()]
            diff = (target - now.weekday()) % 7 or 7
            if re.match(r"next\s+", m.group(0), re.I):
                diff += 7
            dt = (now + timedelta(days=diff)).replace(hour=9, minute=0, second=0, microsecond=0)
            found = dt
            matched.append(m.group(0))
            text = text.replace(m.group(0), " ", 1)

    if not found:
        month = day = None
        year = now.year
        m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text)
        if m:
            year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            months = {**EN_MONTHS, **HI_MONTHS}
            mnames = "|".join(months.keys())
            md = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s*(?:of\s+)?(" + mnames + r")\b", text, re.I)
            if md:
                day, month = int(md.group(1)), months[md.group(2).lower()]
            else:
                md = re.search(r"\b(" + mnames + r")\s+(\d{1,2})(?:st|nd|rd|th)?\b", text, re.I)
                if md:
                    month, day = months[md.group(1).lower()], int(md.group(2))
            if month is None:
                md = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", text)
                if md:
                    day, month = int(md.group(1)), int(md.group(2))
                    y = int(md.group(3))
                    year = 2000 + y if y < 100 else y
        if month and day and day <= 31 and month <= 12:
            year_ = year
            try:
                dt = now.replace(year=year_, month=month, day=day, hour=9, minute=0, second=0, microsecond=0)
            except ValueError:
                dt = None
            if dt is not None and dt < now:
                try:
                    dt = dt.replace(year=year_ + 1)
                except ValueError:
                    dt = None
            if dt is not None:
                found = dt
                matched.append(m.group(0) if m else "")

    return {"date": _to_iso(found), "label": _fmt_label(found) if found else "", "matched": [x for x in matched if x]}


def extract_entities(text, entities):
    result = {"priorityId": None, "categoryId": None, "folderId": None}
    lower = text.lower()
    for p in entities.get("priorities", []):
        if p["name"].lower() in lower:
            result["priorityId"] = p["id"]
    for c in entities.get("categories", []):
        if c["name"].lower() in lower:
            result["categoryId"] = c["id"]
    for f in entities.get("folders", []):
        if f["name"].lower() in lower:
            result["folderId"] = f["id"]
    return result


def _clean(text):
    return re.sub(r"\s+", " ", text).strip(" ,.;:-")


def _derive_title(text, dt):
    out = re.sub(r"^(?:please\s+)?(?:add|create|make|new|write|save|jot|remember|note|todo|task|reminder|item)\b[:,\s-]*", "", text, flags=re.I)
    out = re.sub(r"\b(?:in|to|into|under)\s+(?:the\s+)?[\w\s]*?\b(?:folder|category|priority)\b.*$", "", out, flags=re.I)
    for phrase in dt.get("matched", []):
        if phrase:
            out = re.sub(re.escape(phrase), " ", out, flags=re.I)
    out = re.sub(r"\b(?:at|on|by|tomorrow|today|tonight|next\s+\w+|this\s+\w+)\b.*$", "", out, flags=re.I)
    out = re.sub(r"कल|आज|परसों|सुबह|दोपहर|शाम|रात|\d+\s*बजे|\d+\s*baje", " ", out)
    return _clean(out)


def parse_command(raw_input):
    original = (raw_input or "").strip()
    text = original.lower()
    if not original:
        return {"intent": "noop", "raw": ""}

    if re.search(r"\b(empty|clear)\s+(the\s+)?bin\b|\bpurge\s+(all|the\s+bin)\b", text) or re.search(r"बिन\s*(खाली|clear|empty)", text):
        return {"intent": "empty_bin", "raw": original}

    if re.match(r"^(undo|restore|वापस)\b", text) or re.search(r"\brestore\b|\bundo\b", text):
        q = re.sub(r"^(undo|restore|वापस|last|the)\b", " ", original, flags=re.I)
        q = re.sub(r"\b(last|action|it|that|please|karo|kro)\b", " ", q, flags=re.I)
        return {"intent": "restore", "query": _clean(q), "raw": original}

    m = re.search(r"\b(?:create|make|add|new|बनाओ|बना|जोड़ो)\s+(?:a\s+|an\s+|new\s+|एक\s+)?(folder|category|priority|list|tag|label)\s*(?:called|named|as|:)?\s*(.+)$", original, re.I)
    if m:
        km = {"folder": "folders", "category": "categories", "priority": "priorities", "list": "folders", "tag": "categories", "label": "categories"}
        name = _clean(re.sub(r"\b(?:please|karo|kar\s+do|do)\b", "", m.group(2), flags=re.I))
        if name:
            return {"intent": "create_entity", "entityKind": km[m.group(1).lower()], "name": name, "raw": original}

    m = re.search(r"\b(?:delete|remove|हटाओ)\s+(?:the\s+|my\s+)?(folder|category|priority)\s+(.+)$", original, re.I)
    if m:
        km = {"folder": "folders", "category": "categories", "priority": "priorities"}
        return {"intent": "delete_entity", "entityKind": km[m.group(1).lower()], "name": _clean(m.group(2)), "raw": original}

    if re.search(r"\b(show|open|go to|view|दिखाओ|खोलो)\b", text):
        mapping = [
            (r"\b(bin|trash|recycle|कचरा)\b", "bin"),
            (r"\b(calendar|schedule)\b|कैलेंडर", "calendar"),
            (r"\b(settings?|config)\b|सेटिंग", "settings"),
            (r"\b(notes?|नोट)", "notes"),
            (r"\b(reminders?|रिमाइंडर)", "reminders"),
            (r"\b(todos?|tasks?|काम)", "todos"),
            (r"\b(dashboard|home|today)\b", "today"),
        ]
        for rex, view in mapping:
            if re.search(rex, text):
                return {"intent": "navigate", "view": view, "raw": original}
        q = _clean(re.sub(r"\b(show|open|go to|view|all|my|me)\b", " ", original, flags=re.I))
        return {"intent": "navigate", "view": "today", "query": q, "raw": original}

    m = re.search(r"\b(?:mark|complete|finish|done)\b.*?\b(.+?)(?:\s+as\s+(?:done|complete|completed|finished))?$", original, re.I)
    if m and re.search(r"\b(mark|complete|done?|finish)\b", text):
        q = _clean(re.sub(r"\b(?:the|task|todo|item|as|done|complete|completed|finished|please)\b", " ", m.group(1), flags=re.I))
        target = q if q and q.lower() not in ("task", "all", "everything") else None
        return {"intent": "complete_item", "query": target, "all": not target, "raw": original}
    if re.match(r"^(done|complete|finish|completed|khatam|हो गया)", text) and len(original.split()) <= 3:
        return {"intent": "complete_item", "query": None, "all": False, "raw": original}

    if re.match(r"^(search|find|look for|खोजो|ढूंढो)\b", text):
        return {"intent": "search", "query": _clean(re.sub(r"^(search|find|look for|for|खोजो|ढूंढो)\b", " ", original, flags=re.I)), "raw": original}

    if re.match(r"^(help|what can you do|commands)\b", text) or "क्या कर सकते" in text:
        return {"intent": "help", "raw": original}

    if re.match(r"^(create|make|add|new|write|save|note|jot|remember|yaad)\b", original, re.I) or (re.search(r"\bnote\b", text) and re.search(r"\b(create|make|add|new)\b", text)):
        is_note = bool(re.search(r"\b(note|notes|जोत|jot|remember)\b", text)) or bool(re.match(r"^note\b", original, re.I))
        body = original
        body = re.sub(r"^(create|make|add|new|write|save|jot|remember)\s+(a\s+|an\s+|नया\s+|एक\s+)?(note|notes|todo|task|reminder|item)?\s*(?:about|on|that|saying|:|-)?\s*", "", body, flags=re.I)
        body = re.sub(r"^(note|todo|task|reminder)\s*(?:that|about|:|-)?\s*", "", body, flags=re.I)
        dt = extract_datetime(body)
        title = _derive_title(body, dt) or _derive_title(original, dt) or _clean(" ".join(dt["matched"])) or _clean(original)
        return {"intent": "create", "kind": "note" if is_note else "todo", "title": title, "body": original, "date": dt["date"], "raw": original}

    if re.search(r"\b(schedule|plan|remind me|set reminder|रिमाइंड)\b", text):
        dt = extract_datetime(original)
        cleaned = re.sub(r"\b(remind me|set reminder|set a reminder|to)\b", " ", original, flags=re.I)
        cleaned = re.sub(r"\b(at|on|by|tomorrow|today|tonight)\b.*$", "", cleaned, flags=re.I)
        title = _clean(cleaned) or _clean(original)
        return {"intent": "create", "kind": "todo", "title": title, "body": original, "date": dt["date"], "raw": original}

    dt = extract_datetime(original)
    return {"intent": "create", "kind": "todo", "title": _derive_title(original, dt) or _clean(original), "body": original, "date": dt["date"], "raw": original}
