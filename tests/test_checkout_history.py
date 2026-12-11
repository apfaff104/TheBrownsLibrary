import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from desktop_app import library_manager


class ActiveCheckoutTests(unittest.TestCase):
    def test_returns_latest_unreturned_checkout_with_contact_details(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            checkout_file = Path(temporary_directory) / "checkout.csv"
            checkout_file.write_text(
                "Action,ISBN/UPC,Title,Checkout Date,Checkin Date,Name of Person Checking Out,Contact Email\n"
                "Check out,111,Returned Book,2026-12-01,,Reader One,one@example.invalid\n"
                "Check in,111,Returned Book,,2026-12-03,Reader One,one@example.invalid\n"
                "Check out,222,Current Book,2026-12-04,,Alex Reader,alex@example.invalid\n",
                encoding="utf-8",
            )
            with patch.object(library_manager, "CHECKOUT_CSV_FILE", checkout_file):
                checkouts = library_manager.get_active_checkouts()

        self.assertEqual(len(checkouts), 1)
        self.assertEqual(checkouts[0]["ISBN/UPC"], "222")
        self.assertEqual(checkouts[0]["Title"], "Current Book")
        self.assertEqual(checkouts[0]["Name of Person Checking Out"], "Alex Reader")
        self.assertEqual(checkouts[0]["Checkout Date"], "2026-12-04")
        self.assertEqual(checkouts[0]["Contact Email"], "alex@example.invalid")

    def test_reminder_draft_includes_first_name_title_and_supplied_email(self):
        checkout = {
            "Contact Email": "alex@example.invalid",
            "Name of Person Checking Out": "Alex Reader",
            "Title": "Current Book",
        }
        with patch.object(library_manager.webbrowser, "open", return_value=True) as open_email:
            library_manager.LibraryManager._draft_checkout_reminder(None, checkout, None)

        opened_url = open_email.call_args.args[0]
        parsed = urlsplit(opened_url)
        message = parse_qs(parsed.query)
        self.assertEqual(parsed.scheme, "mailto")
        self.assertEqual(parsed.path, "alex@example.invalid")
        self.assertNotIn("+", parsed.query)
        self.assertEqual(message["subject"], ["Are you finished with Current Book?"])
        self.assertEqual(
            message["body"],
            [
                "Hey Alex! \n Just checking if you are finished reading Current Book. \n\n"
                "If not that's fine just let me know, and if you are let's figure out a time "
                "you can get it back to me. \n\nThanks! Philip"
            ],
        )


if __name__ == "__main__":
    unittest.main()
