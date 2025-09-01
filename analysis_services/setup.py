from setuptools import setup, find_packages
from pathlib import Path

# --- Helper function to read dependencies from requirements.txt ---
def read_requirements(path):
    """Reads a requirements file and returns a list of dependencies."""
    return [
        line.strip()
        for line in Path(path).read_text().splitlines()
        if not line.startswith("#")
    ]

# --- Project Setup ---
setup(
    # 1. METADATA
    name="analysis_services",
    version="0.1.0",
    description="A backend worker for video analysis",
    author="SirMike", 
    author_email="agboolamicheal95@gmail.com",

    # 2. PACKAGE DISCOVERY
    package_dir={"": "src"},
    packages=find_packages(where="src"),

    # 3. DEPENDENCIES
    install_requires=read_requirements("../requirements.txt"),

    # 4. ENTRY POINTS
    entry_points={
        "console_scripts": [
            "run-worker = workers.main:main",
            "rerun-job = scripts.rerun_job:main",
            "test-crewai = scripts.test_crewai:main",
            "test-local = scripts.test_local_processing:main",
        ],
    },

    # General Python version requirement
    python_requires=">=3.11",
)