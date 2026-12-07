# TextToSQL: design

Verified Text-to-SQL on the Chinook database. A language model proposes a SQL query;
our code does not trust it. It reads the query like a compiler (lexer, then parser),
accepts only what our grammar describes, and runs it on a read-only connection.

This file is the specification. A change of grammar, contract or decision starts here,
in a `spec:` commit, before the code.

---

## 1. Scope

### What works today (first step)
- `t2s/lexer.py`: `tokenize(text) -> list[Token]`, every token with its character position.
- `t2s/parser.py`: recursive descent, `parse(tokens) -> Select`, or an error with its position.
- `t2s/nodes.py`: the syntax tree (`Select`, `Comparison`) as dataclasses.
- `t2s/cli.py`: `python -m t2s.cli "SELECT ..."` prints the tokens and the tree, or `Refusé : <error>`.
- 107 tests (pytest), all unit tests, no file, no network.

### What the MVP adds (by 14 December)
- `t2s/db.py`: run on Chinook, read-only, only what the parser accepts.
- `t2s/cli.py`: two commands, `parse` (tokens and tree, as today) and `run` (rows or refusal).
- `ORDER BY` in the grammar.
- A CI that runs the tests on every pull request.

### Out of scope for now
JOIN, GROUP BY, HAVING, aggregates, the language model, the schema checker, the repair loop,
the French explanation, the benchmark, the web page. The target grammar (section 2.2) already
describes the SQL part of them.

### Rules that never change
- No existing SQL parser in the core. `sqlglot` may be used in tests only, as a judge.
- No query reaches the database without going through the parser.
- The database is always opened read-only.

---

## 2. Grammar

EBNF: `{ x }` = zero or more, `[ x ]` = optional, `"SELECT"` = the word itself.
Keywords are case-insensitive. Whitespace (space, tab, newline) separates tokens and is ignored.
Anything outside the grammar is refused: this is a whitelist.

### 2.1 Implemented subset (today)

```ebnf
select    = "SELECT" columns "FROM" name [ where ] [ limit ] ;
columns   = name { "," name } ;
where     = "WHERE" name operator value ;
operator  = "=" | "<" | ">" | "<=" | ">=" | "<>" ;
value     = number | string ;
limit     = "LIMIT" integer ;

name      = letter { letter | digit } ;          (* not a keyword *)
letter    = "a".."z" | "A".."Z" | "_" ;          (* ASCII only *)
integer   = digit { digit } ;
number    = integer [ "." integer ] ;            (* no sign, no exponent *)
string    = "'" { any character except "'" | "''" } "'" ;   (* '' is one quote *)
```

Note: the parser docstrings say `limit = "LIMIT" number`, but the parser requires an
**integer** (`LIMIT 3.5` is refused). The rule above is the true one.

### 2.2 Target subset (end of project)

Written now so that every addition is a known step. It covers the 12 reference queries
of session 7. One rule per precedence level (`OR` < `AND` < `NOT` < comparison), no left recursion,
and at each choice the next token is enough to decide.

```ebnf
select      = "SELECT" [ "DISTINCT" ] select_list "FROM" table_ref { join }
              [ where ] [ group_by ] [ having ] [ order_by ] [ limit ] ;
select_list = select_item { "," select_item } ;
select_item = expr [ [ "AS" ] name ] ;
table_ref   = name [ [ "AS" ] name ] ;
join        = [ "INNER" ] "JOIN" table_ref "ON" column_ref "=" column_ref ;
where       = "WHERE" condition ;
group_by    = "GROUP" "BY" column_ref { "," column_ref } ;
having      = "HAVING" condition ;
order_by    = "ORDER" "BY" order_item { "," order_item } ;
order_item  = expr [ "ASC" | "DESC" ] ;
limit       = "LIMIT" integer ;

condition   = and_cond { "OR" and_cond } ;
and_cond    = not_cond { "AND" not_cond } ;
not_cond    = [ "NOT" ] comparison ;
comparison  = "(" condition ")" | expr operator expr ;

expr        = aggregate | column_ref | literal ;
aggregate   = ( "COUNT" | "SUM" | "AVG" | "MIN" | "MAX" )
              "(" ( "*" | [ "DISTINCT" ] column_ref ) ")" ;
column_ref  = name [ "." name ] ;
literal     = number | string ;
```

Order of the additions: `ORDER BY` (MVP), then `AND`/`OR`/`NOT`, qualified names and aliases,
`JOIN`, aggregates with `GROUP BY` and `HAVING`, `DISTINCT`.

### 2.3 Examples (today's code, real output)

Accepted:

| Query | Tree |
|-------|------|
| `SELECT FirstName, LastName FROM Customer WHERE Country = 'France' LIMIT 3` | `Select(columns=['FirstName', 'LastName'], table='Customer', where=Comparison(column='Country', operator='=', value='France'), limit=3)` |
| `select a from t where x <= 3.14` | `Select(columns=['a'], table='t', where=Comparison(column='x', operator='<=', value=3.14), limit=None)` |
| `SELECT a FROM t WHERE name = 'l''été'` | `... value="l'été" ...` |

Refused, with the exact message:

| Query | Error |
|-------|-------|
| `SELECT #` | `ErreurLexicale: position 7 : caractère non supporté : '#'` |
| `SELECT FROM Customer` | `ParseError: token 1: expected a column or table name, got 'FROM'` |
| `SELECT a FROM t WHERE x != 3` | `ErreurLexicale: position 24 : '!=' n'est pas accepté, utiliser '<>'` |
| `DELETE FROM Customer` | `ParseError: token 0: expected SELECT, got 'DELETE'` |
| `SELECT FirstName FROM Customer;` | `ErreurLexicale: position 30 : caractère non supporté : ';'` |
| `SELECT a FROM t LIMIT 3.5` | `ParseError: token 5: expected an integer after LIMIT, got '3.5'` |
| `SELECT a FROM t ORDER BY a` | `ParseError: token 4: expected end of query, got 'ORDER'` (until ORDER BY is added) |
| `SELECT a FROM t WHERE x = 1 AND y = 2` | `ParseError: token 8: expected end of query, got 'AND'` |

---

## 3. Contracts

### 3.1 Tokens

`Token(type: str, value: str, pos: int)`, a frozen dataclass. `pos` is the index of the
first character in the text. The last token is always `EOF`; the parser relies on it and
never reads past it.

| Type | Matches | `value` |
|------|---------|---------|
| `SELECT`, `FROM`, `WHERE`, `LIMIT` | keywords, any case | the text as written |
| `IDENT` | table or column name | the name |
| `NOMBRE` | `12`, `3.14` | the digits (converted by the parser) |
| `CHAINE` | `'France'` | the content, without quotes, `''` already replaced by `'` |
| `OP` | `=` `<` `>` `<=` `>=` `<>` | the operator |
| `VIRGULE` | `,` | `,` |
| `EOF` | end of text | `""` |

### 3.2 The tree

```python
Select(columns: list[str], table: str, where: Comparison | None, limit: int | None)
Comparison(column: str, operator: str, value: int | float | str)
```

Only the parser reads the SQL text. Everything after it (execution, checker, explanation)
reads the tree.

### 3.3 Errors

`parse(tokenize(text))` returns a `Select`, or raises one of two documented errors.
Nothing else.

| Error | Raised by | Fields | Message format |
|-------|-----------|--------|----------------|
| `ErreurLexicale` | lexer | `message`, `pos` | `position {pos} : {message}` |
| `ParseError` | parser | `message`, `index` (token number), `pos` (character) | `token {index}: expected ..., got '...'` (or `got end of query`) |

The messages are a **contract**: the repair loop will send them to the model so that it
knows where it went wrong. That is why 21 parser tests compare them word for word; changing
a message means changing these tests on purpose.

Known violation (bug, see section 9): a number of more than 4300 digits raises a `ValueError`
from `int()`.

---

## 4. MVP flow

```
argv ──cli.py──> str ──tokenize──> list[Token] ──parse──> Select ──db.run──> list[tuple] ──cli.py──> screen
                          │                         │                  │
                   ErreurLexicale              ParseError     sqlite3.OperationalError
                   (refused, position)     (refused, position)    (write attempt: 2nd barrier)
```

| Step | Module | Receives | Returns | Status |
|------|--------|----------|---------|--------|
| read the query, print | `cli.py` | argv | text on screen | done for `parse`; `run` to write (MVP) |
| split | `lexer.py` · `tokenize` | `str` | `list[Token]` | done |
| analyse | `parser.py` · `parse` | `list[Token]` | `Select` | done |
| one entry point | `parse_sql(text)` | `str` | `Select` | to write (MVP) |
| run read-only | `db.py` · `run` | path, `str` (accepted SQL) | `list[tuple]` | to write (MVP) |
| generate SQL | `llm.py` | question + schema | `str` | after the MVP |
| check tables and columns | `checker.py` | `Select` + schema | list of problems | after the MVP |
| chain and repair | `pipeline.py` | question, `llm`, db path | refusal or rows | after the MVP |

---

## 5. Modules and dependencies

One module per reason to change. Arrows point to what a module imports.

```
cli.py ───────> pipeline.py (later) ──> llm.py (Protocol), checker.py
   │                 │
   └──> db.py <──────┘           db.py ──> sqlite3 (read-only)
   └──> parser.py ──> nodes.py
           ▲
        lexer.py (parser receives its tokens)
```

- **Core** (pure Python, no I/O, tested in milliseconds): `lexer.py`, `parser.py`, `nodes.py`,
  later `checker.py` and `pipeline.py`.
- **Edges** (talk to the outside): `db.py` (SQLite), later `llm.py` / Ollama client.
- **Entry points**: `cli.py`, later `web.py`. They only call the core and print.
- Only `db.py` opens the database. Only the parser reads SQL text.
- `checker.py` receives the schema as a `dict`; it never opens the database itself.
- `pipeline.py` receives the model as a parameter; it never calls Ollama directly.

---

## 6. Interfaces

Only where an addition needs two implementations (YAGNI).

- **None today.** The lexer and the parser have one implementation each.
- **`LLMClient`** (when the model arrives): two real implementations, Ollama and `FakeLLM`
  for the tests.
  ```python
  class LLMClient(Protocol):
      def to_sql(self, question: str, schema: str) -> str: ...
  ```
- **Database access** stays a module (`db.py`), not an interface: tests use a real SQLite
  file created in `tmp_path`, which needs no fake class.

---

## 7. Decisions

Each decision: what we chose, what we rejected, why. When one changes, we update it here
with the reason.

### Whitelist grammar, plus a read-only database
- chosen: accept only what the grammar describes; open SQLite with `mode=ro` and `PRAGMA query_only = ON`.
- rejected: a blacklist of dangerous words (`DELETE`, `DROP`...).
- why: a blacklist always misses something. Two independent barriers: a bug in one is not enough.

### Only the parser reads the SQL text
- chosen: the parser builds a tree; execution, checker and explanation read the tree.
- rejected: modules that re-read or re-parse the text (regex, string search).
- why: one place where the language is defined; a grammar change touches only the core.

### Tokens are a frozen dataclass with a character position
- chosen: `Token(type, value, pos)`, immutable.
- rejected: tuples `(type, value, line, column)`.
- why: a tuple is a contract written nowhere (adding a field breaks every unpacking);
  one position is enough to point at the error in a one-line query.

### Error messages are a contract
- chosen: exact messages with position, tested word for word.
- rejected: tests that only check the exception type.
- why: the repair loop sends these messages to the model; they must stay stable and precise.

### The schema is read from the database
- chosen: `db.schema(path)` reads it with `PRAGMA table_info`; the checker receives it as a `dict`.
- rejected: a schema written by hand in `checker.py`; a checker that opens the database.
- why: a copy drifts away from the database; a checker without I/O is tested in milliseconds.

### The type of `value` is tightened to what the grammar can write
- chosen: for the MVP, `value` is a non-negative `int`, a non-negative `float` written without
  exponent, or a `str`; `Comparison.__post_init__` checks it. `to_sql` writes floats without exponent.
- rejected (for now): adding a minus sign and exponents to the grammar.
- why: hypothesis found that `int | float | str` allows `-1` and `1e+16`, which the grammar
  cannot write, so the round trip `parse(tokenize(to_sql(tree))) == tree` fails. We widen the
  grammar when a reference query needs it.

### Huge numbers are a documented error
- chosen: the lexer refuses a number that is too long (`ErreurLexicale("nombre trop long", pos)`).
- rejected: letting `int()` raise `ValueError`.
- why: callers catch only the two documented errors.

### One public entry point: `parse_sql(text)`
- chosen: `parse_sql(text) = parse(tokenize(text))`, used by `cli.py`, `db.py`, `pipeline.py` and the tests.
- rejected: every caller chaining `parse(tokenize(...))`.
- why: today `parse([])` raises `IndexError`; the rule "the list ends with EOF" must stay internal.

### Trailing `;` and `SELECT *` are refused (for now)
- chosen: both refused by the lexer, with their position.
- rejected: tolerating them now.
- why: the MVP takes hand-written SQL. `*` would hide which columns are read from the checker.
  We revisit `;` when the model is plugged in (models often add it).

### ASCII identifiers only
- chosen: names are `[A-Za-z_][A-Za-z0-9_]*`; `prénom` is refused at `é`. Unicode is allowed inside strings.
- why: Chinook only has ASCII names. Fixed by a test so that nobody "fixes" it by accident.

### Duplicate columns are accepted
- chosen: `SELECT a, a FROM t` gives `columns=['a', 'a']`.
- why: SQLite accepts it; refusing it is not a safety question.

### Open question
- The lexer messages are in French, the parser messages in English. The model will read both:
  harmonise them in English before the repair loop is written.

---

## 8. Testing strategy

### 8.1 What must never break
1. No query writes to the database: neither through the parser nor directly on the connection.
2. Every refused query is refused with its position, by one of the two documented errors.
3. `parse(tokenize(text))` never raises anything else than `ErreurLexicale` or `ParseError`.
4. An accepted query gives the right tree (and later, the right rows).

### 8.2 What we test, at which level

| Part of the code | Level | Real or fake dependency | Owner |
|------------------|-------|-------------------------|-------|
| `lexer.py` | unit, parametrized tables + properties | none (pure function) | TBD |
| `parser.py`, `nodes.py` | unit, tables + round trip + properties | none (pure function) | TBD |
| `parse_sql` | unit | none | TBD |
| `db.py` (rows, read-only, schema) | light integration | tiny SQLite file in `tmp_path` | TBD |
| `db.py` on real Chinook | integration, marked `chinook`, local only | real file in `data/` | TBD |
| `cli.py` | unit with `capsys` | tiny SQLite file | TBD |
| `checker.py` (later) | unit | schema written as a `dict` | TBD |
| `pipeline.py`, repair loop (later) | unit | `FakeLLM` | TBD |
| Ollama client (later) | integration, marked `ollama`, local only | real Ollama | TBD |

### 8.3 How we choose the cases
- **Nominal**: one line per class of input in the tables: each operator, integer and decimal,
  several columns, lowercase keywords, newlines and tabs, WHERE and LIMIT present or absent.
- **Edge cases**: empty string `''`, doubled quote `'l''été'`, `LIMIT 0`, number `007`,
  keyword glued to a name (`selection`), unicode in a string (`'Zoë 東京'`), duplicate columns,
  huge numbers (4301 digits, `LIMIT` of 5000 digits, decimal of 400 digits), non-breaking space,
  accented identifier.
- **Errors** (exact message and position): unknown character (`#`, `*`, `;`, `.`, `-`), `!=`,
  unterminated string, number followed by letters, missing `FROM`, missing table, trailing comma,
  missing operator or value, `LIMIT` not an integer, tokens after the end, every write statement
  (`DELETE`, `UPDATE`, `INSERT`, `DROP`).

### 8.4 How we know the expected answer (oracles)
- **By hand**: the expected token lists and trees in the tables.
- **The source text itself**: `text[pos:pos+len(value)] == value` for every token.
- **Reference tool**: SQLite for the rows (the 5 French customers of Chinook); later `sqlglot`,
  in tests only, as a second judge (same verdict: accepted or refused).
- **Properties (hypothesis)**:
  - round trip: `parse(tokenize(to_sql(tree))) == tree` for every tree the grammar can write;
  - invariant: on any "almost SQL" text, only a `Select` or one of the two documented errors;
  - invariant: replacing spaces by tabs or newlines does not change the tree.

### 8.5 Fakes and test data
| Boundary | Replaced in tests by |
|----------|----------------------|
| Chinook file | a 3-row SQLite database created in `tmp_path` (fixture `tiny_db` in `tests/conftest.py`) |
| the model (Ollama) | `FakeLLM`: returns a written answer, records the questions received (`tests/fake_llm.py`) |
| the screen | `capsys` |
| network, clock, randomness | not used by the code; hypothesis runs with a fixed seed in CI |

Test data lives in the tests themselves or in `conftest.py`, never bigger than a few rows.
The real Chinook file stays in `data/` and is not committed.

### 8.6 Tools and conventions
- pytest, tests in `tests/`, one test file per module (`test_lexer.py`, `test_parser.py`,
  `test_properties.py`, `test_db.py`, ...).
- Test names say the behaviour (`test_database_refuses_writes`, not `test_db_2`).
- Errors are checked with the exact exception (`pytest.raises(ErreurLexicale)`,
  `dataclasses.FrozenInstanceError`), never `pytest.raises(Exception)`.
- Coverage: `uv run pytest --cov=t2s --cov-branch`. Today 100 % of lines and 99 % of branches
  (missing: the `advance()` guard on `EOF`). Target: 100 % of branches on the core; edges and
  marked tests are left out. Coverage says what was run, not what was checked: the huge-number
  bug was found at 99 %.
- Marked tests (`@pytest.mark.chinook`, `@pytest.mark.ollama`) are skipped in CI.

### 8.7 Workflow
- CI (GitHub Actions) runs `pytest --cov=t2s --cov-branch` on every pull request; a red CI blocks the merge.
- Every pull request is reviewed by another member of the team.
- Every bug fixed comes with its regression test, written first (`xfail(strict=True)` until fixed).
- A grammar change starts with a failing line in `tests/test_parser.py` (TDD), committed before the code.

### 8.8 What we do not test, and why
- The real model in CI: slow, non-deterministic, not installed on the CI machine. One marked test, run locally.
- The real Chinook file in CI: not in the repository. The tiny database tests the same code.
- The quality of the model's SQL: that is the job of the benchmark (later), not of unit tests.
- The web page layout (later): it only displays what `pipeline.py` returns, which is tested.

### 8.9 First tests to write (by 14 December)
| Test | File | Who |
|------|------|-----|
| hypothesis properties (round trip, positions, only documented errors) | `tests/test_properties.py` | TBD |
| huge number is a documented error (regression, `xfail` until fixed) | `tests/test_properties.py` | TBD |
| `parse_sql("")` and `parse_sql(text)` | `tests/test_parser.py` | TBD |
| rows from the tiny database; `DELETE` on the connection raises `OperationalError`; out-of-grammar query refused before opening the database | `tests/test_db.py` | TBD |
| 5 French customers on real Chinook (marked `chinook`) | `tests/test_db.py` | TBD |
| `ORDER BY`, written before the code | `tests/test_parser.py` | TBD |
| `cli.py` prints the tree and the error | `tests/test_cli.py` | TBD |

---

## 9. Known issues

| Issue | Found by | Fix |
|-------|----------|-----|
| `WHERE x = <4301 digits>` and `LIMIT <5000 digits>` raise `ValueError` | edge-case table | lexer refuses too long numbers |
| `WHERE x = <400-digit decimal>` gives `value=inf` | edge-case table | same fix |
| the tree type allows `-1` and `1e+16`, which the grammar cannot write | hypothesis | tighten the type (section 7) |
| `parse([])` raises `IndexError` | edge-case table | `parse_sql(text)` as the only entry point |

---

## 10. Plan until 14 December

About 3 hours per person. Brick A first (shared base), then B, C and D in parallel, one branch each.

| Brick | Content | Who | Done when |
|-------|---------|-----|-----------|
| **A. Base: CI and DESIGN.md** | `.github/workflows/tests.yml`, protection of `main`, this file | TBD | a PR with a deliberately broken test shows a red cross and cannot be merged |
| **B. Core contracts** | `parse_sql`, huge-number fix, `Comparison.__post_init__`, `tests/test_properties.py` | TBD | `pytest -q` green, the regression test passes without `xfail`, 100 % branch coverage on `parser.py` |
| **C. `db.py`, read-only** | `open_read_only(path)`, `run(path, sql)`, `schema(path)`, fixture `tiny_db` | TBD | 3 green tests in CI without Chinook, 1 marked test finds the 5 French customers locally |
| **D. ORDER BY (TDD) and the command** | grammar, nodes, parser, `to_sql`; add `run` to `t2s/cli.py` (it already parses) and a clear message when no query is given | TBD | the red test commit comes before the code commit; `capsys` checks the output; the 107 current tests stay green |

Then, test first: `LLMClient` + `FakeLLM` + `pipeline.py`, the schema checker, joins one table line at a time,
the 12 reference queries as parametrized tests (`xfail` for those outside the grammar).
