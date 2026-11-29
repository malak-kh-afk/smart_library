import tempfile, unittest
from datetime import date, timedelta

from library import LibrarySystem
from library.exceptions import BusinessRuleError, ValidationError

D = date(2026, 1, 10)


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.s = LibrarySystem(":memory:")
        self.book = self.s.books.add_book("12345", "Intro Python", "Smith", "CS", 5)
        self.stu = [self.s.members.register("S", str(i), f"s{i}@u.tn", "student") for i in range(5)]
        self.ins = self.s.members.register("Dr", "I", "i@u.tn", "instructor")

    def test_available_copies(self):
        for m in self.stu[:3]:
            self.s.loans.borrow(m.member_id, self.book.book_id, D)
        self.assertEqual(self.s.books.get_book(self.book.book_id).available_copies, 2)

    def test_limits_and_due_dates(self):
        books = [self.s.books.add_book(f"B000{i}", f"T{i}", "A", "CS", 2) for i in range(6)]
        loans = [self.s.loans.borrow(self.stu[0].member_id, b.book_id, D) for b in books[:3]]
        self.assertEqual(loans[0].due_date, (D + timedelta(days=14)).isoformat())
        with self.assertRaises(BusinessRuleError):
            self.s.loans.borrow(self.stu[0].member_id, books[3].book_id, D)
        for b in books[:5]:
            l = self.s.loans.borrow(self.ins.member_id, b.book_id, D)
        self.assertEqual(l.due_date, (D + timedelta(days=21)).isoformat())
        with self.assertRaises(BusinessRuleError):
            self.s.loans.borrow(self.ins.member_id, books[5].book_id, D)

    def test_partial_borrow_many(self):
        full = self.s.books.add_book("FULL1", "Full", "A", "CS", 1)
        self.s.loans.borrow(self.stu[1].member_id, full.book_id, D)
        res = self.s.loans.borrow_many(self.stu[0].member_id, [self.book.book_id, full.book_id], D)
        self.assertIsNotNone(res[0][1]); self.assertIsNone(res[1][1]); self.assertIn("reserve", res[1][2])

    def test_late_return_penalty(self):
        self.s.loans.borrow(self.stu[0].member_id, self.book.book_id, D)
        r = self.s.loans.return_book(self.stu[0].member_id, self.book.book_id, D + timedelta(days=19))
        self.assertEqual(r.days_late, 5); self.assertEqual(r.penalty.amount, 5)

    def test_return_without_loan(self):
        with self.assertRaises(BusinessRuleError):
            self.s.loans.return_book(self.stu[0].member_id, self.book.book_id, D)

    def test_reservation_order_and_hold(self):
        one = self.s.books.add_book("ONE11", "One", "A", "CS", 1)
        self.s.loans.borrow(self.stu[0].member_id, one.book_id, D)
        for m in self.stu[1:4]:
            self.s.reservations.reserve(m.member_id, one.book_id)
        r = self.s.loans.return_book(self.stu[0].member_id, one.book_id, D + timedelta(days=1))
        self.assertEqual(r.promoted[0].member_id, self.stu[1].member_id)
        with self.assertRaises(BusinessRuleError):  # copy is held for stu[1]
            self.s.loans.borrow(self.stu[2].member_id, one.book_id, D)
        self.s.loans.borrow(self.stu[1].member_id, one.book_id, D)

    def test_ineligible_reservation_is_skipped(self):
        one = self.s.books.add_book("SKIP1", "Reserved copy", "A", "CS", 1)
        borrower = self.stu[4]
        self.s.loans.borrow(borrower.member_id, one.book_id, D)

        full_member = self.stu[0]
        held_books = [self.s.books.add_book(f"CAP{i}1", f"Capacity {i}", "A", "CS", 1)
                      for i in range(3)]
        for book in held_books:
            self.s.loans.borrow(full_member.member_id, book.book_id, D)

        older = self.s.reservations.reserve(full_member.member_id, one.book_id)
        next_member = self.stu[1]
        self.s.reservations.reserve(next_member.member_id, one.book_id)
        returned = self.s.loans.return_book(borrower.member_id, one.book_id, D + timedelta(days=1))

        self.assertEqual([r.member_id for r in returned.promoted], [next_member.member_id])
        queue = self.s.reservations.queue(one.book_id)
        self.assertEqual(queue[0]["reservation_id"], older.reservation_id)
        self.assertEqual(queue[0]["status"], "WAITING")
        self.assertEqual(queue[1]["status"], "READY")

    def test_ready_reservation_holds_a_loan_slot(self):
        one = self.s.books.add_book("SLOT1", "Held copy", "A", "CS", 1)
        borrower = self.stu[1]
        self.s.loans.borrow(borrower.member_id, one.book_id, D)
        member = self.stu[0]
        for index in range(2):
            book = self.s.books.add_book(f"SLOT{index + 2}", f"Active {index}", "A", "CS", 1)
            self.s.loans.borrow(member.member_id, book.book_id, D)
        reservation = self.s.reservations.reserve(member.member_id, one.book_id)
        self.s.loans.return_book(borrower.member_id, one.book_id, D + timedelta(days=1))

        extra = self.s.books.add_book("SLOT4", "Extra", "A", "CS", 1)
        with self.assertRaises(BusinessRuleError):
            self.s.loans.borrow(member.member_id, extra.book_id, D)
        loan = self.s.loans.borrow(member.member_id, one.book_id, D)
        self.assertEqual(loan.book_id, one.book_id)
        self.assertEqual(self.s.reservations.for_member(member.member_id)[0]["status"], "FULFILLED")
        self.assertEqual(reservation.member_id, member.member_id)

    def test_returning_a_book_rechecks_other_waiting_queues(self):
        one = self.s.books.add_book("RECHK1", "Queued copy", "A", "CS", 1)
        borrower = self.stu[4]
        self.s.loans.borrow(borrower.member_id, one.book_id, D)
        full_member = self.stu[0]
        held_books = [self.s.books.add_book(f"RECHK{i + 2}", f"Held {i}", "A", "CS", 1)
                      for i in range(3)]
        loans = [self.s.loans.borrow(full_member.member_id, book.book_id, D) for book in held_books]
        self.s.reservations.reserve(full_member.member_id, one.book_id)

        self.s.books.update_book(one.book_id, total_copies=2)
        self.assertEqual(self.s.reservations.queue(one.book_id)[0]["status"], "WAITING")
        returned = self.s.loans.return_book(full_member.member_id, held_books[0].book_id, D + timedelta(days=1))

        self.assertEqual([r.book_id for r in returned.promoted], [one.book_id])
        self.assertEqual(self.s.reservations.queue(one.book_id)[0]["status"], "READY")
        self.assertEqual(len(loans), 3)

    def test_member_type_change_rechecks_waiting_queues(self):
        one = self.s.books.add_book("TYPE1", "Queued copy", "A", "CS", 1)
        borrower = self.stu[4]
        self.s.loans.borrow(borrower.member_id, one.book_id, D)
        member = self.stu[0]
        held_books = [self.s.books.add_book(f"TYPE{i + 2}", f"Held {i}", "A", "CS", 1)
                      for i in range(3)]
        for book in held_books:
            self.s.loans.borrow(member.member_id, book.book_id, D)
        self.s.reservations.reserve(member.member_id, one.book_id)
        self.s.books.update_book(one.book_id, total_copies=2)
        self.assertEqual(self.s.reservations.queue(one.book_id)[0]["status"], "WAITING")

        self.s.members.update_member(member.member_id, member_type="instructor")

        self.assertEqual(self.s.reservations.queue(one.book_id)[0]["status"], "READY")

    def test_cancelling_ready_reservation_promotes_next_member(self):
        one = self.s.books.add_book("CANC1", "Reserved copy", "A", "CS", 1)
        borrower = self.stu[0]
        self.s.loans.borrow(borrower.member_id, one.book_id, D)
        first = self.s.reservations.reserve(self.stu[1].member_id, one.book_id)
        second = self.s.reservations.reserve(self.stu[2].member_id, one.book_id)
        self.s.loans.return_book(borrower.member_id, one.book_id, D + timedelta(days=1))

        promoted = self.s.reservations.cancel(first.reservation_id)

        self.assertEqual([r.reservation_id for r in promoted], [second.reservation_id])
        self.assertEqual(self.s.reservations.queue(one.book_id)[0]["status"], "READY")

    def test_reserve_available_rejected(self):
        with self.assertRaises(BusinessRuleError):
            self.s.reservations.reserve(self.stu[0].member_id, self.book.book_id)

    def test_validation(self):
        with self.assertRaises(ValidationError):
            self.s.members.register("A", "B", "S0@u.tn", "student")      # duplicate email
        with self.assertRaises(ValidationError):
            self.s.members.register("A", "B", "bad-email", "student")
        with self.assertRaises(ValidationError):
            self.s.books.add_book("99999", "X", "Y", "Z", 0)

    def test_payments_and_stats(self):
        self.s.loans.borrow(self.stu[0].member_id, self.book.book_id, D)
        r = self.s.loans.return_book(self.stu[0].member_id, self.book.book_id, D + timedelta(days=18))
        self.assertEqual(r.penalty.amount, 4)
        with self.assertRaises(BusinessRuleError):
            self.s.penalties.pay(r.penalty.penalty_id, 10)
        self.s.penalties.pay(r.penalty.penalty_id, 1.5)
        self.assertEqual(self.s.stats.members_with_penalties()[0]["amount_due"], 2.5)
        self.assertEqual(self.s.stats.total_penalties_collected(), 1.5)
        self.assertEqual(self.s.stats.most_borrowed()[0]["times_borrowed"], 1)

    def test_overdue_stat(self):
        self.s.loans.borrow(self.stu[0].member_id, self.book.book_id, D)
        self.assertEqual(self.s.stats.overdue(D + timedelta(days=16))[0]["days_late"], 2)

    def test_persistence_preserves_loans_reservations_and_payments(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = f"{temp_dir}/lib.db"
            first = LibrarySystem(path)
            book = first.books.add_book("PERS1", "Persist", "A", "CS", 1)
            member = first.members.register("Pat", "Reader", "pat@u.tn", "student")
            first.loans.borrow(member.member_id, book.book_id, D)
            result = first.loans.return_book(member.member_id, book.book_id, D + timedelta(days=16))
            first.penalties.pay(result.penalty.penalty_id, 0.5, D + timedelta(days=16))

            reserved_book = first.books.add_book("PERS2", "Reserved", "A", "CS", 1)
            other_member = first.members.register("Sam", "Reader", "sam@u.tn", "student")
            first.loans.borrow(other_member.member_id, reserved_book.book_id, D)
            reservation = first.reservations.reserve(member.member_id, reserved_book.book_id)
            first.close()

            reopened = LibrarySystem(path)
            self.assertEqual(reopened.books.search("Persist")[0].total_copies, 1)
            history = reopened.members.history(member.member_id)
            self.assertEqual(history[0]["return_date"], (D + timedelta(days=16)).isoformat())
            penalty = reopened.penalties.outstanding(member.member_id)[0]
            self.assertEqual(penalty.paid, 0.5)
            self.assertEqual(reopened.reservations.for_member(member.member_id)[0]["status"], "WAITING")
            self.assertEqual(reopened.reservations.for_member(member.member_id)[0]["reservation_id"],
                             reservation.reservation_id)
            reopened.close()


if __name__ == "__main__":
    unittest.main()
