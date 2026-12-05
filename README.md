# Español del día: New York Edition

This is a small project I built to help with learning a new language. It gives you a new lesson every day,
using conversation to teach you the language in the context of how it is actually used, as well as key
cultural elements that are important shared context between people who speak the language. You practise
both reading and listening, with the English translation close by to keep you moving through the lesson,
which keeps the cognitive load manageable for everyday use. You can click on any word or highlight any
phrase to see its meaning and any context you need.

This edition is for an intermediate learner who has just moved to New York. It teaches the Spanish you'll
hear around the city, and the people and cultures behind it: Puerto Rican and Nuyorican, Dominican, Mexican,
Ecuadorian, Colombian, Central American, Venezuelan and more, plus the Spanglish everyone uses.

**How it works, briefly:** each morning a background job on your Mac asks Claude to write the day's
lesson as structured data, built around the words you've marked as unknown and the level you've been
reading at. A local, open-source voice model reads every line aloud, and the lesson opens as a small web
page on your own computer. Your words and progress stay on your Mac.

It's the New York edition of [Español del día](https://github.com/laurenball/spanish-lessons), which teaches
Buenos Aires Spanish. There's also a [Miami edition](https://github.com/laurenball/spanish-lessons-miami) for
beginners. I've also built [Chinese lessons](https://github.com/laurenball/chinese-lessons) for a
beginner learning Mandarin, and [Português do dia](https://github.com/laurenball/portugues-lecciones) for a Spanish
speaker learning Brazilian Portuguese.

---

## Install it

You need a Mac and a Claude subscription (Pro or Max). The lessons are written by Claude through Claude Code,
Anthropic's app for using Claude on your computer, so they run on the subscription you already have, with
nothing extra to pay. Each lesson uses a little of your plan's usage.

It takes about 10 minutes. Step 2 sets up Claude Code; the installer in step 3 does everything else, and asks
before installing anything.

1. Open **Terminal** (⌘ Space, then type *Terminal*).
2. Install Claude Code and log in. Skip this step if you already use Claude Code.
   - Paste this and press Return:

     ```
     curl -fsSL https://claude.ai/install.sh | bash
     ```

   - Then start Claude Code:

     ```
     ~/.local/bin/claude
     ```

     Follow its steps to log in with your Claude account. When you reach the chat prompt, type `/exit` and
     press Return.
3. Install the app. Paste this and press Return:

   ```
   curl -fsSL https://raw.githubusercontent.com/laurenball/spanish-lessons-nyc/main/get.sh | bash
   ```

4. Answer the installer's questions. Depending on what's already on your Mac, it may:
   - install Homebrew, the standard tool for installing software on a Mac. It asks for your Mac password, so
     you need to be an administrator on the Mac. The password isn't shown as you type it.
   - offer to download Kokoro (about 1.5 GB), a free, open-source voice model that runs on your Mac. It sounds
     more natural than the Mac's built-in voices, though it still isn't perfect. It's recommended; if you skip
     it, the app uses the Mac's voices, and you can add Kokoro later by running the installer again.
5. Your lesson page opens at **http://localhost:8646**. Bookmark it. The first lesson takes a minute or two
   to write.

From then on, a reminder offers each day's lesson at 7:00, or when you next use your Mac if it was off or asleep. You
can also just open the bookmark.

**Good to know**

- The app is installed in a folder called `spanish-lessons-nyc` in your home folder. Your words, progress and lessons
  are kept there, on your Mac.
- To update to the latest version, or to retry if something went wrong, run the line from step 3 again. Your
  progress is kept.
- To uninstall, run `~/spanish-lessons-nyc/uninstall.sh`, which stops the reminders and the lesson page. You can then
  delete the folder. The Kokoro voice model is stored separately, in `~/.cache/huggingface`.

---

## A lesson

### The morning reminder

The reminder appears at 7:00 if your Mac is on. If it's off or asleep then, the reminder appears within
half an hour of you starting to use it, at any time until 22:00. It asks whether you want to open the lesson
now (**¡Dale!**), later (**Más tarde**, it asks again in two hours) or not today (**Hoy no**). Once you've
opened the day's lesson, it stops asking.

If you didn't open the last lesson, no new one is written the next day: the reminder offers that
lesson again, so you never fall behind with a pile of unread lessons.

<img src="docs/screenshots/reminder.png" width="420" alt="The morning reminder: Español del día: Nueva York, ¡Buenos días! Today's conversation is ready: «Las sobras del pavochón». ¿Dale? with buttons Hoy no, Más tarde and ¡Dale!">

### The conversation

Each lesson is a short scene from an ongoing story. Sam has just moved from Chicago to Bushwick, Brooklyn.
He studied Spanish years ago and gets by, like you, but he's rusty and the slang goes right past him; the
others talk to him naturally, and tease and correct him now and then. Nelson, who runs the bodega on Sam's
corner (with its cat, Chichí), is Dominican and talks fast. Doña Carmen, the downstairs neighbour, came from
Ponce in 1968 and has seen Bushwick change around her. Lupe, Sam's coworker, grew up in Sunset Park in a
family from Puebla and has decided to show him the real city. Her friend Gabo, an Ecuadorian-American history
teacher from Corona, Queens, keeps turning up. Now and then others drop in: Don Tito at his casita in the
Bronx, Fermín the super, Valentina selling arepas by the subway. The story carries on from day to day, with
scenes from everyday life in New York.

<img src="docs/screenshots/lesson.png" width="720" alt="The top of a lesson: date, level B1, the title Las sobras del pavochón, the scene in Spanish and English, buttons, and the first lines between Nelson and Sam, labelled dominicano and neutral">


- 🔊 Every line can be played aloud, or the whole conversation at once, each character in their own voice.
- Tap **EN** on a line for its translation, or **English** to show them all.
- Each line says where its Spanish comes from (dominicano, puertorriqueño, spanglish…). Local words have a dotted
  underline, and **Neutral** shows the standard Spanish, so you can see *¿Klk?* and *¿Qué tal?* side by side.

### Tap a word or select a phrase

Click any word you don't know and it's highlighted and explained in the context of that sentence, with who
says it (Dominican, Puerto Rican, Spanglish…) and the standard word if it's a local one. Select several words to
ask about a whole phrase. Everything you mark is saved, and comes back in later lessons until you mark it as
learned.

<img src="docs/screenshots/word.png" width="640" alt="'manito' marked in Nelson's line, with a popup: dominicano, bro, buddy, from 'hermanito', standard amigo">



### Jerga del día

One slang word from the dialogue: what it means, who uses it, where it came from, another example, and how
informal it is, so you know when you can use it.

<img src="docs/screenshots/jerga.png" width="720" alt="Jerga del día: '¿Klk?', informal, used by Dominicans and now much of Latino New York, with its origin, an example and when it's fine to use">



### Cultura

A few sentences on the culture behind the scene, from bodegas and casitas to ecuavóley in Flushing Meadows,
coquito, the parades and Three Kings Day in El Barrio, moving between New York's communities, with a phrase
to try.

<img src="docs/screenshots/cultura.png" width="720" alt="Cultura: Thanksgiving con pernil, about pavochón, pernil and arroz con gandules on Puerto Rican and Dominican tables in New York">



### Grammar and questions

A short grammar note about a structure from the conversation (the subjunctive, por and para, past tenses…),
and three questions to check you followed it, including what people meant and not just what they said.

<img src="docs/screenshots/grammar-questions.png" width="720" alt="A grammar note on the preterite and imperfect for telling what happened, followed by three comprehension questions">



### Writing

A short writing task tied to the story, a few sentences replying to one of the characters or saying what you
think. It's corrected with short explanations of each change, including things that are right but don't sound
natural, and shows how a friend in New York would say the same thing.

<img src="docs/screenshots/writing.png" width="720" alt="A writing task: tell Nelson in 3-5 sentences how your Thanksgiving went, with word hints">



### Your words, and the level

*Mis palabras* lists everything you've marked, with the sentence you found it in, and exports to Anki.
Words you're practising are worked back into new lessons after 1, 2, 4, 7, 14 and 30 days.

Levels run from A2+ to C1, starting at B1. At the end of each lesson you can rate it: 😓 too hard, 👍 just right or 😴 too
easy. In the first few weeks your ratings quickly find the right level. After that it moves up slowly, over
months, once your ratings, marked words, answers and writing all show you're ready, and steps back down if
lessons get too hard. The current level is shown next to the date.

<img src="docs/screenshots/finish.png" width="720" alt="The end of a lesson: words marked, questions, writing, the too hard / just right / too easy rating, and buttons for Terminé and Otra conversación">



**☕ Otra conversación** writes another lesson whenever you want one.


---

## How it works

```mermaid
flowchart LR
  J["launchd, every 30 min<br/>check.py"] -->|"morning, no lesson yet"| G["core.generate()"]
  G -->|"prompt: story so far, words due for review,<br/>level, what's been taught"| C["claude -p<br/>(no tools)"]
  C -->|"lesson as JSON"| G
  G -->|"each line"| T["tts/speak.py<br/>(Kokoro, local)"]
  T -->|"one WAV per line"| D[("data/<br/>SQLite + lessons + audio")]
  G --> D
  J -->|"reminder dialog"| U(("you"))
  U -->|"browser"| S["server.py<br/>localhost:8646"]
  S --> D
  S -->|"explain a word, check writing"| C
```

- **Lessons are structured data.** Claude returns one JSON object per lesson: the lines (with where each
  comes from, neutral rewrites and translations), a glossary, the slang of the day, a culture note, a grammar
  note, questions, a writing task and an updated story summary. The app records which slang, culture and
  grammar topics have been taught, so the next lesson picks new ones.
- **Spaced review from your clicks.** A marked word is due again after 1, 2, 4, 7, 14 and then 30 days,
  and is worked into a new scene each time, until you mark it learned.
- **A level that moves.** `LEVELS` in `app/core.py` is the ladder and `update_level()` the rules for moving
  along it; the last rating and the share of words marked recently also fine-tune each lesson.
- **A continuing story.** Each lesson rewrites a short running summary, which keeps the characters and plot
  consistent without sending old lessons back to Claude.
- **Small and local.** The app uses only the Python standard library and a single HTML page. Your words,
  progress, lessons and audio are in `data/` on your Mac. Only the lesson requests go to Claude.
- **Claude runs with no tools**, so it can only return text and can't read or change your files. It always
  uses the Claude subscription Claude Code is logged in with: the app removes any API key before calling it,
  so it never falls back to pay-per-use billing.
- **Audio is made with the lesson**, before it appears, so it's ready when you open it. Any line without
  audio falls back to the Mac's voice.

| File | What it does |
|---|---|
| `app/core.py` | The characters, setting and language rules (`LESSON_SYSTEM`), the lesson shape, review spacing, the level ladder, audio |
| `app/server.py` | The local web server: the lesson, marking words, explanations, writing feedback, audio files |
| `app/check.py` | The half-hourly background check: writes the morning lesson and shows the reminder |
| `app/static/index.html` | The whole page, in one file |
| `tts/speak.py` | Turns lines into audio with Kokoro |
| `get.sh` | The one-line install: downloads or updates the app, then runs `setup.sh` |
| `setup.sh`, `install.sh`, `uninstall.sh` | Setup, and turning the background jobs on and off |

Tests: `python3 -m unittest discover -s tests -v`

## Settings

Create `config.json` in the app's folder to change anything (see `config.example.json`), then run the
installer again (`~/spanish-lessons-nyc/setup.sh`):

```json
{ "morning_hour": 7, "quiet_hour": 22, "snooze_minutes": 120, "start_level": "B1", "voice": "kokoro" }
```

- `morning_hour` / `quiet_hour`: when reminders may appear. `snooze_minutes`: how long **Más tarde** waits.
- `start_level`: where the level starts, e.g. `"A2+"` if B1 feels like too much, or `"B2"` if you're further along.
- `voice`: `"kokoro"` (the Kokoro voices), `"mac"` (the Mac's own voices) or `"none"`.

## Licence

MIT. Kokoro is Apache 2.0.
