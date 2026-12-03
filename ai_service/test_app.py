
import unittest

from ai_service.filename_utils import (
    build_document_filename,
    extract_person_name,
    extract_session
)


class FilenameDetectionTests(unittest.TestCase):

    def test_extracts_recipient_from_certificate_text(self):
        text = (
            "This certificate is awarded to Tanvi Shrivastava "
            "for successfully completing the course."
        )
        self.assertEqual(
            extract_person_name(text),
            "Tanvi Shrivastava"
        )

    def test_extracts_name_from_labeled_field(self):
        self.assertEqual(
            extract_person_name("Name: JOHN DOE\nNPTEL"),
            "John Doe"
        )

    def test_extracts_uppercase_recipient_from_certificate_layout(self):
        text = (
            "To verify the certificate\n"
            "Fundamentals of Object Oriented Programming\n"
            "JAHANVI PATIDAR\n"
            "NPTEL25CS34S547200331"
        )
        self.assertEqual(
            extract_person_name(text),
            "Jahanvi Patidar"
        )

    def test_does_not_guess_when_no_recipient_marker_exists(self):
        self.assertIsNone(
            extract_person_name("NPTEL course completion certificate")
        )

    def test_builds_category_and_person_filename(self):
        self.assertEqual(
            build_document_filename("Google Cloud", "Jane Doe"),
            "Jane_Doe_Google_Cloud.pdf"
        )

    def test_extracts_month_session(self):
        self.assertEqual(
            extract_session("Course session: Jan-Jun 2025"),
            "Jan-Jun 2025"
        )

    def test_extracts_academic_year(self):
        self.assertEqual(
            extract_session("Academic Session: 2024-25"),
            "2024-25"
        )

    def test_returns_none_when_session_missing(self):
        self.assertIsNone(
            extract_session("Certificate awarded successfully")
        )


if __name__ == "__main__":
    unittest.main()
