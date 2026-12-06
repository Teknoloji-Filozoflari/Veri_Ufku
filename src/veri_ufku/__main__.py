import multiprocessing

from veri_ufku.app import main

if __name__ == "__main__":
    # Frozen Windows builds re-enter here for spawn workers.
    multiprocessing.freeze_support()
    raise SystemExit(main())
