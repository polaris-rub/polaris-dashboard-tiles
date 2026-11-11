# vendor/engine_utils/__init__.py

# When the package is vendored, its __name__ will be something like "vendor.engine_utils"
if __name__.startswith("vendor.engine_utils"):
    import sys
    from . import pagination_utils  # Import the vendored module

    # Create an alias in sys.modules so that "import pagination_utils" works
    sys.modules["pagination_utils"] = pagination_utils

    from . import utils  # Import the vendored module

    sys.modules["utils"] = utils

    from . import consent_state_cache  # Import the vendored module

    sys.modules["consent_state_cache"] = consent_state_cache

    for args in sys.argv[1:]:
        if args == "load_local_data" or args == "--load-local-data":
            from . import utilsJupyter

            utils.save_results = utilsJupyter.save_results
            utils.get_statements_page = utilsJupyter.get_statements_page
            utils.get_existing_results = utilsJupyter.get_existing_results

            from . import consent_state_cacheJupyter

            sys.modules["consent_state_cache"] = consent_state_cacheJupyter
            consent_state_cache.fetch_consent_state_raw = consent_state_cacheJupyter.fetch_consent_state_raw

    from . import checkpoint_service  # Import the vendored module

    sys.modules["checkpoint_service"] = checkpoint_service

    from . import dynexite_utils  # Import the vendored module

    sys.modules["dynexite_utils"] = dynexite_utils

    from . import iterative_statement_streaming

    sys.modules["iterative_statement_streaming"] = iterative_statement_streaming
    from . import utilsJupyter  # Import the vendored module

    sys.modules["utilsJupyter"] = utilsJupyter