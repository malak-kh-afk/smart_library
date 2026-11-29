# Smart Library Management System

Team: Malak Kharbech and Ahmed Kouki. Python 3; the application uses only the standard library.

## Run the application

```bash
python main.py
```

The default database is `data/library.db`. To start with sample data in a separate database:

```bash
python main.py --db data/demo.db --demo
```

Demo data is loaded only when that database has no books. The console interface is the first version of the application.

## Run the tests

```bash
python -m unittest discover -s test -v
```

## Project design

The requirements summary, OOP design, class diagram, workflows, and Entity-Relationship diagram are in [docs/requirements_and_design.md](docs/requirements_and_design.md).

## Source layout

| Path | Responsibility |
| --- | --- |
| `main.py` | Command-line entry point and demo-data option |
| `library/models.py` | Domain entities and borrowing rules |
| `library/services.py` | Catalog, member, loan, reservation, penalty, and statistics logic |
| `library/database.py` | SQLite connection and transaction handling |
| `library/schema.sql` | Relational schema for six tables |
| `library/validators.py` | Input validation |
| `library/cli.py` | Console menus and user messages |
| `library/seed.py` | Sample data for demonstrations |
| `test/test_library.py` | Automated unit and persistence tests |

## Implemented rules

- Students may have up to 3 active loans for 14 days; instructors may have up to 5 for 21 days.
- Members and book ISBNs are unique; available copies are calculated from active loans.
- Borrowing checks copy availability, loan limits, and ready reservation holds.
- Ready reservations use a member's available loan capacity. When a copy or loan slot becomes available, the oldest currently eligible request is promoted.
- Late returns create a penalty of 1 DT per day. Payments are recorded and outstanding amounts are calculated.
- Invalid requests produce clear messages; data is stored locally in SQLite between sessions.

The provided subject permits a console interface. Reservation expiry and preventing borrowing because of unpaid penalties are outside the stated business rules and are not implemented.
