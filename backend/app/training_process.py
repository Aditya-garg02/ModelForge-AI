"""Trusted child entry point for a single database-owned training job."""

import sys

from .services import run_job

if __name__ == "__main__":
    run_job(sys.argv[1])
