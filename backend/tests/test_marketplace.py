import tempfile
import unittest
from pathlib import Path

from app.marketplace import (
    apply_to_job, authenticate_account, create_account, create_job,
    get_account_for_token, list_job_applications, list_my_applications,
    list_public_jobs, moderate_account, review_job, revoke_session, revoke_all_sessions, change_account_password,
    decide_job_application, LoginRateLimitedError,
)


class MarketplacePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "yardly-test.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def account(self, role="household", email="home@example.com", guardian_email=""):
        return create_account("Test Neighbor", email, "correct-horse-battery", role,
                              guardian_email, self.db)

    def activate(self, account, role):
        moderate_account(account["id"], "verify_email", self.db)
        if role == "teen":
            moderate_account(account["id"], "approve_guardian", self.db)

    def test_password_is_hashed_and_login_issues_revocable_session(self):
        account = self.account()
        self.assertNotIn("password_hash", account)
        self.assertEqual(account["status"], "pending_verification")
        self.assertIsNone(authenticate_account("home@example.com", "wrong-password", self.db))
        result = authenticate_account("HOME@example.com", "correct-horse-battery", self.db)
        self.assertIsNotNone(result)
        public, token = result
        self.assertEqual(public["id"], account["id"])
        self.assertEqual(get_account_for_token(token, self.db)["id"], account["id"])
        self.assertTrue(revoke_session(token, self.db))
        self.assertIsNone(get_account_for_token(token, self.db))

    def test_sign_in_is_rate_limited_after_eight_failed_attempts(self):
        self.account()
        for _ in range(8):
            self.assertIsNone(authenticate_account(
                "home@example.com", "incorrect-password", self.db
            ))
        with self.assertRaises(LoginRateLimitedError) as error:
            authenticate_account("home@example.com", "correct-horse-battery", self.db)
        self.assertGreater(error.exception.retry_after_seconds, 0)

    def test_successful_sign_in_clears_previous_failed_attempts(self):
        self.account()
        for _ in range(7):
            self.assertIsNone(authenticate_account(
                "home@example.com", "incorrect-password", self.db
            ))
        self.assertIsNotNone(authenticate_account(
            "home@example.com", "correct-horse-battery", self.db
        ))
        for _ in range(8):
            self.assertIsNone(authenticate_account(
                "home@example.com", "incorrect-password", self.db
            ))
        with self.assertRaises(LoginRateLimitedError):
            authenticate_account("home@example.com", "correct-horse-battery", self.db)

    def test_teen_requires_email_and_guardian_approval_before_active(self):
        teen = self.account("teen", "teen@example.com", "guardian@example.com")
        self.assertEqual(teen["status"], "pending_guardian")
        moderate_account(teen["id"], "verify_email", self.db)
        self.assertEqual(get_account_for_token(
            authenticate_account("teen@example.com", "correct-horse-battery", self.db)[1], self.db
        )["status"], "pending_guardian")
        moderate_account(teen["id"], "approve_guardian", self.db)
        token = authenticate_account("teen@example.com", "correct-horse-battery", self.db)[1]
        self.assertEqual(get_account_for_token(token, self.db)["status"], "active")


    def test_suspended_account_cannot_login_or_reactivate_by_verification_actions(self):
        household = self.account()
        login = authenticate_account("home@example.com", "correct-horse-battery", self.db)
        self.assertIsNotNone(login)
        token = login[1]
        self.assertTrue(moderate_account(household["id"], "suspend", self.db))
        self.assertIsNone(get_account_for_token(token, self.db))
        self.assertIsNone(authenticate_account("home@example.com", "correct-horse-battery", self.db))
        self.assertFalse(moderate_account(household["id"], "verify_email", self.db))

    def test_job_is_private_until_review_and_public_after_approval(self):
        household = self.account()
        self.activate(household, "household")
        job = create_job(household["id"], "Help rake the front yard",
            "Rake leaves into bags and tidy the front lawn area.", "yard",
            2500, 60, "60540", self.db)
        self.assertEqual(job["status"], "pending_review")
        self.assertEqual(list_public_jobs(database_path=self.db), [])
        self.assertTrue(review_job(job["id"], "open", self.db))
        self.assertEqual(list_public_jobs("60540", "yard", self.db)[0]["id"], job["id"])
        self.assertFalse(review_job(job["id"], "rejected", self.db))

    def test_only_approved_teen_can_apply_and_duplicate_application_is_blocked(self):
        household = self.account()
        self.activate(household, "household")
        job = create_job(household["id"], "Help rake the front yard",
            "Rake leaves into bags and tidy the front lawn area.", "yard",
            2500, 60, "60540", self.db)
        review_job(job["id"], "open", self.db)
        teen = self.account("teen", "teen@example.com", "guardian@example.com")
        self.activate(teen, "teen")
        application = apply_to_job(job["id"], teen["id"], "I can help.", self.db)
        self.assertEqual(application["status"], "pending")
        with self.assertRaises(Exception):
            apply_to_job(job["id"], teen["id"], "Again", self.db)


    def test_teen_can_view_only_their_own_application_history(self):
        household = self.account()
        self.activate(household, "household")
        job = create_job(household["id"], "Help rake the front yard",
            "Rake leaves into bags and tidy the front lawn area.", "yard",
            2500, 60, "60540", self.db)
        review_job(job["id"], "open", self.db)
        teen = self.account("teen", "teen@example.com", "guardian@example.com")
        self.activate(teen, "teen")
        application = apply_to_job(job["id"], teen["id"], "Available Saturday.", self.db)
        rows = list_my_applications(teen["id"], self.db)
        self.assertEqual(rows[0]["id"], application["id"])
        self.assertEqual(rows[0]["job_title"], "Help rake the front yard")
        self.assertNotIn("homeowner_email", rows[0])

    def test_only_job_owner_can_view_or_decide_applications(self):
        household = self.account()
        self.activate(household, "household")
        other = self.account("household", "other@example.com")
        self.activate(other, "household")
        job = create_job(household["id"], "Help rake the front yard",
            "Rake leaves into bags and tidy the front lawn area.", "yard",
            2500, 60, "60540", self.db)
        review_job(job["id"], "open", self.db)
        teen = self.account("teen", "teen@example.com", "guardian@example.com")
        self.activate(teen, "teen")
        application = apply_to_job(job["id"], teen["id"], "I can help.", self.db)
        self.assertIsNone(list_job_applications(job["id"], other["id"], self.db))
        owner_rows = list_job_applications(job["id"], household["id"], self.db)
        self.assertEqual(owner_rows[0]["teen_first_name"], "Test")
        self.assertNotIn("teen_display_name", owner_rows[0])
        self.assertFalse(decide_job_application(application["id"], other["id"], "accepted", self.db))

    def test_accepting_one_applicant_fills_job_and_declines_other_pending_apps(self):
        household = self.account()
        self.activate(household, "household")
        job = create_job(household["id"], "Help rake the front yard",
            "Rake leaves into bags and tidy the front lawn area.", "yard",
            2500, 60, "60540", self.db)
        review_job(job["id"], "open", self.db)
        applicants = []
        for index in range(2):
            teen = self.account("teen", f"teen{index}@example.com", f"guardian{index}@example.com")
            self.activate(teen, "teen")
            applicants.append(apply_to_job(job["id"], teen["id"], "", self.db))
        self.assertTrue(decide_job_application(applicants[0]["id"], household["id"], "accepted", self.db))
        rows = list_job_applications(job["id"], household["id"], self.db)
        statuses = {row["id"]: row["status"] for row in rows}
        self.assertEqual(statuses[applicants[0]["id"]], "accepted")
        self.assertEqual(statuses[applicants[1]["id"]], "declined")
        self.assertFalse(decide_job_application(applicants[1]["id"], household["id"], "accepted", self.db))

    def test_job_review_rejects_invalid_decision(self):
        with self.assertRaises(ValueError):
            review_job("missing", "published", self.db)


    def test_pending_household_cannot_create_jobs_through_persistence_layer(self):
        household = self.account()
        self.assertEqual(household["status"], "pending_verification")
        with self.assertRaises(ValueError):
            create_job(household["id"], "Help rake the front yard",
                "Rake leaves into bags and tidy the front lawn area.", "yard",
                2500, 60, "60540", self.db)

    def test_pending_teen_cannot_apply_through_persistence_layer(self):
        household = self.account()
        self.activate(household, "household")
        job = create_job(household["id"], "Help rake the front yard",
            "Rake leaves into bags and tidy the front lawn area.", "yard",
            2500, 60, "60540", self.db)
        review_job(job["id"], "open", self.db)
        teen = self.account("teen", "teen@example.com", "guardian@example.com")
        with self.assertRaises(ValueError):
            apply_to_job(job["id"], teen["id"], "I can help.", self.db)


    def test_case_insensitive_duplicate_email_is_rejected(self):
        self.account(email="Neighbor@example.com")
        with self.assertRaises(Exception):
            self.account(email="neighbor@EXAMPLE.com")

    def test_separate_accounts_receive_independent_revocable_sessions(self):
        first = self.account(email="first@example.com")
        second = self.account(email="second@example.com")
        first_login = authenticate_account("first@example.com", "correct-horse-battery", self.db)
        second_login = authenticate_account("second@example.com", "correct-horse-battery", self.db)
        first_token = first_login[1]
        second_token = second_login[1]

        self.assertEqual(get_account_for_token(first_token, self.db)["id"], first["id"])
        self.assertEqual(get_account_for_token(second_token, self.db)["id"], second["id"])
        self.assertTrue(revoke_session(first_token, self.db))
        self.assertIsNone(get_account_for_token(first_token, self.db))
        self.assertEqual(get_account_for_token(second_token, self.db)["id"], second["id"])

    def test_new_application_is_rejected_after_job_has_been_filled(self):
        household = self.account()
        self.activate(household, "household")
        job = create_job(
            household["id"], "Help rake the front yard",
            "Rake leaves into bags and tidy the front lawn area.", "yard",
            2500, 60, "60540", self.db,
        )
        review_job(job["id"], "open", self.db)

        first_teen = self.account("teen", "first-teen@example.com", "guardian1@example.com")
        second_teen = self.account("teen", "second-teen@example.com", "guardian2@example.com")
        self.activate(first_teen, "teen")
        self.activate(second_teen, "teen")
        first_application = apply_to_job(job["id"], first_teen["id"], "", self.db)
        self.assertTrue(
            decide_job_application(first_application["id"], household["id"], "accepted", self.db)
        )
        with self.assertRaisesRegex(ValueError, "not currently accepting"):
            apply_to_job(job["id"], second_teen["id"], "", self.db)

    def test_revoke_all_sessions_invalidates_every_device_for_only_that_account(self):
        first = self.account(email="first@example.com")
        second = self.account(email="second@example.com")
        first_tokens = [
            authenticate_account("first@example.com", "correct-horse-battery", self.db)[1]
            for _ in range(2)
        ]
        second_token = authenticate_account("second@example.com", "correct-horse-battery", self.db)[1]

        self.assertEqual(revoke_all_sessions(first["id"], self.db), 2)
        for token in first_tokens:
            self.assertIsNone(get_account_for_token(token, self.db))
        self.assertEqual(get_account_for_token(second_token, self.db)["id"], second["id"])
        self.assertEqual(revoke_all_sessions(first["id"], self.db), 0)


    def test_password_change_requires_current_password_and_rotates_every_session(self):
        account = self.account()
        first_token = authenticate_account("home@example.com", "correct-horse-battery", self.db)[1]
        second_token = authenticate_account("home@example.com", "correct-horse-battery", self.db)[1]

        self.assertIsNone(change_account_password(
            account["id"], "wrong-current-password", "a-new-secure-password", self.db
        ))
        result = change_account_password(
            account["id"], "correct-horse-battery", "a-new-secure-password", self.db
        )

        self.assertIsNotNone(result)
        updated_account, replacement_token = result
        self.assertEqual(updated_account["id"], account["id"])
        self.assertIsNone(get_account_for_token(first_token, self.db))
        self.assertIsNone(get_account_for_token(second_token, self.db))
        self.assertEqual(get_account_for_token(replacement_token, self.db)["id"], account["id"])
        self.assertIsNone(authenticate_account(
            "home@example.com", "correct-horse-battery", self.db
        ))
        self.assertIsNotNone(authenticate_account(
            "home@example.com", "a-new-secure-password", self.db
        ))




if __name__ == "__main__":
    unittest.main()
