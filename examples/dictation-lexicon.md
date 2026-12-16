# Technical lexicon
<!-- Used when technical wording is on (`dictate tech on`): your everyday words become this
     project's technical terms. Copy to <project>/.claude/dictation-lexicon.md, or draft one
     from the code with `dictate lexicon scan`. Edit freely: it's plain Markdown, sent as is.
     `Backticked` names also become Whisper vocabulary hints. -->

## Stack
- Python 3.12 with FastAPI, PostgreSQL via SQLAlchemy, React front end

## Components
- the orders service (`services/orders/`, `OrderService`): creates and updates orders
- the job queue (`worker/queue.py`): background jobs run by the worker process

## Plain words → technical terms
- "the login thing", "signing in" → the auth flow (`auth/session.py`, `validateSession`)
- "the bit that sends emails" → the notification worker (`worker/notify.py`)
- "make it remember" → persist it (the `settings` table)

## Domain terms
- fulfilment: shipping an order once it's paid; "sending it out" means this
