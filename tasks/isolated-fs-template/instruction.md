# Feature: Template directory for isolated filesystem

## Motivation
When testing CLI applications, it is often necessary to set up a temporary directory with existing files. Currently, `click.testing.CliRunner.isolated_filesystem` creates an empty directory. Adding a `template_dir` parameter allows populating the isolated temporary directory with the contents of an existing directory before yielding, making it easier to set up test environments.

## Public API
Modify `isolated_filesystem` in `click.testing.CliRunner` (importable from `click.testing`):
```python
def isolated_filesystem(
    self,
    temp_dir: str | os.PathLike[str] | None = None,
    template_dir: str | os.PathLike[str] | None = None,
) -> cabc.Generator[str]:
```

## Behavior Rules
1. If `template_dir` is provided, the contents of the specified directory must be copied into the newly created isolated temporary directory before yielding.
2. `template_dir` can be a string or a path-like object (`os.PathLike`).
3. If `template_dir` is not provided (or `None`), the isolated directory is created empty as before.
4. If `template_dir` does not exist, a `FileNotFoundError` must be raised.
5. If `template_dir` is a file instead of a directory, a `NotADirectoryError` must be raised.
6. The `template_dir` parameter must work correctly alongside the existing `temp_dir` parameter.

## Usage Examples

```python
from click.testing import CliRunner

runner = CliRunner()

# Example 1: Using template_dir to populate the isolated filesystem
with runner.isolated_filesystem(template_dir="/path/to/template") as dt:
    # dt contains all files and subdirectories from /path/to/template
    pass

# Example 2: Without template_dir
with runner.isolated_filesystem() as dt:
    # dt is empty
    pass
```

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
