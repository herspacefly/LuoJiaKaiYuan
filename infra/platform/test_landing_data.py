"""Homepage snapshot transport preserves free-form repository descriptions."""
import csv
import io
import os
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import landing_data


class LandingDataTests(unittest.TestCase):
    def test_repository_description_round_trips_csv_special_characters(self):
        description = '第一行 | "quoted"\n第二行,逗号与中文'
        stream = io.StringIO()
        csv.writer(stream).writerow([7, 'student', 'project', description, 12, 3, 1700000000])
        with patch.object(landing_data, 'query', return_value=stream.getvalue()) as query:
            result = landing_data.repo_rows('SELECT fixture')
        query.assert_called_once_with('SELECT fixture', csv_output=True)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['description'], description)
        self.assertEqual(result[0]['full_name'], 'student/project')
        self.assertEqual((result[0]['stars_count'], result[0]['forks_count']), (12, 3))

    @unittest.skipUnless(os.environ.get('CHAT_TEST_DATABASE_URL'), 'requires isolated PostgreSQL')
    def test_real_psql_csv_transport(self):
        result = subprocess.run([
            'psql', '--dbname', os.environ['CHAT_TEST_DATABASE_URL'], '--no-psqlrc',
            '--csv', '--tuples-only', '--command',
            """SELECT 7, 'student', 'project', 'first | "quoted"' || chr(10) || 'second,中文',
                      12, 3, 1700000000""",
        ], capture_output=True, text=True, encoding='utf-8', check=True)
        with patch.object(landing_data.subprocess, 'run', return_value=result):
            rows = landing_data.repo_rows('SELECT fixture')
        self.assertEqual(rows[0]['description'], 'first | "quoted"\nsecond,中文')
        self.assertEqual(rows[0]['stars_count'], 12)

    def test_rows_preserve_empty_descriptions_and_multiple_repositories(self):
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerows([[1, 'owner', 'first', '', 1, 0, 1700000000],
                          [2, 'owner', 'second', 'a\r\nb', 2, 0, 1700000000]])
        with patch.object(landing_data, 'query', return_value=stream.getvalue()):
            rows = landing_data.repo_rows('SELECT fixture')
        self.assertEqual([row['description'] for row in rows], ['', 'a\r\nb'])

    def test_topic_and_language_rows_carry_names_and_counts(self):
        stream = io.StringIO()
        csv.writer(stream).writerows([['机器学习', 3], ['遥感', 1]])
        with patch.object(landing_data, 'query', return_value=stream.getvalue()):
            topics = landing_data.topic_rows()
        self.assertEqual(topics, [{'name': '机器学习', 'count': 3},
                                  {'name': '遥感', 'count': 1}])
        stream = io.StringIO()
        csv.writer(stream).writerows([['Python', 4]])
        with patch.object(landing_data, 'query', return_value=stream.getvalue()):
            languages = landing_data.language_rows()
        self.assertEqual(languages, [{'name': 'Python', 'count': 4}])

    def test_malformed_query_row_is_not_silently_discarded(self):
        with patch.object(landing_data, 'query', return_value='1,2\n'):
            with self.assertRaisesRegex(RuntimeError, 'column count'):
                list(landing_data.rows('SELECT fixture', 7))

    def test_query_selects_csv_only_for_row_transport(self):
        run = SimpleNamespace(returncode=0, stdout='1\n', stderr='')
        with patch.object(landing_data.subprocess, 'run', return_value=run) as execute:
            self.assertEqual(landing_data.query('SELECT 1'), '1\n')
            self.assertEqual(execute.call_args.args[0][-2:], ['-Atc', 'SELECT 1'])
            self.assertEqual(landing_data.query('SELECT 1', csv_output=True), '1\n')
            self.assertEqual(execute.call_args.args[0][-4:],
                             ['--csv', '--tuples-only', '--command', 'SELECT 1'])


if __name__ == '__main__':
    unittest.main()
