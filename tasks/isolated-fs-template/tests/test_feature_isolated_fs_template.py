import os
import pytest
from click.testing import CliRunner

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

def test_template_dir_copies_files(tmp_path):
    runner = CliRunner()
    template_dir = tmp_path / "template"
    template_dir.mkdir()
    (template_dir / "file.txt").write_text("hello")

    with runner.isolated_filesystem(template_dir=template_dir) as dt:
        assert os.path.exists("file.txt")
        assert os.path.abspath(dt) != os.path.abspath(template_dir)

def test_template_dir_copies_directories(tmp_path):
    runner = CliRunner()
    template_dir = tmp_path / "template"
    template_dir.mkdir()
    (template_dir / "subdir").mkdir()
    (template_dir / "subdir" / "file.txt").write_text("world")

    with runner.isolated_filesystem(template_dir=template_dir):
        assert os.path.exists("subdir/file.txt")
        with open("subdir/file.txt") as f:
            assert f.read() == "world"

def test_template_dir_as_string(tmp_path):
    runner = CliRunner()
    template_dir = tmp_path / "template"
    template_dir.mkdir()
    (template_dir / "test.txt").write_text("string")

    with runner.isolated_filesystem(template_dir=str(template_dir)):
        assert os.path.exists("test.txt")

def test_no_template_dir_is_empty():
    runner = CliRunner()
    with runner.isolated_filesystem(template_dir=None) as dt:
        assert not os.listdir(dt)

def test_template_dir_does_not_exist(tmp_path):
    runner = CliRunner()
    template_dir = tmp_path / "missing"
    
    with pytest.raises(FileNotFoundError):
        with runner.isolated_filesystem(template_dir=template_dir):
            pass

def test_template_dir_is_a_file(tmp_path):
    runner = CliRunner()
    template_file = tmp_path / "file.txt"
    template_file.write_text("data")
    
    with pytest.raises(NotADirectoryError):
        with runner.isolated_filesystem(template_dir=template_file):
            pass

def test_template_dir_with_temp_dir(tmp_path):
    runner = CliRunner()
    template_dir = tmp_path / "template"
    template_dir.mkdir()
    (template_dir / "file.txt").write_text("data")
    
    custom_temp = tmp_path / "custom_temp"
    custom_temp.mkdir()
    
    with runner.isolated_filesystem(temp_dir=custom_temp, template_dir=template_dir) as dt:
        assert os.path.exists("file.txt")
        assert os.path.abspath(dt).startswith(os.path.abspath(custom_temp))
