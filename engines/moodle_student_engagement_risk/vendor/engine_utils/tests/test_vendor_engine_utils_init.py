import sys
import os
import types
import unittest
import importlib.util

class TestVendorEngineUtilsInit(unittest.TestCase):
    # Path to the vendored __init__.py (in your repo root)
    INIT_PATH = os.path.abspath(os.path.join(os.getcwd(), "__init__.py"))

    def setUp(self):
        # Backup original state
        self._orig_modules = sys.modules.copy()
        self._orig_argv = sys.argv[:]

        # Create a dummy 'vendor' namespace package
        vendor_pkg = types.ModuleType("vendor")
        vendor_pkg.__path__ = [os.getcwd()]  # mark as package
        sys.modules["vendor"] = vendor_pkg

        # Stub out all the vendored submodules under vendor.engine_utils
        submods = [
            "vendor.engine_utils.pagination_utils",
            "vendor.engine_utils.utils",
            "vendor.engine_utils.utilsJupyter",
            "vendor.engine_utils.checkpoint_service",
            "vendor.engine_utils.dynexite_utils",
            "vendor.engine_utils.iterative_statement_streaming",
        ]
        for name in submods:
            m = types.ModuleType(name)
            # mark so we can inspect later if needed
            setattr(m, "__dummy__", True)
            sys.modules[name] = m

    def tearDown(self):
        # Restore originals
        sys.modules.clear()
        sys.modules.update(self._orig_modules)
        sys.argv = self._orig_argv[:]

    def _load_vendor_init(self):
        """
        Dynamically load your root __init__.py as package
        'vendor.engine_utils', injecting it into sys.modules so that
        its relative imports succeed.
        """
        spec = importlib.util.spec_from_file_location(
            "vendor.engine_utils", self.INIT_PATH
        )
        module = importlib.util.module_from_spec(spec)
        # Insert into sys.modules so that 'from . import X' works
        sys.modules["vendor.engine_utils"] = module
        spec.loader.exec_module(module)
        return module

    def test_aliasing_without_load_local_data(self):
        # Simulate running without load_local_data
        sys.argv = ["prog"]
        mod = self._load_vendor_init()

        # Top‐level names should alias to our stubbed vendored modules
        self.assertIs(sys.modules["pagination_utils"],
                      sys.modules["vendor.engine_utils.pagination_utils"])
        self.assertIs(sys.modules["utils"],
                      sys.modules["vendor.engine_utils.utils"])
        self.assertIs(sys.modules["checkpoint_service"],
                      sys.modules["vendor.engine_utils.checkpoint_service"])
        self.assertIs(sys.modules["dynexite_utils"],
                      sys.modules["vendor.engine_utils.dynexite_utils"])
        self.assertIs(sys.modules["iterative_statement_streaming"],
                      sys.modules["vendor.engine_utils.iterative_statement_streaming"])

        # And without the flag, utils must not have been patched
        top_utils = sys.modules["utils"]
        for attr in ("save_results", "get_statements_page", "get_existing_results"):
            self.assertFalse(hasattr(top_utils, attr),
                             f"utils.{attr} should not exist without load_local_data")

    def test_override_with_load_local_data(self):
        # Simulate running with load_local_data
        sys.argv = ["prog", "--load-local-data"]

        # Inject fake implementations into utilsJupyter
        uj = sys.modules["vendor.engine_utils.utilsJupyter"]
        uj.save_results = lambda *a, **k: "SR"
        uj.get_statements_page = lambda *a, **k: "GSP"
        uj.get_existing_results = lambda *a, **k: "GER"

        # Replace the vendored utils module with a fresh empty one
        sys.modules["vendor.engine_utils.utils"] = types.ModuleType("vendor.engine_utils.utils")

        mod = self._load_vendor_init()

        # Now the top‐level utils should use the utilsJupyter functions
        top_utils = sys.modules["utils"]
        self.assertIs(top_utils.save_results, uj.save_results)
        self.assertIs(top_utils.get_statements_page, uj.get_statements_page)
        self.assertIs(top_utils.get_existing_results, uj.get_existing_results)

    def test_override_with_load_local_data2(self):
        # Simulate running with load_local_data
        sys.argv = ["prog", "load_local_data"]

        # Inject fake implementations into utilsJupyter
        uj = sys.modules["vendor.engine_utils.utilsJupyter"]
        uj.save_results = lambda *a, **k: "SR"
        uj.get_statements_page = lambda *a, **k: "GSP"
        uj.get_existing_results = lambda *a, **k: "GER"

        # Replace the vendored utils module with a fresh empty one
        sys.modules["vendor.engine_utils.utils"] = types.ModuleType("vendor.engine_utils.utils")

        mod = self._load_vendor_init()

        # Now the top‐level utils should use the utilsJupyter functions
        top_utils = sys.modules["utils"]
        self.assertIs(top_utils.save_results, uj.save_results)
        self.assertIs(top_utils.get_statements_page, uj.get_statements_page)
        self.assertIs(top_utils.get_existing_results, uj.get_existing_results)


if __name__ == "__main__":
    unittest.main()
