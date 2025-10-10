"""
Tests for diff manager.
"""

import os
import tempfile

import pytest

from codeagent.diff_manager import DiffManager


class TestDiffManager:
    """Test diff generation and application."""

    def setup_method(self):
        """Set up test fixtures."""
        self.diff_manager = DiffManager()

    def test_parse_unified_diff(self):
        """Test parsing of unified diff format."""
        diff = """--- a/test.py
+++ b/test.py
@@ -1,3 +1,4 @@
 def hello():
-    print("Hello")
+    print("Hello, world!")
+    return True
"""
        file_changes = self.diff_manager.parse_unified_diff(diff)

        assert len(file_changes) == 1
        assert file_changes[0]["filepath"] == "test.py"
        assert len(file_changes[0]["hunks"]) == 1

        hunk = file_changes[0]["hunks"][0]
        assert hunk["old_start"] == 1
        assert hunk["new_start"] == 1

    def test_generate_diff(self):
        """Test diff generation."""
        original = """def hello():
    print("Hello")
"""
        modified = """def hello():
    print("Hello, world!")
    return True
"""
        diff = self.diff_manager.generate_diff(original, modified, "test.py")

        assert "--- a/test.py" in diff
        assert "+++ b/test.py" in diff
        assert "@@" in diff

    def test_apply_diff(self):
        """Test applying diff to files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create original file
            filepath = os.path.join(tmpdir, "test.py")
            with open(filepath, "w") as f:
                f.write("def hello():\n    print('Hello')\n")

            # Apply diff
            diff = """--- a/test.py
+++ b/test.py
@@ -1,2 +1,3 @@
 def hello():
-    print('Hello')
+    print('Hello, world!')
+    return True
"""
            modified_files = self.diff_manager.apply_diff(diff, tmpdir)

            assert len(modified_files) == 1
            assert modified_files[0] == "test.py"

            # Verify file content
            with open(filepath, "r") as f:
                content = f.read()

            assert "Hello, world!" in content
            assert "return True" in content

    def test_apply_diff_new_file(self):
        """Test applying diff to create new file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            diff = """--- a/new_file.py
+++ b/new_file.py
@@ -0,0 +1,3 @@
+def new_function():
+    print("New file")
+    return True
"""
            modified_files = self.diff_manager.apply_diff(diff, tmpdir)

            assert len(modified_files) == 1

            filepath = os.path.join(tmpdir, "new_file.py")
            assert os.path.exists(filepath)

            with open(filepath, "r") as f:
                content = f.read()

            assert "new_function" in content

    def test_preview_diff(self):
        """Test diff preview generation."""
        diff = """--- a/test.py
+++ b/test.py
@@ -1,2 +1,3 @@
 def hello():
-    print('Hello')
+    print('Hello, world!')
+    return True
"""
        preview = self.diff_manager.preview_diff(diff)

        assert "test.py" in preview
        assert "+" in preview
        assert "-" in preview

    def test_get_file_stats(self):
        """Test getting file statistics from diff."""
        diff = """--- a/test.py
+++ b/test.py
@@ -1,2 +1,3 @@
 def hello():
-    print('Hello')
+    print('Hello, world!')
+    return True
"""
        stats = self.diff_manager.get_file_stats(diff)

        assert "test.py" in stats
        assert stats["test.py"]["additions"] == 2
        assert stats["test.py"]["deletions"] == 1
        assert stats["test.py"]["changes"] == 3

    def test_validate_diff_syntax(self):
        """Test diff syntax validation."""
        diff = """--- a/test.py
+++ b/test.py
@@ -1,2 +1,3 @@
 def hello():
-    print('Hello')
+    print('Hello, world!')
+    return True
"""
        is_valid, warnings = self.diff_manager.validate_diff_syntax(diff, "python")

        # Should be valid (or have minor warnings)
        assert is_valid or len(warnings) < 3

    def test_invalid_diff_format(self):
        """Test handling of invalid diff format."""
        invalid_diff = """This is not a valid diff format"""

        with pytest.raises(ValueError):
            self.diff_manager.apply_diff(invalid_diff, ".")

    def test_multiple_files_diff(self):
        """Test parsing diff with multiple files."""
        diff = """--- a/file1.py
+++ b/file1.py
@@ -1,1 +1,2 @@
 print("File 1")
+print("Modified")
--- a/file2.py
+++ b/file2.py
@@ -1,1 +1,2 @@
 print("File 2")
+print("Also modified")
"""
        file_changes = self.diff_manager.parse_unified_diff(diff)

        assert len(file_changes) == 2
        assert file_changes[0]["filepath"] == "file1.py"
        assert file_changes[1]["filepath"] == "file2.py"
