# Smart Library: Requirements and Application Design

## 1. Purpose and scope

The Smart Library Management System is a local Python application for library staff. It centralizes the catalog, member records, borrowing and returns, reservations, penalties, payments, and library statistics. The first version uses a console interface and SQLite persistence.

## 2. Main actor

**Librarian:** registers and updates books and members, records borrowing and returns, manages reservations and penalty payments, and consults library activity.

## 3. Functional requirements

| ID | Requirement | Main implementation |
| --- | --- | --- |
| FR-01 | Register, update, search, and check availability of books. | `BookService`; availability is derived from total copies and active loans. |
| FR-02 | Register and update members; consult their borrowing history. | `MemberService`. |
| FR-03 | Borrow books only when a copy and a member loan slot are available. | `LoanService.borrow`; student limit is 3 loans and instructor limit is 5. |
| FR-04 | Record returns and identify overdue loans. | `LoanService.return_book`; `StatisticsService.overdue`. |
| FR-05 | Reserve unavailable books in chronological order. | `ReservationService`; the oldest currently eligible request gets the next available hold. |
| FR-06 | Calculate, consult, and record payments for late-return penalties. | `PenaltyService`; 1 DT per overdue day. |
| FR-07 | Report borrowing activity and library statistics. | `StatisticsService` and the console statistics menu. |
| FR-08 | Preserve records across application restarts. | SQLite database initialized by `Database` using `schema.sql`. |
| FR-09 | Reject invalid data and rule-breaking operations with clear messages. | `validators.py`, domain exceptions, and CLI error handling. |

## 4. Business rules

1. Each member has a unique numeric ID and email address.
2. Each book has a unique ISBN and a non-negative number of physical copies.
3. Available copies equal total copies minus active loans; a copy held by a ready reservation is not available to other members.
4. Students may have at most 3 active loans, each for 14 days. Instructors may have at most 5 active loans, each for 21 days.
5. A member cannot borrow the same title twice at the same time or borrow when no copy is available.
6. A ready reservation holds one of the member's allowed loan slots. A member cannot borrow another book if doing so would consume a slot held for a ready reservation.
7. When a copy or loan slot becomes available, reservation requests are considered by registration order. The system skips a waiting member who currently has no loan capacity or already has an active loan for that title.
8. A return must match an active loan. A late return creates a penalty of 1 DT per day.
9. Payments cannot exceed the outstanding penalty.
10. Invalid operations are rejected with a meaningful message.

## 5. OOP and module design

```mermaid
classDiagram
    class LibrarySystem {
      +Database db
      +BookService books
      +MemberService members
      +LoanService loans
      +ReservationService reservations
      +PenaltyService penalties
      +StatisticsService stats
    }
    class Database
    class ConsoleApp
    class BookService
    class MemberService
    class LoanService
    class ReservationService
    class PenaltyService
    class StatisticsService
    class Book
    class Member
    class Loan
    class Reservation
    class Penalty

    ConsoleApp --> LibrarySystem : uses
    LibrarySystem --> Database : creates
    LibrarySystem --> BookService : wires
    LibrarySystem --> MemberService : wires
    LibrarySystem --> LoanService : wires
    LibrarySystem --> ReservationService : wires
    LibrarySystem --> PenaltyService : wires
    LibrarySystem --> StatisticsService : wires
    BookService ..> Book : returns
    MemberService ..> Member : returns
    LoanService ..> Loan : returns
    LoanService --> ReservationService : promotes eligible requests
    LoanService --> PenaltyService : creates late penalties
    ReservationService ..> Reservation : returns
    PenaltyService ..> Penalty : returns
    BookService --> Database : reads and writes
    MemberService --> Database : reads and writes
    LoanService --> Database : reads and writes
    ReservationService --> Database : reads and writes
    PenaltyService --> Database : reads and writes
    StatisticsService --> Database : queries
```

`models.py` contains the domain dataclasses and borrowing constants. Each service owns the operations for one functional area. `LibrarySystem` wires those services to the shared SQLite database. `ConsoleApp` collects input and displays results; it delegates rules and persistence to the services.

## 6. Borrowing and return workflows

### Borrow

1. Find the member and book; reject unknown IDs.
2. Check the member's active loan limit, existing loan for the title, and physical availability.
3. Check whether a ready reservation holds the available copy for another member.
4. Create the loan with a due date based on the member type. Fulfill the member's own ready reservation, if any.

### Return

1. Find an active loan for the member and title; reject if none exists.
2. Record the return date and calculate days late.
3. Create a penalty when the return is late.
4. Recheck reservation queues. Promote the oldest waiting requests that currently meet the loan rules and have a free loan slot.

## 7. Entity-Relationship diagram

```mermaid
erDiagram
    MEMBER ||--o{ LOAN : borrows
    BOOK ||--o{ LOAN : appears_in
    MEMBER ||--o{ RESERVATION : places
    BOOK ||--o{ RESERVATION : requested_for
    LOAN ||--o| PENALTY : may_create
    MEMBER ||--o{ PENALTY : owes
    PENALTY ||--o{ PAYMENT : receives

    MEMBER {
        int member_id PK
        string first_name
        string last_name
        string email UK
        string member_type
        date registered_on
    }
    BOOK {
        int book_id PK
        string isbn UK
        string title
        string author
        string publisher
        int publication_year
        string category
        int total_copies
    }
    LOAN {
        int loan_id PK
        int member_id FK
        int book_id FK
        date borrow_date
        date due_date
        date return_date
    }
    RESERVATION {
        int reservation_id PK
        int member_id FK
        int book_id FK
        datetime created_at
        string status
    }
    PENALTY {
        int penalty_id PK
        int loan_id FK_UK
        int member_id FK
        int days_late
        decimal amount
        date created_on
    }
    PAYMENT {
        int payment_id PK
        int penalty_id FK
        decimal amount
        date paid_on
    }
```

The schema tracks a book title and its number of physical copies in one `BOOK` row. Individual copies are not modeled separately. `available_copies` is computed from `total_copies` and active loans, so it is not stored as a second value that could become inconsistent.

## 8. Test coverage and demonstration

The automated suite covers copy availability, loan limits and periods, late penalties, reservation ordering and holds, validation, statistics, and persistence of loans, reservations, and payments. Run it from the project root with `python -m unittest discover -s test -v`.

For a live demonstration, use a fresh database with `python main.py --db data/demo.db --demo`. Show catalog availability, a reservation being promoted, a late return and penalty payment, then restart with the same database and show that records remain.
