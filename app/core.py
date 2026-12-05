"""Shared logic: config, database, calling Claude, generating lessons (Spanish as it is spoken in New York, intermediate)."""
import datetime as dt
import json
import os
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LESSONS = DATA / "lessons"
DB_PATH = DATA / "nyc.db"
CONFIG_PATH = ROOT / "config.json"
LOCK = DATA / "generating.lock"
AUDIO = DATA / "audio"
TTS = ROOT / "tts"  # local Kokoro install, see tts/setup.sh
for _other in ("spanish-lessons", "spanish-lessons-miami", "miami-spanish-lessons"):
    if not (TTS / ".venv").exists() and (ROOT.parent / _other / "tts" / ".venv").exists():
        TTS = ROOT.parent / _other / "tts"  # share another Spanish edition's Kokoro install if it's next door

DEFAULT_CONFIG = {
    "port": 8646,
    "morning_hour": 7,          # first reminder from this hour
    "quiet_hour": 22,           # no reminders after this hour
    "snooze_minutes": 120,       # reminder repeats at most every 2 hours
    "start_level": "B1",         # where the level ladder starts; it then moves by itself (see LEVELS)
    "claude_path": shutil.which("claude") or next(
        (p for p in (str(Path.home() / ".local/bin/claude"), "/opt/homebrew/bin/claude", "/usr/local/bin/claude")
         if Path(p).exists()), "claude"),
    # Voice for whole lines: "kokoro" (local open-source model, needs tts/setup.sh), "mac" (the browser's
    # built-in voices, no setup) or "none". Single words always use the browser's voice.
    "voice": "kokoro",
    "kokoro_lang": "e",
    "kokoro_voices": {"Sam": ["em_alex", 0.95], "Nelson": ["em_santa", 0.95], "Carmen": ["ef_dora", 0.9], "Lupe": ["ef_dora", 1.05], "Gab": ["em_santa", 1.05], "Tito": ["em_santa", 0.85]},   # speaker name contains key -> [voice, speed]
    "kokoro_default": ["ef_dora", 0.95],
    "lesson_model": "",         # "" = your default Claude model
    "quick_model": "haiku",     # used for click-to-explain (fast)
}


def config():
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        cfg.update(json.loads(CONFIG_PATH.read_text()))
    return cfg


def today():
    return dt.date.today().isoformat()


def now_iso():
    return dt.datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- database

SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
  date TEXT PRIMARY KEY,
  title TEXT,
  word_count INTEGER,
  created_at TEXT,
  opened_at TEXT,
  completed_at TEXT,
  quiz_score TEXT
);
CREATE TABLE IF NOT EXISTS words (
  id INTEGER PRIMARY KEY,
  term TEXT NOT NULL,
  norm TEXT NOT NULL UNIQUE,
  kind TEXT DEFAULT 'word',          -- word | phrase
  meaning TEXT,
  register TEXT,                     -- neutral | coloquial | spanglish | dominicano | puertorriqueño | …
  note TEXT,
  context TEXT,
  first_date TEXT,
  last_marked TEXT,
  times_marked INTEGER DEFAULT 1,
  times_reused INTEGER DEFAULT 0,
  last_reused TEXT,
  known INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS marks (
  date TEXT, norm TEXT, PRIMARY KEY (date, norm)
);
CREATE TABLE IF NOT EXISTS taught (
  term TEXT, kind TEXT, date TEXT, PRIMARY KEY (term, kind)
);
CREATE TABLE IF NOT EXISTS writing (
  date TEXT PRIMARY KEY, prompt TEXT, answer TEXT, feedback TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS explain_cache (
  key TEXT PRIMARY KEY, value TEXT
);
CREATE TABLE IF NOT EXISTS state (
  key TEXT PRIMARY KEY, value TEXT
);
"""


def db():
    DATA.mkdir(exist_ok=True)
    LESSONS.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    if "feel" not in [r[1] for r in con.execute("PRAGMA table_info(lessons)")]:
        con.execute("ALTER TABLE lessons ADD COLUMN feel TEXT")  # too hard / just right / too easy
    return con


def get_state(con, key, default=None):
    row = con.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_state(con, key, value):
    con.execute("INSERT OR REPLACE INTO state(key,value) VALUES(?,?)", (key, value))
    con.commit()


def norm(term):
    t = term.strip().lower()
    t = re.sub(r"^[¿¡\"'“”«»(\[]+|[?!.,;:\"'“”«»)\]…]+$", "", t)
    return re.sub(r"\s+", " ", t)


# ---------------------------------------------------------------- claude

def ask_claude(prompt, system, model=""):
    """Run `claude -p` with no tools and return the parsed JSON it produces."""
    cfg = config()
    cmd = [cfg["claude_path"], "-p", "--tools", "", "--no-session-persistence",
           "--strict-mcp-config", "--output-format", "text",
           "--system-prompt", system]
    if model:
        cmd += ["--model", model]
    env = dict(os.environ)
    # Always use the Claude subscription Claude Code is logged in with, never pay-per-use API billing.
    for key in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        env.pop(key, None)
    env["PATH"] = f"{Path(cfg['claude_path']).parent}:/opt/homebrew/bin:/usr/bin:/bin:" + env.get("PATH", "")
    out = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                         timeout=600, cwd=str(DATA), env=env)
    if out.returncode != 0:
        raise RuntimeError(f"claude failed: {out.stderr.strip() or out.stdout.strip()}")
    return extract_json(out.stdout)


def extract_json(text):
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    start = min([i for i in (text.find("{"), text.find("[")) if i != -1], default=0)
    return json.loads(text[start:])


# ---------------------------------------------------------------- lessons

LESSON_SYSTEM = """You write daily Spanish lessons for one adult INTERMEDIATE learner whose native language is English and who has just moved to New York City. You output ONLY a JSON object, no prose, no code fences.

New York Spanish is a meeting place: Puerto Ricans and Nuyoricans, Dominicans, Mexicans, Ecuadorians, Colombians, Salvadorans, Hondurans, Venezuelans, Peruvians and more, across all five boroughs, and most people code-switch with English. The learner should come to know the people and cultures they will actually meet: how each community talks, eats, celebrates, argues and jokes, not just "Spanish".

The ongoing story (keep continuity, it's a slow-burn slice-of-life series):
- Sam (31): moved to Bushwick, Brooklyn from Chicago a few weeks ago for a job at a nonprofit in Downtown Brooklyn. Studied Spanish in college and spent a semester in Mexico City, so he gets by: he can hold a conversation but is rusty, mixes up tenses, misses slang and sometimes reaches for a Mexican word where a Caribbean one is expected. The others speak naturally to him, now and then correcting or teasing. Warm, curious, a good listener, a bit of a homebody who is trying to say yes to more. Sam is gay. Never announce or explain this and never make it a lesson topic; let it come out naturally through the story, the way it would in real life. In the first few episodes he mentions in passing that a long relationship ended in Chicago ("mi ex", gender unclear at first); within the first couple of weeks it becomes clear his ex was a man (Daniel, still in Chicago), e.g. when Doña Carmen tries to set him up with her granddaughter and he kindly says he's more into "muchachos", or when he talks about a date. People react the way real New Yorkers mostly would: unbothered, warm, curious, sometimes a generational fumble that gets smoothed over. Over time, a slow-burn romance with Gabo grows; keep it sweet, light and believable, never the only plotline.
- Nelson (50s): Dominican from Santiago, owns the bodega on Sam's corner in Bushwick, with a bodega cat called Chichí. Loud, generous, opinionated about baseball (Mets over Yankees, Dominican players above all), bachata and dembow on the radio. Says "¿klk?" (¿qué lo que?), "vaina", "un chin", "tíguere", "jevi", "dímelo", "manito", "ta to".
- Doña Carmen (70s): Puerto Rican, came to Brooklyn from Ponce in 1968 and worked for years in a garment factory, Sam's downstairs neighbour. Has seen Bushwick change and has feelings about rents and newcomers, but adopts Sam anyway. Makes coquito and pasteles at Christmas, plays her late husband's salsa records. Says "nene", "bendito", "chavos", "wepa", "¡ay, Virgen!", "mano", mixes in English ("el rufo", "el super", "la factoría").
- Lupe (Guadalupe, 29): Mexican-American, family from Puebla, grew up in Sunset Park, Sam's coworker and first real friend in the city. Sharp, funny, ambitious, a little bossy. Says "güey", "neta", "chido", "no manches", "órale", "ahorita", "qué padre".
- Gabo (Gabriel, 33): Ecuadorian-American from Corona, Queens, Lupe's friend from college, teaches history at a public high school. Plays ecuavóley in Flushing Meadows on Sundays, knows every food cart on Roosevelt Avenue, close to his mother and his big family. Easygoing, a bit shy at first, dry humour. Says "ñaño", "chuta", "de ley", "achachay", "bacán", "chévere", "mijo".
- Side characters, now and then: Don Tito (Puerto Rican, 70s, plays bomba and dominó at a casita in the South Bronx); Fermín (Dominican super of Sam's building, heat and radiators); Wilmer (Honduran delivery worker on an e-bike, "catracho", "cipote", "pisto"); Valentina (Venezuelan, arrived recently, sells arepas near the Myrtle-Wyckoff station, "chamo", "chévere", "burda", working on her papers); Gabo's mother, Doña Rosa, and his sisters.
Make scenes about real New York life: the bodega and its cat, a chopped cheese or a café con leche to go, the L, J and M trains and the 7 to Queens, OMNY and delays, the super and the radiators, the laundromat, rent and roommates and brokers' fees, alternate-side parking, Roosevelt Avenue food carts and Jackson Heights, ecuavóley in Flushing Meadows, casitas in the Bronx, Washington Heights and the Dominican Day Parade, the Puerto Rican Day Parade, Three Kings Day in El Barrio, Queens Pride in Jackson Heights and the Pride March, piraguas in summer, salsa and bachata nights, coquito and Noche Buena, the Mets and the Yankees, the clinic, the DMV, the library, block parties. Let scenes follow the real season and calendar of today's date.

Language rules:
- Intermediate: natural spoken Spanish at a natural pace, with past tenses, plans, opinions, stories and arguments. Don't simplify much below the level you're given. Introduce 6-10 genuinely new useful words or expressions per lesson and use them more than once. Natural and lively, not a textbook.
- The core of each line should be widely understood Latin American Spanish with "tú" and "ustedes" (Doña Carmen uses "usted" with people she doesn't know well; Sam sometimes slips between tú and usted). Each character keeps their own accent and words: two to four regional words or expressions per scene, always glossed with their country.
- New York Spanglish is real and useful ("el super", "el rufo", "la bodega", "parquear", "el lonche", "chequear", "el bildin", "la factoría", "janguear", whole phrases switching into English): use it where people really would, gloss it and give the standard word.
- For EVERY line with regional words or Spanglish, give a "neutral" rewrite (standard Latin American Spanish). For neutral lines set "neutral" to null.
- Write words with standard spelling (don't spell dropped "s" or "r/l" sounds); mention pronunciation in notes only.
- Accents and punctuation must be correct (¿ ¡ á é í ó ú ñ ü)."""

LESSON_SHAPE = """{
  "title": "short Spanish title",
  "scene": "1-2 short, simple sentences setting the scene in Spanish",
  "scene_en": "English translation of scene",
  "lines": [
    {"speaker": "Nelson", "variety": "neutral|puertorriqueño|dominicano|mexicano|ecuatoriano|hondureño|venezolano|spanglish|… (the line's strongest flavour)", "text": "...", "neutral": "neutral rewrite or null", "en": "natural English translation"}
  ],
  "glossary": [
    {"term": "exact word or multi-word expression as it appears in the text", "meaning": "English meaning in this context", "register": "neutral|coloquial|spanglish|puertorriqueño|dominicano|mexicano|ecuatoriano|… (country adjective for regional words)", "note": "short usage note for an intermediate learner, optional (infinitive, gender, the standard word for a regional or Spanglish one)"}
  ],
  "jerga_del_dia": [
    {"term": "...", "from": "who says it (e.g. Dominicans, Puerto Ricans, all of New York)", "meaning": "...", "origin": "where it comes from, in one or two sentences", "example": "another natural example sentence", "example_en": "natural English translation of the example", "rudeness": "neutral|informal|vulgar — plus a short note on when it's ok"}
  ],
  "cultura": {"title": "short title", "body": "3-5 sentences in English about the culture behind today's scene: which community, where the custom or food or habit comes from, and what to know or do when you meet it in New York. Include one useful Spanish phrase with its meaning."},
  "grammar_note": {"title": "...", "body": "short, clear English explanation for an intermediate learner with Spanish examples (a structure seen in the text: tenses, subjunctive, pronouns, ser/estar, por/para, register...)"},
  "questions": [
    {"q": "comprehension question in English (can ask about implied meaning, tone or why someone said something)", "options": ["a", "b", "c"], "answer": 0, "explain": "short English explanation"}
  ],
  "writing": {"prompt": "a short task in English: write 3-5 sentences in Spanish, tied to the story, e.g. reply to a character, give an opinion, tell what happened", "hint": "a few useful words or structures, in Spanish with English"},
  "review_words_used": ["review words you actually worked in"],
  "story_summary": "updated running summary of the whole series so far, max 120 words, English"
}"""


def review_candidates(con, n=6):
    """Marked words not yet known — least recently reused first, with simple spacing."""
    rows = con.execute(
        """SELECT term, meaning, times_reused, last_reused FROM words
           WHERE known=0 ORDER BY COALESCE(last_reused,'') ASC, times_marked DESC"""
    ).fetchall()
    out = []
    t = dt.date.today()
    for r in rows:
        gap = [1, 2, 4, 7, 14, 30][min(r["times_reused"], 5)]
        if r["last_reused"] and (t - dt.date.fromisoformat(r["last_reused"])).days < gap:
            continue
        out.append(r)
        if len(out) >= n:
            break
    return out


def unknown_rate(con, days=7):
    rows = con.execute(
        """SELECT l.date, l.word_count, COUNT(m.norm) AS marked FROM lessons l
           LEFT JOIN marks m ON m.date=l.date WHERE l.opened_at IS NOT NULL
           GROUP BY l.date ORDER BY l.created_at DESC LIMIT ?""", (days * 2,)).fetchall()
    words = sum(r["word_count"] or 0 for r in rows)
    if not words:
        return None
    return sum(r["marked"] for r in rows) / words


# The level moves by itself, and deliberately slowly: a lesson that's too hard is worse than one a bit too easy.
# The share of words marked only shows whether lessons fit the current level (they're written to fit it),
# not that the level is mastered, so on its own it never moves the level up. The clearest signal is the
# rating at the end of each lesson: too hard / just right / too easy.
#
# First CALIBRATION_DAYS of using the app, to find the right starting point quickly:
#   up:   2 of the last 3 lessons at this level rated "too easy", none "too hard"
#   down: the last lesson rated "too hard", or over DOWN_ABOVE of words marked in the last 2
# After that (a step is months of work):
#   up:   ALL of: at least the level's minimum days and UP_LESSONS worked lessons at this level; across the last
#         15: under UP_BELOW of words marked, quiz answers at least 85% right, no "too hard" rating, and
#         (if any writing was done) on average at most 1.5 corrections per answer
#   down: 2 of the last 5 lessons rated "too hard", or over DOWN_ABOVE of words marked across the last 5
# "Worked" lessons are ones finished, rated, or with a word marked; skimmed lessons don't count.
LEVELS = [  # (name, what it means for the writer, dialogue length in words, minimum days at this level before moving up)
    ("A2+", "lower intermediate (A2+): past tenses mixed, everyday topics, some common idioms, lines kept fairly short", 220, 60),
    ("B1", "intermediate (B1): natural pace, telling stories in the past, opinions and plans, common idioms and local words", 260, 75),
    ("B1+", "intermediate (B1+): subjunctive in common phrases, conditionals, more slang and code-switching, little simplification", 300, 90),
    ("B2", "upper intermediate (B2): natural speed and vocabulary, overlapping talk, jokes and indirect meaning, hardly any simplification", 340, 120),
    ("B2+", "upper intermediate (B2+): fully natural conversation, irony and wordplay, regional slang used freely", 380, 120),
    ("C1", "advanced (C1): native-like conversation with all its speed, idioms and cultural references", 420, 120),
]
UP_BELOW, DOWN_ABOVE = 0.06, 0.20
CALIBRATION_DAYS, UP_LESSONS = 21, 30


def current_level(con):
    start = next((i for i, l in enumerate(LEVELS) if l[0] == config()["start_level"]), 0)
    return int(get_state(con, "level", start))


def _days_since(iso):
    return (dt.date.today() - dt.date.fromisoformat(iso[:10])).days


def update_level(con):
    """Move at most one step up or down the ladder; see the rules above LEVELS."""
    idx = current_level(con)
    since = get_state(con, "level_since", "")
    rows = [r for r in con.execute(
        """SELECT l.created_at, l.word_count, l.completed_at, l.quiz_score, l.feel,
                  (SELECT COUNT(*) FROM marks m WHERE m.date=l.date) AS marked,
                  (SELECT feedback FROM writing w WHERE w.date=l.date) AS writing
           FROM lessons l WHERE l.opened_at IS NOT NULL AND l.created_at > ? ORDER BY l.created_at DESC""", (since,))
        if r["completed_at"] or r["marked"] or r["feel"]]
    feels = [r["feel"] for r in rows]

    def marked(rs):
        words = sum(r["word_count"] or 0 for r in rs)
        return sum(r["marked"] for r in rs) / words if words else 0

    def quiz(rs):
        scores = [tuple(map(int, r["quiz_score"].split("/"))) for r in rs if r["quiz_score"]]
        asked = sum(b for _, b in scores)
        return (sum(a for a, _ in scores) / asked if asked else None), len(scores)

    def corrections(rs):
        counts = []
        for r in rs:
            try:
                counts.append(len(json.loads(r["writing"]).get("notes", [])))
            except Exception:
                pass
        return sum(counts) / len(counts) if counts else 0

    first = con.execute("SELECT MIN(created_at) FROM lessons").fetchone()[0] or now_iso()
    new = idx
    if _days_since(first) < CALIBRATION_DAYS:
        if feels[:1] == ["hard"] or (len(rows) >= 2 and marked(rows[:2]) > DOWN_ABOVE):
            new = idx - 1
        elif feels[:3].count("easy") >= 2 and "hard" not in feels[:3]:
            new = idx + 1
    else:
        last15 = rows[:15]
        right, quizzes = quiz(last15)
        at_level = _days_since(since or (rows[-1]["created_at"] if rows else now_iso()))
        if feels[:5].count("hard") >= 2 or (len(rows) >= 5 and marked(rows[:5]) > DOWN_ABOVE):
            new = idx - 1
        elif (at_level >= LEVELS[idx][3] and len(rows) >= UP_LESSONS and marked(last15) < UP_BELOW
              and quizzes >= 5 and right >= 0.85 and "hard" not in feels[:15] and corrections(last15) <= 1.5):
            new = idx + 1
    new = max(0, min(len(LEVELS) - 1, new))
    if new != idx:
        set_state(con, "level", str(new))
        set_state(con, "level_since", now_iso())
    return new


def feel_note(con):
    """The learner's own rating of the last rated lesson, to fine-tune the next one."""
    row = con.execute("SELECT feel FROM lessons WHERE feel IS NOT NULL ORDER BY created_at DESC LIMIT 1").fetchone()
    return {"hard": " The learner said the last lesson was TOO HARD: make this one clearly easier, shorter lines, fewer new words.",
            "easy": " The learner said the last lesson was too easy: stretch a little more, but stay within this level."}.get(row["feel"] if row else "", "")


def build_lesson_prompt(con, lesson_id=None):
    extra = "" if not lesson_id or len(lesson_id) == 10 else " This is a bonus extra episode today: continue right where the last one left off (same day in the story) or jump a few hours later."
    level_name, level_desc, target_words = LEVELS[current_level(con)][:3]
    summary = get_state(con, "story_summary", "The series is just starting: Sam moved from Chicago to Bushwick, Brooklyn three weeks ago, after a long relationship ended, and started a job at a nonprofit in Downtown Brooklyn. He buys his coffee every morning at Nelson's bodega on the corner and is slowly winning over the bodega cat, Chichí. Doña Carmen lives downstairs and has started leaving him food. Lupe, his coworker, has decided to show him the real New York, and keeps mentioning her friend Gabo from Queens.")
    recent = [r["title"] for r in con.execute("SELECT title FROM lessons ORDER BY created_at DESC LIMIT 5")]
    jerga = [r["term"] for r in con.execute("SELECT term FROM taught WHERE kind='jerga' ORDER BY date DESC LIMIT 60")]
    cultura = [r["term"] for r in con.execute("SELECT term FROM taught WHERE kind='cultura' ORDER BY date DESC LIMIT 30")]
    grammar = [r["term"] for r in con.execute("SELECT term FROM taught WHERE kind='grammar' ORDER BY date DESC LIMIT 20")]
    review = review_candidates(con)
    rate = unknown_rate(con)
    writing = con.execute("SELECT feedback FROM writing ORDER BY date DESC LIMIT 3").fetchall()
    mistakes = []
    for w in writing:
        try:
            mistakes += [n.get("why", "") for n in json.loads(w["feedback"]).get("notes", [])][:3]
        except Exception:
            pass

    if rate is None:
        difficulty = "No data yet — be gentle, it's one of the first lessons."
    elif rate > 0.20:
        difficulty = f"Learner marked {rate:.0%} of words as unknown recently — make it EASIER: shorter lines, more repetition, fewer new words (target 10-15%)."
    elif rate < 0.08:
        difficulty = f"Learner marked only {rate:.0%} of words as unknown recently — make it slightly HARDER: a few more new words, slightly longer sentences."
    else:
        difficulty = f"Learner marked {rate:.0%} of words unknown recently — good level, keep it."

    difficulty += feel_note(con)
    return f"""Write today's lesson ({dt.date.today():%A %d %B %Y}).

Level: {level_desc}. Dialogue length: about {target_words} words total across {target_words // 15}-{target_words // 11} lines. One small scene.{extra}
Fine-tuning within this level: {difficulty}

Story so far: {summary}
Recent episode titles (don't repeat these scenes): {recent or 'none'}

Words the learner marked as unknown — weave these naturally into the dialogue as review (use as many as fit naturally, at least 3 if available):
{json.dumps([{'term': r['term'], 'meaning': r['meaning']} for r in review], ensure_ascii=False) if review else 'none yet'}

Slang already taught as "jerga del día" (pick ONE new one, it must appear in the dialogue; vary the community across days): {jerga or 'none yet'}
Culture notes already covered (pick a new topic, and rotate between communities): {cultura or 'none yet'}
Grammar notes already covered (pick a new topic): {grammar or 'none yet'}
Recent writing mistakes to gently target (optional): {mistakes or 'none yet'}

Glossary: include an entry for every word or expression an intermediate learner might not know (usually 12-25), especially idioms, less common verb forms, regional words and Spanglish; skip very basic words. Use the exact form as it appears in the text.
Questions: exactly 3 multiple-choice comprehension questions, in English.

Return JSON with exactly this shape:
{LESSON_SHAPE}"""


def lesson_path(date):
    return LESSONS / f"{date}.json"


def load_lesson(date):
    p = lesson_path(date)
    return json.loads(p.read_text()) if p.exists() else None


def count_words(lesson):
    return sum(len(re.findall(r"[^\W\d_]+", l["text"])) for l in lesson["lines"])


def generate(date=None, force=False):
    """Generate the lesson for `date` (default today). Returns the lesson dict."""
    date = date or today()
    if lesson_path(date).exists() and not force:
        return load_lesson(date)
    if LOCK.exists() and (dt.datetime.now().timestamp() - LOCK.stat().st_mtime) < 900:
        return None  # someone else is generating
    DATA.mkdir(exist_ok=True)
    LOCK.write_text(now_iso())
    try:
        con = db()
        lesson = None
        for attempt in range(2):
            try:
                level = LEVELS[update_level(con)][0]
                lesson = ask_claude(build_lesson_prompt(con, date), LESSON_SYSTEM, config()["lesson_model"])
                assert lesson.get("lines") and lesson.get("glossary")
                break
            except Exception as e:
                last = e
        if lesson is None:
            raise RuntimeError(f"lesson generation failed: {last}")
        lesson["date"] = date
        lesson["level"] = level
        make_audio(lesson, date)  # before saving, so the lesson appears with its audio ready
        LESSONS.mkdir(exist_ok=True)
        lesson_path(date).write_text(json.dumps(lesson, ensure_ascii=False, indent=2))
        con.execute("INSERT OR REPLACE INTO lessons(date,title,word_count,created_at) VALUES(?,?,?,?)",
                    (date, lesson.get("title"), count_words(lesson), now_iso()))
        day = date[:10]
        for x in lesson.get("jerga_del_dia", []):
            con.execute("INSERT OR IGNORE INTO taught VALUES(?,?,?)", (x["term"], "jerga", date))
        if lesson.get("cultura"):
            con.execute("INSERT OR IGNORE INTO taught VALUES(?,?,?)", (lesson["cultura"]["title"], "cultura", date))
        if lesson.get("grammar_note"):
            con.execute("INSERT OR IGNORE INTO taught VALUES(?,?,?)", (lesson["grammar_note"]["title"], "grammar", date))
        for term in lesson.get("review_words_used", []):
            con.execute("UPDATE words SET times_reused=times_reused+1, last_reused=? WHERE norm=?", (day, norm(term)))
        if lesson.get("story_summary"):
            set_state(con, "story_summary", lesson["story_summary"])
        con.commit()
        return lesson
    finally:
        LOCK.unlink(missing_ok=True)


# ---------------------------------------------------------------- explain / writing

EXPLAIN_SYSTEM = """You are a concise Spanish tutor in New York for an English-speaking intermediate learner. You know how Puerto Ricans, Dominicans, Mexicans, Ecuadorians, Colombians, Central Americans, Venezuelans and other New York communities speak, and New York Spanglish. Output ONLY JSON, no code fences."""


def explain(term, context):
    key = norm(term) + "||" + context
    con = db()
    row = con.execute("SELECT value FROM explain_cache WHERE key=?", (key,)).fetchone()
    if row:
        return json.loads(row["value"])
    res = ask_claude(
        f"""Explain the Spanish word or phrase "{term}" as used in this sentence: "{context}"
Return JSON: {{"meaning": "English meaning in this context", "register": "neutral|coloquial|spanglish|puertorriqueño|dominicano|mexicano|ecuatoriano|… (country adjective if regional)", "base_form": "dictionary form / infinitive if different, else empty", "note": "one or two short sentences for an intermediate learner: grammar, nuance or register, or who says it and the standard word if it's regional or Spanglish"}}""",
        EXPLAIN_SYSTEM, config()["quick_model"])
    con.execute("INSERT OR REPLACE INTO explain_cache VALUES(?,?)", (key, json.dumps(res, ensure_ascii=False)))
    con.commit()
    return res


WRITING_SYSTEM = """You are a warm, honest Spanish tutor in New York for an English-speaking intermediate learner. Output ONLY JSON, no code fences."""


def check_writing(prompt, answer):
    return ask_claude(
        f"""Writing task given to the learner: "{prompt}"
Learner's answer: "{answer}"

Correct it kindly but properly: grammar, agreement, tenses and mood, word choice, and accents. Also point out where something is correct but sounds unnatural, and suggest what people would really say. Accept tú or usted as long as it's consistent. Keep each explanation short.
Return JSON: {{
 "corrected": "their text, corrected, changing as little as possible",
 "nyc": "how a friend in New York would naturally say the same thing (natural, maybe a local word or a bit of Spanglish)",
 "notes": [{{"original": "...", "fix": "...", "why": "short English explanation"}}],
 "praise": "one short encouraging sentence (in Spanish or English)"
}}
If there are no mistakes, return an empty notes list.""",
        WRITING_SYSTEM)


def current_lesson_id():
    """The lesson to offer now: today's if it exists; otherwise the last lesson if it hasn't been opened yet, so
    skipped days don't pile up unread lessons; otherwise today's, still to be written."""
    t = today()
    if lesson_path(t).exists():
        return t
    last = db().execute("SELECT date, opened_at FROM lessons ORDER BY created_at DESC LIMIT 1").fetchone()
    if last and not last["opened_at"] and lesson_path(last["date"]).exists():
        return last["date"]
    return t


def next_lesson_id():
    """Today's first lesson is YYYY-MM-DD; extras are YYYY-MM-DD-2, -3, ..."""
    t = today()
    if not lesson_path(t).exists():
        return t
    n = 2
    while lesson_path(f"{t}-{n}").exists():
        n += 1
    return f"{t}-{n}"


# ---------------------------------------------------------------- audio

def tts_text(line):
    return line["text"]


def make_audio(lesson, lesson_id):
    """With "voice": "kokoro", render each line to data/audio/<lesson id>/<n>.wav using tts/ (local).
    Failures are logged, never fatal: the page falls back to the Mac's voice for any line without a file."""
    cfg = config()
    py = TTS / ".venv" / "bin" / "python"
    if cfg["voice"] != "kokoro" or not py.exists():
        return
    request = {"voices": cfg["kokoro_voices"], "default": cfg["kokoro_default"],
               "lines": [{"speaker": l.get("speaker", ""), "text": tts_text(l)} for l in lesson["lines"]]}
    espeak = next((p for p in ("/opt/homebrew/lib/libespeak-ng.dylib", "/usr/local/lib/libespeak-ng.dylib")
                   if Path(p).exists()), "/opt/homebrew/lib/libespeak-ng.dylib")  # Apple Silicon / Intel Homebrew
    env = dict(os.environ, HF_HUB_OFFLINE="1", PHONEMIZER_ESPEAK_LIBRARY=espeak)
    env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + env.get("PATH", "")
    try:
        out = subprocess.run([str(py), str(TTS / "speak.py"), cfg["kokoro_lang"], str(AUDIO / lesson_id)],
                             input=json.dumps(request, ensure_ascii=False), capture_output=True, text=True,
                             timeout=600, env=env)
        if out.returncode != 0:
            print(f"audio failed for {lesson_id}: {out.stderr.strip()[-400:]}")
    except Exception as e:
        print(f"audio failed for {lesson_id}: {e}")


def audio_lines(lesson_id, n):
    return [(AUDIO / lesson_id / f"{i}.wav").exists() for i in range(n)]
