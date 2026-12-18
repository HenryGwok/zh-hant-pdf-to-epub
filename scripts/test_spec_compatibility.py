"""Synthetic regression: a recorded storage-only amendment cannot hide other spec changes."""
import tempfile, unittest
from pathlib import Path
from project_config import sha, save, spec_compatible

class SpecCompatibilityTests(unittest.TestCase):
    def test_exact_amendment_retains_old_binding_and_rejects_other_edits(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);baseline=r/'baseline.md';baseline.write_text('Synthetic quality requirements\n')
            old=sha(baseline);current=r/'TASK_SPEC.md';current.write_bytes(baseline.read_bytes())
            self.assertTrue(spec_compatible(old,r))
            appendix='\nSynthetic output-directory requirement\n';current.write_bytes(baseline.read_bytes()+appendix.encode())
            save(r/'config/book.json',{'source_sha256':'synthetic-source'})
            self.assertFalse(spec_compatible(old,r))
            save(r/'config/spec_compatibility.json',dict(change_kind='output_visibility_only',user_instruction='synthetic authorization',unchanged_validation_requirements=True,source_sha256='synthetic-source',old_spec_sha256=old,active_spec_sha256=sha(current),baseline_snapshot='baseline.md',approved_appendix=appendix))
            self.assertTrue(spec_compatible(old,r))
            current.write_bytes(current.read_bytes()+b'Undocumented quality change\n')
            self.assertFalse(spec_compatible(old,r))

if __name__=='__main__':unittest.main(verbosity=2)
