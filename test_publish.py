"""Exercise publication ordering without a network, credentials or a real push."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from verify_site import ROOT, check_document


class PublicationTests(unittest.TestCase):
    def test_reject_replaced_document(self):
        check_document((ROOT / 'index.html').read_bytes())
        with self.assertRaisesRegex(AssertionError, 'Jekyll'):
            check_document(b'<meta name="generator" content="Jekyll v3.10.0">')
        with self.assertRaisesRegex(AssertionError, 'different'):
            check_document(b'<html>stale deployment</html>')

    @unittest.skipUnless(shutil.which('bash'), 'publish.sh requires Bash')
    def test_source_confirmed_before_push(self):
        # A fake push ends the rehearsal. Only the stubs are on the child's PATH.
        commands = {
            'python3': 'exit 0',
            'git': """
case "$1" in
  rev-parse) echo abc ;;
  branch) echo main ;;
  status) exit 0 ;;
  -c) echo pushed; exit 77 ;;
  *) exit 99 ;;
esac""",
            'gh': """
case "$*" in
  "auth status"*) exit 0 ;;
  *".has_pages") echo true ;;
  *".build_type")
    if [ -f updated ] && [ "$CONFIRMED" = yes ]; then
        echo workflow
        echo confirmed >&2
    else
        echo legacy
    fi ;;
  "api --method PUT "*"build_type=workflow"*) echo updated >&2; : > updated ;;
  *) exit 99 ;;
esac""",
        }
        for confirmed in ('yes', 'no'):
            with self.subTest(confirmed=confirmed), tempfile.TemporaryDirectory() as tmp:
                for name, body in commands.items():
                    script = Path(tmp) / name
                    script.write_text('#!/bin/sh\n' + body)
                    script.chmod(0o755)
                result = subprocess.run([shutil.which('bash'), ROOT.parent / 'publish.sh'],
                                        cwd=tmp, env={'PATH': tmp, 'CONFIRMED': confirmed},
                                        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if confirmed == 'yes':
                    self.assertEqual(result.returncode, 77, result.stdout)
                    self.assertEqual(result.stdout.splitlines(), ['updated', 'confirmed', 'pushed'])
                else:
                    self.assertEqual(result.returncode, 1, result.stdout)
                    self.assertIn('before pushing', result.stdout)
                    self.assertNotIn('pushed', result.stdout)
