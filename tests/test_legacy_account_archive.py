import io
import json
import unittest
import zipfile

from shopbot.legacy_accounts.account_archive import read_account_archive


def make_zip(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in entries:
            archive.writestr(name, json.dumps(data) if isinstance(data, dict) else data)
    return buffer.getvalue()


class ArchiveTests(unittest.TestCase):
    def test_same_names_in_separate_folders_and_windows_paths(self):
        content = make_zip([
            ("a/account.session", b"first"),
            ("b\\account.session", b"second"),
            ("b\\account.json", {"phone": "22222"}),
            ("a/account.json", {"phone": "11111"}),
        ])
        pairs, _, errors = read_account_archive(content)
        self.assertEqual(errors, [])
        self.assertEqual([json.loads(p[2][1])["phone"] for p in pairs], ["11111", "22222"])

    def test_phone_matching_and_ignored_files(self):
        pairs, metadata, errors = read_account_archive(make_zip([
            ("session_79991234567.SESSION", b"session"),
            ("info.json", {"phone": "+79991234567"}),
            ("tdata/account.session", b"ignore"),
            ("__MACOSX/info.json", b"ignore"),
            ("broken.json", b"invalid"),
        ]))
        self.assertEqual(len(pairs), 1)
        self.assertEqual(len(metadata), 1)
        self.assertEqual(pairs[0][2][0], "info.json")
        self.assertEqual(len(errors), 1)

    def test_unrelated_json_is_not_attached_by_archive_order(self):
        pairs, _, errors = read_account_archive(make_zip([
            ("one.session", b"1"), ("two.session", b"2"),
            ("alpha.json", {"phone": "11111"}), ("beta.json", {"phone": "22222"}),
        ]))
        self.assertEqual([p[2] for p in pairs], [None, None])
        self.assertEqual(len(errors), 2)

    def test_broken_zip(self):
        with self.assertRaises(zipfile.BadZipFile):
            read_account_archive(b"bad zip")
