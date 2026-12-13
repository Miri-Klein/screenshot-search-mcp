# Screenshot Search MCP 📸🔎

[English](README.md) | **עברית**


שרת MCP שהופך את **הטקסט שבתוך צילומי המסך** לניתן לחיפוש.
שואלים את Claude "תמצא את צילום המסך עם הסיסמה של הוויפי", והוא מוצא אותו, מציג את הטקסט ואפילו את התמונה עצמה.

- **OCR** בעברית ובאנגלית (Tesseract)
- **חיפוש מלא-טקסט** ב-SQLite FTS5 עם tokenizer מסוג trigram, כך ש"סיסמה" מוצא גם "והסיסמה"
- **אינדוקס מצטבר**: רק תמונות חדשות או ששונו עוברות OCR, ותמונות שנמחקו יוצאות מהאינדקס
- **שינוי שמות לפי התוכן**: "Screenshot 2026-12-06 101010.png" הופך ל-"2026-12-06 סיסמה לוויפי.png", רק אחרי אישור, ועם אפשרות ביטול
- תמיכה בצילומי מסך במצב כהה (Dark mode)
- 61 טסטים, כולל בדיקת OCR אמיתית מקצה לקצה
- כל החלטות התכנון והסיבות להן: [DECISIONS.he.md](DECISIONS.he.md)

---

## הכלים ש-Claude מקבל

| כלי | מה הוא עושה |
|---|---|
| `index_screenshots` | סורק את התיקיות ומריץ OCR על תמונות חדשות |
| `search_screenshots` | חיפוש לפי מילים, עם סינון אופציונלי לפי "N הימים האחרונים" |
| `get_screenshot_text` | מחזיר את כל הטקסט שזוהה בצילום אחד |
| `view_screenshot` | מחזיר את התמונה עצמה, כדי ש-Claude יוכל לראות אותה |
| `recent_screenshots` | הצילומים האחרונים |
| `index_status` | מצב המערכת: תיקיות, כמות באינדקס, האם ה-OCR עובד |
| `suggest_screenshot_names` | **תצוגה מקדימה** של שמות חדשים לפי הטקסט. לא משנה כלום בדיסק |
| `rename_screenshots` | משנה שמות, רק אחרי שהמשתמש אישר את הרשימה |
| `undo_renames` | מחזיר את השמות הקודמים |

**שינוי שמות בטוח:** משנים רק צילומים שבאינדקס, הקובץ נשאר באותה תיקייה ושומר על הסיומת, קובץ קיים לעולם לא נדרס (מתווסף " (2)"), תווים שאסורים ב-Windows מוסרים, וכל שינוי נרשם בטבלת היסטוריה כדי שאפשר יהיה לבטל אותו.

---

## ארכיטקטורה

הפרויקט בנוי ב**שכבות** (Layered Architecture). כל שכבה מכירה רק את השכבות שמתחתיה:

```
┌──────────────────────────────────────────────┐
│  server/       שכבת MCP: הגדרת הכלים ועיצוב  │  ← Presentation
│                הפלט. דקה בכוונה, בלי לוגיקה  │
├──────────────────────────────────────────────┤
│  services/     מקרי השימוש: אינדוקס, חיפוש,  │  ← Application
│                סריקת קבצים                    │
├──────────────────────┬───────────────────────┤
│  ocr/                │  storage/             │  ← Infrastructure
│  תמונה → טקסט        │  SQLite + FTS5        │
├──────────────────────┴───────────────────────┤
│  domain/       אובייקטי נתונים פשוטים, בלי I/O│  ← Domain
└──────────────────────────────────────────────┘
        container.py מחבר את כל החלקים (Composition Root)
```

**עקרונות שכדאי להציג:**

1. **הפרדת אחריות (Separation of Concerns)**: רק `storage/` מכיר SQL, רק `ocr/` מכיר Tesseract, ורק `server/` מכיר MCP. אפשר להחליף כל אחד מהם בלי לגעת בשאר.
2. **תלות בממשק ולא במימוש (Dependency Inversion)**: השירותים תלויים ב-`TextExtractor` (Protocol), לא ב-Tesseract. בטסטים מחליפים אותו ב-`FakeExtractor`, כך שהם רצים בשנייה בלי OCR אמיתי.
3. **הזרקת תלויות (Dependency Injection)**: כל מחלקה מקבלת את מה שהיא צריכה בבנאי. החיבור עצמו קורה במקום אחד בלבד, `container.py`.
4. **Repository Pattern**: `ScreenshotRepository` מסתיר את מסד הנתונים מאחורי מתודות כמו `search()` ו-`save()`.
5. **עמידות וביצועים**: תמונה פגומה לא עוצרת סריקה; כל סריקה מוגבלת בזמן (40 שניות) ומתחילה מהצילומים החדשים ביותר, כך שאפשר לחפש בהם מיד; OCR רץ על כמה תמונות במקביל; `view_screenshot` מסרב לפתוח קבצים שלא באינדקס (אבטחה).
6. **מיגרציות לסכמה**: `PRAGMA user_version` מאפשר לשדרג את מבנה מסד הנתונים בלי לאבד נתונים. כך בדיוק נוספה טבלת `rename_history` בגרסה 2: אינדקס קיים משתדרג אוטומטית.
7. **לוגיקה טהורה בנפרד**: כללי השמות (`naming.py`) הם פונקציות בלי גישה לדיסק, ולכן קל לבדוק אותן בטסטים.

---

## מבנה התיקיות

```
screenshot-search-mcp/
├── pyproject.toml              הגדרות הפרויקט, תלויות ופקודת ההרצה
├── README.md                   באנגלית
├── README.he.md                בעברית
├── DECISIONS.md                יומן החלטות (אנגלית)
├── DECISIONS.he.md             יומן החלטות (עברית)
├── src/screenshot_search/
│   ├── __main__.py             נקודת הכניסה: python -m screenshot_search
│   ├── config.py               הגדרות ממשתני סביבה, עם ברירות מחדל
│   ├── container.py            חיבור כל הרכיבים (Composition Root)
│   ├── domain/
│   │   ├── exceptions.py       מחלקת שגיאה בסיסית אחת, ומחלקה לכל סוג תקלה
│   │   └── models.py           ImageFile, SearchHit, ScanReport, IndexStats
│   ├── ocr/
│   │   ├── base.py             הממשק TextExtractor
│   │   ├── preprocessing.py    הכנת התמונה: גווני אפור, הגדלה, היפוך מצב כהה
│   │   └── tesseract.py        המימוש עם Tesseract
│   ├── storage/
│   │   ├── schema.py           טבלאות, אינדקס FTS5 ומיגרציות
│   │   └── repository.py       כל השאילתות
│   ├── services/
│   │   ├── file_scanner.py     מציאת קובצי תמונה בתיקיות
│   │   ├── indexing_service.py סנכרון האינדקס מול הדיסק
│   │   ├── naming.py           כללי שמות קבצים (פונקציות טהורות)
│   │   ├── rename_service.py   הצעת שמות, שינוי וביטול
│   │   └── search_service.py   חיפוש, טקסט מלא, תמונה
│   └── server/
│       ├── app.py              הגדרת תשעת כלי ה-MCP
│       └── formatting.py       עיצוב התשובות ל-Claude
└── tests/
    ├── conftest.py             FakeExtractor ו-fixtures משותפים
    ├── unit/                   טסטים מהירים, בלי Tesseract
    └── integration/            OCR אמיתי על תמונות שנוצרות בטסט
```

---

## התקנה (Windows)

**1. התקנת Tesseract** (המנוע שקורא טקסט מתמונות)
הורידי את ההתקנה מ-[UB-Mannheim/tesseract](https://github.com/UB-Mannheim/tesseract/wiki). במהלך ההתקנה, תחת *Additional language data*, סמני **Hebrew**.
ההתקנה נכנסת ל-`C:\Program Files\Tesseract-OCR\`, והשרת מוצא אותה שם לבד.

**2. התקנת הפרויקט**
```bash
cd screenshot-search-mcp
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

**3. הרצת הטסטים**
```bash
python -m pytest -v
```

**4. חיבור ל-Claude Desktop**
פתחי את `%APPDATA%\Claude\claude_desktop_config.json` והוסיפי (לשנות את הנתיבים לשלך):

```json
{
  "mcpServers": {
    "screenshot-search": {
      "command": "C:\\path\\to\\screenshot-search-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "screenshot_search"],
      "env": {
        "SCREENSHOT_DIRS": "C:\\Users\\YOU\\Pictures\\Screenshots"
      }
    }
  }
}
```

אחרי זה צריך לסגור את Claude Desktop לגמרי ולפתוח מחדש.

**5. לנסות!**
> "תסרוק את צילומי המסך שלי ותמצא את זה עם מספר ההזמנה"
>
> "תציע שמות חדשים לצילומי המסך לפי מה שכתוב בהם"

---

## הגדרות (משתני סביבה, כולן אופציונליות)

| משתנה | ברירת מחדל | הסבר |
|---|---|---|
| `SCREENSHOT_DIRS` | `Pictures\Screenshots` ו-OneDrive | כמה תיקיות מופרדות ב-`;` |
| `SCREENSHOT_DB` | `~/.screenshot_search/index.db` | מיקום קובץ האינדקס |
| `OCR_LANGS` | `heb+eng` | שפות ל-Tesseract |
| `TESSERACT_CMD` | זיהוי אוטומטי | נתיב מלא ל-`tesseract.exe` |
| `MAX_NEW_PER_SCAN` | `300` | כמה תמונות חדשות לכל היותר בקריאה אחת |
| `SCAN_SECONDS` | `40` | כמה זמן קריאת סריקה אחת רצה לפני שהיא מחזירה תשובה |
| `OCR_WORKERS` | מספר הליבות פחות 1 (עד 4) | כמה תמונות נקראות במקביל |

---

## רעיונות להרחבה

- **חיפוש לפי משמעות**: הוספת embeddings, כדי ש"הקבלה על המקרר" ימצא גם "חשבונית מקרר". זה מימוש נוסף לשכבת `storage/` בלבד.
- **מנוע OCR נוסף**: מחלקה חדשה שמממשת `TextExtractor` (למשל EasyOCR) ושינוי שורה אחת ב-`container.py`.
- **מעקב אוטומטי**: הספרייה `watchdog` יכולה לאנדקס צילום מסך ברגע שהוא נשמר.
