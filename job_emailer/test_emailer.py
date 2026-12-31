"""Unit tests for the automated job application emailer."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import company_outreach
import cv_generator
import decorators
import emailer
import freelance_outreach
import job_finder
import non_website_business_outreach
import setup_schedule
from templates import build_email_content, infer_track


class TestTemplates(unittest.TestCase):
    def test_infer_track_from_role(self):
        self.assertEqual(infer_track("Python Backend Developer"), "backend")
        self.assertEqual(infer_track("Senior React Frontend Engineer"), "frontend")
        self.assertEqual(infer_track("AI / LLM Engineer"), "ai")
        self.assertEqual(infer_track("MERN Stack Developer"), "mern")
        self.assertEqual(infer_track("Forward Deployed Engineer"), "forward_deployed")
        self.assertEqual(infer_track("Software Engineer"), "fullstack")

    def test_build_email_content_includes_profile_and_role(self):
        subject, body = build_email_content(
            company="Acme Corp",
            role="Django Backend Engineer",
            hiring_manager="Priya",
            custom_note="Loved your recent product launch.",
        )
        self.assertIn("Django Backend Engineer", subject)
        self.assertIn("Muhammed Sahal", subject)
        self.assertIn("Dear Priya,", body)
        self.assertIn("Acme Corp", body)
        self.assertIn("Loved your recent product launch.", body)
        self.assertIn("GINGR Technologies", body)
        self.assertIn("npmuhammedsahal@gmail.com", body)


class TestEmailer(unittest.TestCase):
    def test_resolve_credentials_missing_password_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text("GMAIL=npmuhammedsahal@gmail.com\n", encoding="utf-8")
            with patch.dict("os.environ", {}, clear=True):
                with self.assertRaises(ValueError) as ctx:
                    emailer.resolve_credentials(env_path)
                self.assertIn("GMAIL_APP_PASSWORD", str(ctx.exception))

    def test_resolve_credentials_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text(
                "GMAIL=npmuhammedsahal@gmail.com\nGMAIL_APP_PASSWORD=abcd efgh ijkl mnop\n",
                encoding="utf-8",
            )
            with patch.dict("os.environ", {}, clear=True):
                gmail, pwd = emailer.resolve_credentials(env_path)
                self.assertEqual(gmail, "npmuhammedsahal@gmail.com")
                self.assertEqual(pwd, "abcd efgh ijkl mnop")

    def test_dry_run_and_mocked_send_with_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            env_path = tmp_dir / ".env"
            env_path.write_text(
                "GMAIL=npmuhammedsahal@gmail.com\nGMAIL_APP_PASSWORD=test-app-pass\n",
                encoding="utf-8",
            )
            cv_path = tmp_dir / "cv.pdf"
            cv_path.write_bytes(b"%PDF-1.4 fake cv content")

            jobs_csv = tmp_dir / "jobs.csv"
            jobs_csv.write_text(
                "email,company,role,track,hiring_manager,custom_note\n"
                "hr@acme.com,Acme,Full-Stack Engineer,fullstack,,\n",
                encoding="utf-8",
            )
            log_path = tmp_dir / "sent_log.csv"

            with patch.dict("os.environ", {}, clear=True):
                dry_stats, _ = emailer.process_applications(
                    jobs_csv=jobs_csv,
                    cv_path=cv_path,
                    log_path=log_path,
                    dry_run=True,
                    env_file=env_path,
                )
                self.assertEqual(dry_stats["previewed"], 1)
                self.assertFalse(log_path.exists())

                with patch.object(emailer, "send_via_gmail") as mock_send:
                    send_stats, results = emailer.process_applications(
                        jobs_csv=jobs_csv,
                        cv_path=cv_path,
                        log_path=log_path,
                        dry_run=False,
                        delay_seconds=0,
                        env_file=env_path,
                    )
                    self.assertEqual(send_stats["sent"], 1)
                    self.assertEqual(len(results), 1)
                    self.assertEqual(mock_send.call_count, 1)
                    sent_msg = mock_send.call_args.kwargs["msg"]
                    self.assertEqual(sent_msg["To"], "hr@acme.com")
                    attachments = list(sent_msg.iter_attachments())
                    self.assertEqual(len(attachments), 1)
                    self.assertEqual(attachments[0].get_filename(), "cv.pdf")

                    # Second run should skip duplicate
                    dup_stats, _ = emailer.process_applications(
                        jobs_csv=jobs_csv,
                        cv_path=cv_path,
                        log_path=log_path,
                        dry_run=False,
                        delay_seconds=0,
                        env_file=env_path,
                    )
                    self.assertEqual(dup_stats["skipped"], 1)
                    self.assertEqual(mock_send.call_count, 1)


class TestCVGeneratorAndFinder(unittest.TestCase):
    def test_tailor_cv_html_preserves_section_order(self):
        data = cv_generator.tailor_cv_data(
            job_description="Looking for an AI/LLM Python FastAPI engineer",
            role="AI Engineer",
            company="Beta AI",
        )
        html_doc = cv_generator.render_cv_html(data)
        self.assertIn("Muhammed Sahal", html_doc)
        self.assertLess(html_doc.index("Professional Summary"), html_doc.index("Experience"))
        self.assertLess(html_doc.index("Experience"), html_doc.index("Projects"))
        self.assertLess(html_doc.index("Projects"), html_doc.index("Technical Skills"))
        self.assertLess(html_doc.index("Technical Skills"), html_doc.index("Education"))

    def test_extract_emails_filters_noreply(self):
        text = "Apply to careers@acme.io or noreply@acme.io or hariraja....@gmail.com. Image logo@2x.png"
        self.assertEqual(job_finder.extract_emails(text), ["careers@acme.io"])

    def test_cross_platform_schedule_commands(self):
        linux_cmds = setup_schedule.build_schedule_commands("linux", ["10:00", "22:00"], python_exe="/usr/bin/python3")
        self.assertEqual(len(linux_cmds), 1)
        self.assertTrue(linux_cmds[0].startswith("0 10,22 * * *"))

        win_cmds = setup_schedule.build_schedule_commands("windows", ["10:00", "22:00"], python_exe="python.exe")
        self.assertEqual(len(win_cmds), 2)
        self.assertIn("schtasks /Create", win_cmds[0])
        self.assertIn("/ST 10:00", win_cmds[0])
        self.assertIn("/ST 22:00", win_cmds[1])

    def test_summary_email_renders_html_table(self):
        with patch.object(emailer, "send_via_gmail") as mock_send:
            emailer.send_run_summary_email(
                sender="sender@gmail.com",
                app_password="pass",
                stats={"sent": 1, "skipped": 0, "failed": 0},
                run_results=[
                    {"status": "SENT", "company": "Acme", "role": "MERN Dev", "email": "hr@acme.com", "cv": "cv.pdf", "error": ""}
                ],
                recipient="report@gmail.com",
            )
            self.assertEqual(mock_send.call_count, 1)
            msg = mock_send.call_args.kwargs["msg"]
            self.assertEqual(msg["From"], "sender@gmail.com")
            self.assertEqual(msg["To"], "report@gmail.com")
            html_part = msg.get_body(preferencelist=("html",))
            self.assertIsNotNone(html_part)
            html_content = html_part.get_content()
            self.assertIn("<table", html_content)
            self.assertIn("Acme", html_content)
            self.assertIn("hr@acme.com", html_content)

    def test_pick_best_company_email(self):
        emails = ["sales@other.com", "info@acme.in", "careers@acme.in"]
        self.assertEqual(company_outreach._pick_best_email(emails, "acme.in"), "careers@acme.in")

    def test_build_company_email_mentions_python_and_company(self):
        subj, body = company_outreach.build_company_email("TechNova")
        self.assertIn("Python", subj)
        self.assertIn("TechNova", subj)
        self.assertIn("Dear TechNova Team,", body)

    def test_build_freelance_email_includes_portfolio_and_project(self):
        subj, body = freelance_outreach.build_freelance_email("Bloom Retail", "Custom E-commerce Website")
        self.assertIn("Custom E-commerce Website", subj)
        self.assertIn("Bloom Retail", body)
        self.assertIn("sahal-porfolio.vercel.app", body)
        self.assertIn("linkedin.com/in/muhammed-sahal", body)
        self.assertNotIn("github.com", body)

    def test_retry_on_error_and_log_execution_decorators(self):
        attempts = {"count": 0}

        @decorators.log_execution("Test Step")
        @decorators.retry_on_error(retries=3, delay=0)
        def flaky():
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise RuntimeError("transient")
            return "ok"

        self.assertEqual(flaky(), "ok")
        self.assertEqual(attempts["count"], 3)

    def test_non_website_business_detection_and_pitch(self):
        self.assertTrue(non_website_business_outreach._is_non_website(""))
        self.assertTrue(non_website_business_outreach._is_non_website("https://instagram.com/myshop"))
        self.assertFalse(non_website_business_outreach._is_non_website("https://myshop.com"))

        subj, body = non_website_business_outreach.build_non_website_email("Al Noor Boutique", "Boutique")
        self.assertIn("AI", subj)
        self.assertIn("Al Noor Boutique", body)
        self.assertIn("AI Integrations", body)
        self.assertIn("sahal-porfolio.vercel.app", body)
        self.assertIn("linkedin.com/in/muhammed-sahal", body)
        self.assertNotIn("github.com", body)

    def test_retry_on_error_and_log_execution_decorators(self):
        attempts = {"count": 0}

        @decorators.log_execution("Test Step")
        @decorators.retry_on_error(retries=3, delay=0)
        def flaky():
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise RuntimeError("transient")
            return "ok"

        self.assertEqual(flaky(), "ok")
        self.assertEqual(attempts["count"], 3)


if __name__ == "__main__":
    unittest.main()
