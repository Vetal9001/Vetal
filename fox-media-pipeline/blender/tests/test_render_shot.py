import importlib.util
import unittest
from pathlib import Path

MODULE=Path(__file__).resolve().parents[1]/"render_shot.py"
SPEC=importlib.util.spec_from_file_location("render_shot",MODULE)
render_shot=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(render_shot)

class RenderConfigTests(unittest.TestCase):
    def test_default_config_is_valid(self):
        render_shot.validate_config(dict(render_shot.DEFAULTS))
    def test_landscape_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"portrait"):
            render_shot.validate_config(dict(render_shot.DEFAULTS,resolution=[1920,1080]))
    def test_unsupported_fps_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"fps"):
            render_shot.validate_config(dict(render_shot.DEFAULTS,fps=59))
    def test_engine_is_restricted(self):
        with self.assertRaisesRegex(ValueError,"engine"):
            render_shot.validate_config(dict(render_shot.DEFAULTS,engine="PAID_RENDER_FARM"))
    def test_preview_command_is_headless(self):
        cmd=render_shot.build_command("blender",Path("scene.py"),Path("shot.json"),Path("out"),True)
        self.assertIn("--background",cmd); self.assertIn("--factory-startup",cmd)
        self.assertIn("--preview",cmd); self.assertNotIn("--final",cmd)
    def test_final_command_is_explicit(self):
        cmd=render_shot.build_command("blender",Path("scene.py"),Path("shot.json"),Path("out"),False)
        self.assertIn("--final",cmd); self.assertNotIn("--preview",cmd)
    def test_package_only_command_does_not_render(self):
        cmd=render_shot.build_command("blender",Path("scene.py"),Path("shot.json"),Path("out"),False,True)
        self.assertIn("--package-only",cmd)
        self.assertNotIn("--final",cmd); self.assertNotIn("--preview",cmd)

if __name__=="__main__": unittest.main()
